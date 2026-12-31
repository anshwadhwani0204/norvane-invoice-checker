"""The numbers for the summary, and the Excel report."""
import io
from datetime import date, datetime
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

import rules
from orders import value

DECISIONS = {"Approve": "Approved", "Hold": "On hold", "Reject": "Rejected", "Could not read": "Could not read"}
MONEY = "[>=10000000]##\\,##\\,##\\,##0.00;[>=100000]##\\,##\\,##0.00;#,##0.00"


def outcome(r):
    """The reason and next step to show. Once a person has overruled the app, theirs comes first."""
    if r["final"] == r["decision"]:
        return r["reason"], r["next_step"]
    return (f"{DECISIONS[r['final']]} by a reviewer: {r['review']['note'].rstrip('.')}. The app had put it on hold: {r['reason']}",
            "Ready to pay." if r["final"] == "Approve" else "Tell the vendor it won't be paid, and why.")


def headline(r):
    """What a clerk needs to know at a glance: a few words, and one short line of detail."""
    if r["final"] == "Could not read":
        return "File could not be read", r["reason"]
    if r["final"] != r["decision"]:
        return f"{DECISIONS[r['final']]} by a reviewer", r["review"]["note"]
    if r["decision"] == "Approve":
        if r["lump_sum"]:
            return "Total matches the order", "One lump sum, so items and prices could not be checked."
        return ("Small difference, within tolerance", r["reason"]) if r["noted"] else ("Matches the order", "Vendor, items, quantities, prices and total are all correct.")
    c = next(c for c in r["checks"] if c["result"] == r["decision"])  # the first check that led to this decision
    check, says, order = c["check"], rules.show(c["invoice"], c["unit"]), rules.show(c["order"], c["unit"])
    kind, _, item = check.partition(": ")
    higher = c["unit"] and not c["difference"].startswith("-")
    if check == "Approved vendor":
        return ("Vendor is not approved", f"{r['vendor']} is not on the approved list.") if r["decision"] == "Reject" else ("Not sure which vendor this is", c["reason"])
    if check == "Duplicate":
        return "Duplicate invoice", f"Same invoice as {c['order']} ({r['copy_of']})."
    if check == "Purchase order":
        title = "No PO number" if says == "Not printed" else "PO number problem"
        return title, f"Looks like {r['suggested'][0]}. Please confirm." if len(r["suggested"]) == 1 else c["reason"]
    if check in ("Invoice number", "Invoice date", "Total"):
        detail = f"Worked out from the lines: {rules.rupees(r['amount'])}." if check == "Total" and r["amount"] else c["next_step"]
        return f"{check} {'is missing' if says == 'Missing' else 'cannot be read'}", detail
    if kind == "Unit price":
        return f"Price is {'higher' if higher else 'lower'} than the order", f"{item}: billed at {says}, ordered at {order}."
    if kind == "Quantity" and c["unit"]:
        return "Billed for more than was ordered", f"{item}: {says} billed, {order} left on the order."
    if check == "Item is on the order":
        return "Item is not on the order", f"{says} is not on {r['order'] or 'the order'}."
    if "can't be read" in c["reason"]:
        return "Part of the page cannot be read", c["reason"]
    if kind.startswith("Line ") or check in ("Lines add up to the subtotal", "Subtotal + tax = total"):
        return "The sums don't add up", f"Printed as {says}, but it comes to {order}." if c["unit"] else c["reason"]
    if check == "Total at order prices":
        return f"Total is {'higher' if higher else 'lower'} than the order", f"Billed {says}, order price is {order}."
    return "Needs a closer look", c["reason"]


