"""The screens. Orders is for procurement; Run, Results and History are for accounts payable.

streamlit run app.py
"""
import hmac
import html
import json
import os
import re
import shutil
import time
import tomllib
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import streamlit as st

import orders as orders_file
import pipeline
import reader
import report
import rules
import store

SAMPLES = Path(__file__).with_name("invoices")
LOGIN = tomllib.loads(Path(__file__).with_name("settings.toml").read_text())["login"]
LOOK = {"Approve": "yes", "Hold": "wait", "Reject": "no", "Could not read": "off"}  # the only place colours are chosen
WORDS = report.DECISIONS


class Html(str):
    """Text that is already safe to show as HTML. Everything else, including all invoice text, is escaped."""


def cell(x):
    if isinstance(x, Html):
        return x
    return re.sub(r"\b(PO-\d+)", r'<span class="nb">\1</span>', html.escape("" if x is None else str(x)))  # never split a PO number


def safe(text):
    """Text from an invoice, a file name or an order, made safe for Streamlit's own text, which would turn [x](y) into a link."""
    return re.sub(r"([\\`*_{}\[\]()#+!|<>~$:])", r"\\\1", str(text))


def table(headings, rows, numbers=(), codes=(), look="plain", row_class=lambda i: ""):
    def line(tag, cells, extra=""):
        inner = "".join(f'<{tag} class="{"num" if i in numbers else "code" if i in codes else ""}">{cell(c)}</{tag}>' for i, c in enumerate(cells))
        return f'<tr class="{extra}">{inner}</tr>'
    return Html(f'<div class="scroll"><table class="{look}"><thead>{line("th", headings)}</thead><tbody>'
                + "".join(line("td", r, row_class(i)) for i, r in enumerate(rows)) + "</tbody></table></div>")


def tag(decision, noted=False):
    return Html(f'<span class="tag {LOOK[decision]}">{WORDS[decision]}{", with a note" if noted else ""}</span>')


def notice(text):
    """A plain message. Anything that looks like a Terminal command is shown as one."""
    st.html(f'<div class="notice" role="status">{re.sub(r"(claude auth login)", r"<code>\1</code>", html.escape(text))}</div>')


def hero(picture, title, line=""):
    """The top of a screen: a big title over static/<picture>.jpg. Returns the space under the title, for buttons."""
    box = st.container(key=f"hero_{picture}")
    box.title(title, anchor=False)
    if line:
        box.write(line)
    return box.container(horizontal=True)


def when(stamp):
    return datetime.fromisoformat(stamp).strftime("%d %b %Y, %H:%M")


def day(iso):
    return date.fromisoformat(iso).strftime("%d %b %Y") if iso else ""


# ---- Orders ------------------------------------------------------------------------------------------------------------

@st.dialog("Raise an order", width="large")
def raise_order(vendors):
    left, right = st.columns([3, 2])
    vendor = left.selectbox("Vendor", list(vendors), format_func=lambda v: f"{v}  {vendors[v]}", index=None, placeholder="Choose an approved vendor")
    placed = right.date_input("Order date", store.now().date(), format="DD/MM/YYYY")
    lines, form = [], st.session_state.order_form
    for n in range(st.session_state.order_items):
        a, b, c = st.columns([5, 2, 2])
        label = "visible" if n == 0 else "collapsed"
        item = a.text_input("Item", key=f"item_{form}_{n}", label_visibility=label, placeholder="What is being bought")
        quantity = b.number_input("Quantity", min_value=1, step=1, value=None, key=f"quantity_{form}_{n}", label_visibility=label)
        price = c.number_input("Unit price (₹)", min_value=0.01, value=None, key=f"price_{form}_{n}", label_visibility=label)
        if item.strip() or quantity or price:
            lines.append({"item": item.strip(), "qty": Decimal(str(quantity or 0)), "price": Decimal(str(price or 0))})
    if st.button("Add another item"):
        st.session_state.order_items += 1
        st.rerun(scope="fragment")
    st.write(f"Total including {orders_file.GST}% GST: **{rules.rupees(orders_file.value(lines))}**")
    if st.button("Save order", type="primary"):
        try:
            st.session_state.new_order = orders_file.add(vendor, lines, placed)
        except (ValueError, OSError) as problem:
            notice(str(problem))
        else:
            st.rerun()