def as_json(file, reading, result=None):
    """One invoice in the fixed format. A field that is missing or unreadable is null, and unreadable ones are named."""
    number = lambda x: None if x is None else float(x)
    out = {"file": file, "vendor_name": None, "vendor_id": None, "invoice_number": None, "invoice_date": None, "po_number": None, "line_items": [],
           "subtotal": None, "tax": None, "total": None, "unreadable": []}
    if reading:
        i = rules.Invoice(file, reading)
        out |= {"vendor_name": i.vendor, "vendor_id": i.vendor_id, "invoice_number": i.number, "invoice_date": i.date and i.date.isoformat(), "po_number": i.po,
                "line_items": [{"description": n["item"], "quantity": number(n["qty"]), "unit_price": number(n["price"]), "amount": number(n["amount"])} for n in i.lines],
                "subtotal": number(i.subtotal), "tax": number(i.tax), "total": number(i.total),
                "unreadable": [k for k, v in reading.items() if isinstance(v, dict) and v["status"] == "unreadable"]
                + [f"line {n} {k}" for n, line in enumerate(reading["line_items"], 1) for k, v in line.items() if v["status"] == "unreadable"]
                + ["tax" for t in reading["tax"] if t["amount"]["status"] == "unreadable"]}
    if result:
        reason, next_step = outcome(result)
        out["check"] = {"decision": DECISIONS[result["final"]], "order": result["order"], "suggested_orders": result["suggested"], "reason": reason, "next_step": next_step,
                        "differences": [{"field": c["check"], "invoice": c["invoice"], "order": c["order"], "difference": c["difference"]}
                                        for c in result["checks"] if c["result"] in ("Hold", "Reject", "Note") and c["difference"] not in ("", "0")]}
    return out


def order_rows(run):
    """One row per order: is it matched, waiting for a person, partly invoiced, or has nothing come in?"""
    settled = run["earlier"] + [r for r in run["results"] if r["final"] == "Approve"]
    left = rules.open_book(run["vendors"], run["orders"], settled)["left"]
    rows = []
    for po, order in run["orders"].items():
        approved = [r for r in settled if r["order"] == po]
        waiting = [r for r in run["results"] if r["final"] == "Hold" and (r["order"] == po or po in r["suggested"])]
        still = [f"{rules.count(q)} of {line['item']}" for q, line in zip(left[po], order["lines"]) if q > 0]
        status = "Needs review" if waiting else "Matched" if approved and not still else "Partly invoiced" if approved else "No invoice"
        rows.append({"po": po, "date": order["date"], "vendor_id": order["vendor_id"], "vendor": run["vendors"][order["vendor_id"]],
                     "value": rules.cents(value(order["lines"])), "invoiced": sum((Decimal(r["amount"]) for r in approved), Decimal(0)),
                     "status": status, "left": " and ".join(still), "invoices": [r["file"] for r in approved + waiting]})
    return rows


def totals(run):
    """Orders and invoices are counted separately: one order can have two invoices, and some invoices have no order."""
    def tally(rows, key, amount):
        out = {}
        for r in rows:
            n, total = out.get(r[key], (0, Decimal(0)))
            out[r[key]] = (n + 1, total + Decimal(r[amount] or 0))
        return out
    orders, results = order_rows(run), run["results"]
    return {"invoices": {d: tally(results, "final", "amount").get(d, (0, Decimal(0))) for d in DECISIONS},
            "orders": {s: tally(orders, "status", "value").get(s, (0, Decimal(0))) for s in ("Matched", "Needs review", "Partly invoiced", "No invoice")},
            "invoice_count": len(results), "order_count": len(orders), "order_value": sum((o["value"] for o in orders), Decimal(0))}


def discrepancies(run):
    """One row for every difference that still needs someone's attention."""
    rows = []

    def add(r, field, order="", invoice="", difference="", unit="", reason="", next_step="", po=None):
        rows.append({"Vendor": r["vendor"], "Vendor ID": r["vendor_id"] or "", "PO number": po or r["order"] or ", ".join(r["suggested"]),
                     "Invoice number": r["invoice_number"], "File": r["file"], "Field": field, "Order value": (order, unit),
                     "Invoice value": (invoice, unit), "Difference": (difference, unit), "Reason": reason, "Next step": next_step})

    for r in run["results"]:
        if r["final"] == "Could not read":
            add(r, "File", reason=r["reason"], next_step=r["next_step"])
        elif r["final"] in ("Hold", "Reject"):
            failed = [c for c in r["checks"] if c["result"] in ("Hold", "Reject")]
            for c in [c for c in failed if c["result"] == "Reject"] if r["copy_of"] else failed:
                add(r, c["check"], c["order"], c["invoice"], c["difference"], c["unit"], c["reason"], c["next_step"])
    for o in order_rows(run):
        blank = {"vendor": o["vendor"], "vendor_id": o["vendor_id"], "order": o["po"], "suggested": [], "invoice_number": "", "file": ""}
        if o["status"] == "No invoice":
            add(blank, "Invoice", o["value"], "", "", "₹", "No invoice has come in for this order.", "Wait for it, or ask the vendor to send it.")
        elif o["status"] == "Partly invoiced":
            add(blank, "Order value", o["value"], o["invoiced"], o["invoiced"] - o["value"], "₹", f"{o['left']} still to be invoiced.", "Wait for the next invoice.")
    return rows