def orders_page():
    try:
        vendors, orders = orders_file.saved()
    except ValueError as problem:
        hero("orders", "Orders")
        return notice(str(problem))
    total = sum(orders_file.value(o["lines"]) for o in orders.values())
    with hero("orders", "Orders", f"{len(orders)} orders worth {rules.rupees(total)} including GST, saved in the database."):
        if st.button("Raise an order", type="primary"):
            st.session_state.order_form = st.session_state.get("order_form", 0) + 1  # a fresh, empty form each time
            st.session_state.order_items = 1
            raise_order(vendors)
        st.download_button("Download as Excel", orders_file.FILE.read_bytes(), orders_file.FILE.name)
        with st.popover("Start again"):
            st.write("Remove every order raised here and go back to the 13 starting orders.")
            if st.button("Reset the orders"):
                orders_file.reset()
                st.session_state.pop("new_order", None)
                st.rerun()
    fresh = st.session_state.get("new_order")
    if fresh in orders:
        notice(f"{fresh} is saved in the database and in {orders_file.FILE.name}. An invoice for it can be run now.")
    rows, flags = [], []
    for order in orders.values():
        for line in order["lines"]:
            subtotal = line["qty"] * line["price"]
            rows.append([order["po"], order["date"].strftime("%d %b %Y"), order["vendor_id"], vendors[order["vendor_id"]], line["item"], rules.count(line["qty"]),
                         rules.rupees(line["price"]), rules.rupees(subtotal), rules.rupees(subtotal * orders_file.GST / 100), rules.rupees(orders_file.value([line]))])
            flags.append("fresh" if order["po"] == fresh else "")
    st.html(table(["PO number", "Order date", "Vendor ID", "Vendor", "Item", "Quantity", "Unit price", "Subtotal", "GST", "Total"], rows,
                  numbers=(5, 6, 7, 8, 9), codes=(0, 1, 2), row_class=lambda i: flags[i]))


# ---- Run ---------------------------------------------------------------------------------------------------------------

def board(live):
    """What every invoice is doing right now. Each cell shows what that stage found."""
    rows = []
    for file, stages in sorted(live["board"].items()):
        cells = [f"<td>{cell(file)}</td>"]
        for stage in rules.STAGES:
            now = stages.get(stage, {"state": "", "text": ""})
            if now["state"] == "Running":
                cells.append(f'<td><span class="busy">{cell(now["text"] or "Working")}</span></td>')
            elif stage == "Decision" and now["state"]:
                cells.append(f"<td>{tag(now['state'])} {cell(now['text'])}</td>")
            else:
                look = {"Hold": "wait", "Reject": "no", "Failed": "off"}.get(now["state"], "")
                cells.append(f'<td class="{look}">{cell(now["text"])}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    heads = "".join(f"<th>{h}</th>" for h in ["File", *rules.STAGES])
    return f'<div class="scroll"><table class="plain board"><thead><tr>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def progress(run):
    live = pipeline.LIVE[run]
    stages = live["board"].values()
    read = sum(s.get("Read", {}).get("state") in ("Pass", "Failed") or s.get("Open", {}).get("state") == "Failed" for s in stages)
    spent = (live.get("ended") or time.time()) - live["started"]
    clock = f"{int(spent // 60)}:{int(spent % 60):02d}"
    if live["problem"]:
        notice(live["problem"])
    elif live["done"]:
        ends = [s.get("Decision", {}).get("state") for s in stages]
        counts = ", ".join(f"{ends.count(d)} {WORDS[d].lower()}" for d in WORDS if ends.count(d))
        with st.container(horizontal=True, vertical_alignment="center"):
            st.write(f"**Run {run} finished in {clock}:** {counts}.")
            if st.button("Open results", type="primary"):
                st.switch_page(RESULTS, query_params={"run": str(run)})
    else:
        st.write(f"**Run {run}:** {read} of {len(live['board'])} read, {clock}. Checks start once every invoice is read, because a copy can be opened before its original.")
    st.html(board(live))


def ticking(run):
    progress(run)
    if pipeline.LIVE[run]["done"]:
        st.rerun()  # one last full redraw, which also stops the ticking


@st.cache_data(ttl=20, show_spinner=False)
def mode_problem(mode):
    return reader.problem_with(mode)


def pick_invoices():
    """Return what to run as a function (so files are only opened when Run is pressed), and a name for the button and the history."""
    samples = sorted(SAMPLES.glob("invoice_*"))
    kind = st.segmented_control("Invoices", ["Sample folder", "Folder", "Files or a zip"], default="Sample folder", required=True)
    if kind == "Sample folder":
        every = f"All {len(samples)} sample invoices"
        one = st.selectbox("Which ones", [every] + [s.name for s in samples])
        chosen = samples if one == every else [s for s in samples if s.name == one]
        return lambda: [(s.name, s.read_bytes()) for s in chosen], "Sample folder" if one == every else one
    if kind == "Folder":
        files = st.file_uploader("Choose a folder of invoices", type=pipeline.KINDS, accept_multiple_files="directory")
    else:
        files = st.file_uploader("Choose PDFs, photos or a zip", type=[*pipeline.KINDS, "zip"], accept_multiple_files=True)
    name = files[0].name if len(files) == 1 else f"{len(files)} files" if files else ""
    return lambda: [(f.name, f.getvalue()) for f in files], name


def run_page():
    hero("run", "Run", "AI copies what is printed on each invoice. Fixed rules then check it against the order.")
    active = st.session_state.get("run")
    active = active if active in pipeline.LIVE else None
    busy = active is not None and not pipeline.LIVE[active]["done"]
    with st.expander("Set up a run", expanded=active is None):
        left, right = st.container(key="setup").columns(2, gap="large")
        with left:
            get_files, name = pick_invoices()
        with right:
            modes = {m: w for m, w in {"claude": "Claude on this computer", "api": f"API ({reader.SERVICE})"}.items() if m == "api" or shutil.which("claude")}
            ready = [m for m in modes if not mode_problem(m)]
            mode = st.segmented_control("Read the pages with", list(modes), format_func=modes.get, default=(ready or list(modes))[0], required=True)
            problem = mode_problem(mode)
            memory = st.checkbox("Also check against earlier runs", help="Finds invoices already approved in an earlier run, and counts what they used up on each order. Leave it off to get the same results every time you run the same folder.")
            with st.popover("Orders file"):
                st.write(f"Uses {orders_file.FILE.name} from the Orders screen, unless you add another.")
                other = st.file_uploader("Another orders file", type="xlsx")
        if problem:
            notice(problem)
        label = f"Run all {len(list(SAMPLES.glob('invoice_*')))} invoices" if name == "Sample folder" else f"Run {name}".strip()
        if st.button(safe(label), type="primary", disabled=busy or bool(problem) or not name):
            try:
                files, skipped = pipeline.collect(get_files())
                if not files:
                    raise ValueError("There are no PDFs or pictures in there.")
                st.session_state.run = pipeline.start(files, other or orders_file.FILE, mode, name, memory)
            except ValueError as trouble:
                notice(str(trouble))
            else:
                if skipped:
                    st.toast(f"Skipped {len(skipped)} file{'' if len(skipped) == 1 else 's'} that can't be used: {safe(', '.join(skipped[:3]))}")
                st.rerun()
    if busy:
        st.fragment(ticking, run_every=0.5)(active)
    elif active is not None:
        progress(active)


# ---- Results -----------------------------------------------------------------------------------------------------------

def open_invoice(run, file):
    st.switch_page(RESULTS, query_params={"run": str(run), "file": file} if file else {"run": str(run)})


GROUPS = [("Hold", "Needs your decision", "Something doesn't match. Review each one."), ("Could not read", "Could not be read", "Check the file, or ask for it again."),
          ("Reject", "Do not pay", "Rejected by the checks or by a reviewer."), ("Approve", "Ready to pay", "Matches the order.")]


def summary(run):
    """One card per group, then one line about the orders."""
    sums = report.totals(run)
    cards = "".join(f'<div class="card {LOOK[d]}"><b>{sums["invoices"][d][0]}</b><span>{title}</span><span class="money">{rules.rupees(sums["invoices"][d][1])}</span></div>'
                    for d, title, _ in GROUPS if sums["invoices"][d][0] or d != "Could not read")
    n = {s: count for s, (count, _) in sums["orders"].items()}
    line = [f"{n['Matched']} of {sums['order_count']} orders are matched", f"{n['Needs review']} have an invoice waiting for you" if n["Needs review"] else "",
            f"{n['Partly invoiced']} are partly invoiced" if n["Partly invoiced"] else "", f"{n['No invoice']} have no invoice yet" if n["No invoice"] else ""]
    st.html(f'<div class="cards lift">{cards}</div><p class="orders-line">{", ".join(filter(None, line))}.</p>')


def invoice_list(run):
    for decision, title, hint in GROUPS:
        group = [r for r in run["results"] if r["final"] == decision]
        if not group:
            continue
        st.html(f'<div class="group"><h2>{title}</h2><b class="{LOOK[decision]}">{len(group)}</b><span class="muted">{hint}</span></div>')
        for r in group:
            with st.container(key=f"row_{r['file']}"):
                wide, narrow = st.columns([12, 1], vertical_alignment="center")
                what, detail = report.headline(r)
                po = r["order"] or "no order"
                wide.html(f'<div class="item"><span><b>{cell(what)}</b><span class="muted">{cell(detail)}</span></span>'
                          f'<span>{cell(r["vendor"] or r["file"])}<br><span class="muted">{cell(r["invoice_number"] or "No number")}, {cell(po)}</span></span>'
                          f'<span class="num money">{rules.rupees(r["amount"]) if r["amount"] else ""}</span></div>')
                if narrow.button("Review" if decision == "Hold" else "View", key=f"open_{r['file']}", type="primary" if decision == "Hold" else "secondary"):
                    open_invoice(run["id"], r["file"])


def order_list(run):
    rows = [[o["po"], o["vendor"], o["status"], rules.rupees(o["value"]), rules.rupees(o["invoiced"]), o["left"] or "Nothing", ", ".join(o["invoices"]) or "None"] for o in report.order_rows(run)]
    st.html(table(["Order", "Vendor", "Status", "Order value", "Approved so far", "Still to invoice", "Invoices"], rows, numbers=(3, 4), codes=(0, 2)))


def difference_list(run):
    rows = []
    for d in report.discrepancies(run):
        shown = [rules.show(v, u, signed=k == "Difference") for k in ("Order value", "Invoice value", "Difference") for v, u in [d[k]]]
        two = lambda top, under: Html(f'{cell(top)}<br><span class="muted">{cell(under)}</span>')
        rows.append([two(d["PO number"] or "No order", f"{d['Vendor ID']} {d['Vendor']}".strip()), two(d["Invoice number"] or ("No number" if d["File"] else "No invoice"), d["File"]),
                     d["Field"], *shown, Html(f"{cell(d['Reason'])} <b>{cell(d['Next step'])}</b>")])
    st.html(table(["Order and vendor", "Invoice", "Field", "Order says", "Invoice says", "Difference", "Reason and next step"], rows, numbers=(3, 4, 5), codes=(1,), look="plain differences"))


@st.cache_data(max_entries=40, show_spinner=False)
def pictures(sha):
    try:
        return reader.open_pdf(store.pdf(sha))[0]
    except reader.ReadError:
        return []


def reviewer(run, r):
    """What a person can do with a held invoice."""
    st.subheader("Your decision", anchor=False)
    for po in r["suggested"]:
        if st.button(f"Confirm {po}", type="primary", help="Uses this order and runs every check again."):
            after = pipeline.confirm_order(run["id"], r["file"], po)
            st.toast(f"{po} confirmed. {WORDS[after['final']]}.")
            st.rerun()
    warning = pipeline.over_order(run["id"], r["file"])
    if warning:
        st.write(safe(warning))
    note = st.text_input("Note for the record", key=f"note_{r['file']}", placeholder="Who agreed this, and why")
    with st.container(horizontal=True):
        for action, words in (("Approve", "Approve anyway"), ("Reject", "Reject")):
            if st.button(words, key=f"{action}_{r['file']}"):
                if note.strip():
                    pipeline.review(run["id"], r["file"], action, note.strip())
                    st.toast(f"{WORDS[action]}, and logged.")
                    st.rerun()
                else:
                    notice("Add a note first, so the next person knows why.")


def fields_read(reading):
    def shown(field):
        return field["text"] if field["status"] == "read" else Html(f'{cell(field["text"])} <span class="muted">{field["status"]}</span>')
    names = [("vendor_name", "Vendor name"), ("vendor_id", "Vendor ID"), ("invoice_number", "Invoice number"), ("invoice_date", "Invoice date"), ("po_number", "PO number")]
    rows = [[label, shown(reading[key])] for key, label in names] + [["Subtotal", shown(reading["subtotal"])]]
    rows += [[t["label"] or "Tax", shown(t["amount"])] for t in reading["tax"]] or [["Tax", Html('<span class="muted">not on page</span>')]]
    st.html(table(["Field", "As printed"], rows + [["Total", shown(reading["total"])]], codes=(0,)))
    st.html(table(["Item", "Quantity", "Unit price", "Amount"], [[shown(line[k]) for k in ("description", "quantity", "unit_price", "amount")] for line in reading["line_items"]], numbers=(1, 2, 3)))


def invoice_view(run, r):
    waiting = [x["file"] for x in run["results"] if x["final"] == "Hold" and x["file"] != r["file"]]
    with st.container(horizontal=True):
        if st.button("Back to all results"):
            open_invoice(run["id"], None)
        if waiting and st.button(f"Next to review ({len(waiting)})"):
            open_invoice(run["id"], waiting[0])
    page, side = st.columns([5, 7], gap="large")
    saved = next(i for i in run["invoices"] if i["file"] == r["file"])
    with page, st.container(key="page"):
        shots = pictures(saved["sha"])
        for n, shot in enumerate(shots, 1):
            st.image(shot, caption=safe(r["file"]) + (f", page {n} of {len(shots)}" if len(shots) > 1 else ""), width="stretch")
        if not shots:
            notice(f"{r['file']} can't be shown, because the file can't be opened.")
    with side:
        reason, next_step = report.outcome(r)
        with st.container(key=f"verdict_{LOOK[r['final']]}"):
            st.html(tag(r["final"], r["noted"]))
            st.title(safe(report.headline(r)[0]), anchor=False)
            st.html(f'<p>{cell(reason)}</p><p class="next">What to do: {cell(next_step)}</p>')
        facts = [("Vendor", r["vendor"] or "Not readable"), ("Invoice number", r["invoice_number"] or "Missing"), ("Order", r["order"] or ("Suggested: " + ", ".join(r["suggested"]) if r["suggested"] else "None")), ("Invoice date", day(r["date"]) or "Not readable"),
                 ("Printed total", rules.rupees(r["total"]) if r["total"] else "Not readable")]
        facts += [("Calculated total", rules.rupees(r["amount"]))] if r["amount"] and not r["total"] else []
        if r["checks"]:
            st.html('<dl class="facts">' + "".join(f"<div><dt>{k}</dt><dd>{cell(v)}</dd></div>" for k, v in facts) + "</dl>")
        log = [a for a in run["actions"] if a["file"] == r["file"]]
        if log:
            st.html(table(["Reviewed", "Action", "Note"], [[when(a["at"]), a["action"], a["note"]] for a in log], codes=(0, 1)))
        wrong = [c for c in r["checks"] if c["result"] in ("Hold", "Reject")]
        if wrong:
            st.subheader("What doesn't match", anchor=False)
            st.html(table(["", "Invoice says", "Should be", "Difference"], [[c["check"], rules.show(c["invoice"], c["unit"]), rules.show(c["order"], c["unit"]) or "Present and readable",
                                                                            rules.show(c["difference"], c["unit"], signed=True)] for c in wrong], numbers=(3,), look="plain checks"))
        if r["final"] == "Hold":
            reviewer(run, r)
        if r["checks"]:
            words = {"Pass": "Pass", "Note": "Pass, noted", "Not checked": Html('<span class="muted">Not checked</span>')}
            rows = [[c["check"], rules.show(c["invoice"], c["unit"]), rules.show(c["order"], c["unit"]), rules.show(c["difference"], c["unit"], signed=True) if c["difference"] not in ("0", "0.00") else "",
                     words.get(c["result"]) or Html(f'<span class="tag {LOOK[c["result"]]}">Fail</span>')] for c in r["checks"]]
            passed = sum(c["result"] in ("Pass", "Note") for c in r["checks"])
            with st.expander(f"All {len(rows)} checks ({passed} passed)"):
                st.html(table(["Check", "Invoice", "Order or sum", "Difference", "Result"], rows, numbers=(3,), codes=(4,), look="plain checks"))
            with st.expander("Everything read from the page"):
                fields_read(saved["reading"])
            with st.expander("As JSON"):
                st.json(report.as_json(r["file"], saved["reading"], r))


def results_page():
    history = store.runs()
    if not history:
        with hero("results", "Results", "Nothing has been run yet."):
            if st.button("Set up a run", type="primary"):
                st.switch_page(RUN)
        return
    asked = st.query_params.get("run", "")
    number = int(asked) if asked.isdigit() and any(h["id"] == int(asked) for h in history) else history[0]["id"]
    run = store.load(number)
    file = st.query_params.get("file")
    opened = next((r for r in run["results"] if r["file"] == file), None)
    if opened:
        return invoice_view(run, opened)
    row = next(h for h in history if h["id"] == number)
    heading = hero("results", "Results", f"Run {number}, {when(run['started'])}, {safe(row['source'])}, read with {'Claude' if run['mode'] == 'claude' else reader.SERVICE}"
              + (", checked against earlier runs." if run["memory"] else "."))
    if not run["results"]:
        return notice("This run has no results. " + {"Running": "It is still going; the Run screen shows it live."}.get(pipeline.state(row), "It stopped before the end, so run it again."))
    every = [report.as_json(i["file"], i["reading"], i["result"]) for i in run["invoices"]]
    heading.download_button("Excel report", report.workbook(run), f"invoice_run_{number}.xlsx", type="primary")
    heading.download_button("JSON", json.dumps(every, indent=2, ensure_ascii=False), f"invoice_run_{number}.json", "application/json")
    summary(run)
    invoices, differences, orders = st.tabs(["Invoices", "All differences", "Orders"])
    with invoices:
        invoice_list(run)
    with differences:
        difference_list(run)
    with orders:
        order_list(run)


# ---- History -----------------------------------------------------------------------------------------------------------

def history_page():
    rows = store.runs()
    hero("history", "History", f"{len(rows)} run{'' if len(rows) == 1 else 's'}, newest first." if rows else "Every run will be listed here.")
    if not rows:
        return
    heads = ["Run", "Started", "Invoices from", "Read with", "Invoices", "Approved", "On hold", "Rejected", "Approved value", "Status"]
    line = lambda values, look: Html(f'<div class="runs {look}">' + "".join(f"<span{' class=num' if 4 <= i <= 8 else ''}>{cell(v)}</span>" for i, v in enumerate(values)) + "</div>")
    st.container(key="row_head").columns([12, 1])[0].html(line(heads, "items-head"))
    for row in rows:
        ends = [final for final, _ in row["finals"]]
        value = sum((amount for final, amount in row["finals"] if final == "Approve"), Decimal(0))
        with st.container(key=f"row_{row['id']}"):
            wide, narrow = st.columns([12, 1], vertical_alignment="center")
            wide.html(line([row["id"], when(row["started"]), row["source"], "Claude" if row["mode"] == "claude" else "API", len(ends),
                            ends.count("Approve"), ends.count("Hold"), ends.count("Reject"), rules.rupees(value), pipeline.state(row)], ""))
            if narrow.button("Open", key=f"run_{row['id']}"):
                st.switch_page(RESULTS, query_params={"run": str(row["id"])})


# ---- Sign in -----------------------------------------------------------------------------------------------------------

def sign_in():
    with st.container(key="gate"):
        st.title("Norvane Appliances", anchor=False)
        st.write("Sign in to raise orders and check invoices.")
        with st.form("sign_in"):
            company = st.text_input("Company ID")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                right = os.environ.get("APP_PASSWORD", LOGIN["password"])
                if company.strip().lower() == LOGIN["company"] and hmac.compare_digest(password.encode(), right.encode()):
                    st.session_state.signed_in = True
                    st.rerun()
                notice("That company ID and password don't match.")
        if LOGIN["show_demo_login"] and "APP_PASSWORD" not in os.environ:
            st.caption(f"Demo login: {LOGIN['company']} and {LOGIN['password']}")


def sign_out():
    st.session_state.clear()


RUN = st.Page(run_page, title="Run", url_path="run", default=True)
RESULTS = st.Page(results_page, title="Results", url_path="results")
HISTORY = st.Page(history_page, title="History", url_path="history")
ORDERS = st.Page(orders_page, title="Orders", url_path="orders")

st.set_page_config(page_title="Invoice checker", layout="wide", initial_sidebar_state="collapsed")
st.html(Path(__file__).with_name("style.css"))
pages = st.navigation([ORDERS, RUN, RESULTS, HISTORY], position="top" if st.session_state.get("signed_in") else "hidden")
if st.session_state.get("signed_in"):
    # Open every screen at its top. The number changes with the address, so the script runs again only when the screen does.
    address = hash((pages.url_path, st.query_params.get("run"), st.query_params.get("file")))
    st.container(key="jump").html(f"<script>/* {address} */ document.querySelector('[data-testid=stMain]').scrollTo(0, 0)</script>", unsafe_allow_javascript=True)
    pages.run()
    with st.container(key="foot", horizontal=True, vertical_alignment="center"):
        st.write("Signed in as Norvane Appliances")
        st.button("Sign out", on_click=sign_out)
else:
    sign_in()