def workbook(run):
    """The Excel report: Summary, Unmatched, All invoices. Returns the file as bytes."""
    book, sums = Workbook(), totals(run)
    bold, grey = Font(bold=True), PatternFill("solid", fgColor="E9ECEB")

    def fill(sheet, rows, widths, heading_rows=(1,)):
        for r, row in enumerate(rows, 1):
            for c, cell in enumerate(row, 1):
                unit = ""
                if isinstance(cell, tuple):
                    cell, unit = cell
                if unit and cell not in ("", None):
                    cell = Decimal(cell)
                target = sheet.cell(r, c, float(cell) if isinstance(cell, Decimal) else cell)
                target.alignment = Alignment(vertical="top", wrap_text=isinstance(cell, str) and len(cell) > 30)
                if isinstance(cell, Decimal):
                    target.number_format = {"n": "#,##0.##", "%": '0.##"%"'}.get(unit, MONEY)
                elif isinstance(cell, (date, datetime)):
                    target.number_format = "dd mmm yyyy"
                elif isinstance(cell, str) and cell:
                    target.data_type = "s"  # invoice text is data: '=...' must never run as a formula
                if r in heading_rows:
                    target.font, target.fill = bold, grey
        for c, width in enumerate(widths, 1):
            sheet.column_dimensions[sheet.cell(1, c).column_letter].width = width

    started = datetime.fromisoformat(run["started"]).strftime("%d %b %Y, %H:%M")
    unmatched = [(n, v) for s, (n, v) in sums["orders"].items() if s != "Matched"]
    rows = [[f"Invoice run {run['id']}", started, "Claude mode" if run["mode"] == "claude" else "API mode"], [],
            ["Orders", "Count", "Value incl. GST (₹)"], ["Total", sums["order_count"], sums["order_value"]],
            ["Matched", *sums["orders"]["Matched"]], ["Unmatched", sum(n for n, _ in unmatched), sum((v for _, v in unmatched), Decimal(0))],
            ["   Needs review", *sums["orders"]["Needs review"]], ["   Partly invoiced", *sums["orders"]["Partly invoiced"]],
            ["   No invoice received", *sums["orders"]["No invoice"]], [],
            ["Invoices", "Count", "Value incl. GST (₹)"], ["Total", sums["invoice_count"], sum((v for _, v in sums["invoices"].values()), Decimal(0))],
            *[[DECISIONS[d], *sums["invoices"][d]] for d in DECISIONS], [],
            ["Orders and invoices are counted separately: one order can have two invoices, and some invoices have no order."],
            ["Where a printed total could not be read, the value is worked out from the lines and tax."]]
    fill(book.active, rows, (26, 20, 22), heading_rows=(1, 3, 11))
    for r in (3, 11):
        for c in (2, 3):
            book.active.cell(r, c).alignment = Alignment(horizontal="right")
    book.active.title = "Summary"
    for note in (len(rows) - 1, len(rows)):
        book.active.cell(note, 1).alignment = Alignment(wrap_text=False)

    problems = discrepancies(run)
    headings = ["Vendor", "Vendor ID", "PO number", "Invoice number", "File", "Field", "Order value", "Invoice value", "Difference", "Reason", "Next step"]
    sheet = book.create_sheet("Unmatched")
    fill(sheet, [headings] + [[p[h] for h in headings] for p in problems], (30, 10, 11, 17, 15, 30, 18, 18, 14, 62, 44))
    sheet.freeze_panes, sheet.auto_filter.ref = "A2", sheet.dimensions

    sheet = book.create_sheet("All invoices")
    headings = ["File", "Vendor", "Vendor ID", "Invoice number", "Invoice date", "PO number", "Suggested PO", "Printed total (₹)", "Decision", "Reason", "Next step", "Reviewer"]
    fill(sheet, [headings] + [[r["file"], r["vendor"], r["vendor_id"] or "", r["invoice_number"], date.fromisoformat(r["date"]) if r["date"] else "",
                               r["order"] or "", ", ".join(r["suggested"]), (r["total"] or "", "₹"), DECISIONS[r["final"]], *outcome(r),
                               ": ".join(filter(None, (r.get("review") or {}).values()))] for r in run["results"]],
         (15, 30, 10, 17, 13, 11, 13, 17, 14, 62, 44, 30))
    sheet.freeze_panes, sheet.auto_filter.ref = "A2", sheet.dimensions
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
