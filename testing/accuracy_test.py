"""Measures how well invoices are read and decided, against answer_key.json. Only this script ever reads the answer key.

python testing/accuracy_test.py rules            perfect readings, to test the rules on their own
python testing/accuracy_test.py claude           real readings through Claude Code
python testing/accuracy_test.py api              real readings through the API
python testing/accuracy_test.py claude --images  compare your Gemini images with the answer key before using them
"""
import argparse
import io
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import orders as orders_file
import reader
import report
import rules

KEY = json.loads((HERE / "answer_key.json").read_text())
KINDS = ["digital", "scanned", "handwritten", "worn"]
HEADER = {"vendor_name": "words", "vendor_id": "code", "invoice_number": "code", "invoice_date": "date", "po_number": "code", "subtotal": "number", "total": "number"}
LINE = {"description": "words", "quantity": "number", "unit_price": "number", "amount": "number"}
SAME = {"words": lambda t: rules.plain(t), "code": lambda t: rules.plain(t), "date": rules.to_date, "number": rules.to_number}


def flatten(reading):
    """{field name: (kind of value, field)} for every field on the page, with the tax lines added up into one."""
    fields = {name: (kind, reading[name]) for name, kind in HEADER.items()}
    amounts = [t["amount"] for t in reading["tax"] if t["amount"]["status"] != "not on page"]
    numbers = [rules.to_number(a["text"]) for a in amounts if a["status"] == "read"]
    status = "not on page" if not amounts else "read" if len(numbers) == len(amounts) and None not in numbers else "unreadable"
    fields["tax"] = ("number", {"text": str(sum(numbers)) if status == "read" else "", "status": status})
    for n, line in enumerate(reading["line_items"], 1):
        fields.update({f"line {n} {name}": (kind, line[name]) for name, kind in LINE.items()})
    return fields


def compare(expected, got):
    """Return [(field, expected, read, verdict)]. A wrong value is worse than a cautious 'unreadable', so they are told apart."""
    rows, got = [], flatten(got) if got else {}
    want = flatten(expected)
    for name, (kind, w) in want.items():
        g = got.get(name, (kind, {"text": "", "status": "no reading"}))[1]
        if w["status"] == "read" == g["status"]:
            verdict = "right" if SAME[kind](w["text"]) == SAME[kind](g["text"]) else "wrong value"
        elif w["status"] == g["status"]:
            short, rest = rules.plain(g["text"]), iter(rules.plain(w["text"]) or rules.plain(g["text"]))
            verdict = "right" if all(c in rest for c in short) else "wrong value"
        else:
            verdict = "invented" if g["status"] == "read" else "missed"
        shown = g["text"] + (" (marked unreadable)" if g["status"] == "unreadable" and w["status"] == "read" else "") if g["text"] else g["status"]
        rows.append((name, w["text"] or w["status"], shown, verdict))
    rows += [(name, "nothing", g["text"] or g["status"], "invented") for name, (_, g) in got.items() if name not in want]
    return rows


def read_all(files, mode):
    """Read every PDF with the same code the app uses. {name: (reading or None, problem)}"""
    def one(path):
        try:
            pictures, text = reader.open_pdf(path.read_bytes())
            return path.name, (reader.read(pictures, text, mode), bool(text), None)
        except reader.ReadError as problem:
            return path.name, (None, False, str(problem))
    with ThreadPoolExecutor(reader.SETTINGS["parallel"]) as pool:
        return dict(pool.map(one, files))


def full_test(mode):
    names = json.loads((HERE / "file_names.json").read_text())  # which shuffled file is which invoice
    key = {i["n"]: i for i in KEY["invoices"]}
    if mode == "rules":
        readings = {name: (key[n]["fields"], key[n]["kind"] == "digital", None) for name, n in names.items()}
    else:
        readings = read_all([HERE / "invoices" / name for name in names], mode)
    vendors, orders = orders_file.VENDORS, orders_file.starting_orders()
    invoices = [rules.Invoice(name, reading, name, digital) for name, (reading, digital, problem) in readings.items() if not problem]
    results = {r["file"]: r for r in rules.decide_all(invoices, vendors, orders)}
    results |= {name: rules.unread(name, problem) for name, (_, _, problem) in readings.items() if problem}

    fields, decisions, wrong, verdicts = Counter(), Counter(), [], Counter()
    for name, n in names.items():
        want, got = key[n], results[name]
        rows = compare(want["fields"], readings[name][0])
        for field, expected, read, verdict in rows:
            fields[want["kind"], verdict == "right"] += 1
            verdicts[verdict] += 1
            if verdict != "right":
                wrong.append(f"| #{n} | {want['kind']} | {field} | {expected} | {read} | {verdict} |")
        right = (got["decision"], got["order"], got["suggested"]) == (want["decision"], want["order"], [want["suggest"]] if want["suggest"] else [])
        decisions[want["kind"], right] += 1
        if not right:
            wrong.append(f"| #{n} | {want['kind']} | DECISION | {want['decision']}: {want['why']} | {got['decision']}: {got['reason']} | wrong decision |")

    def score(counter, kinds):
        good, total = sum(counter[k, True] for k in kinds), sum(counter[k, ok] for k in kinds for ok in (True, False))
        return f"{good} of {total} ({good / total:.1%})"
    whole = {"vendors": vendors, "orders": orders, "earlier": [], "results": list(results.values())}
    sums, want = report.totals(whole), KEY["totals"]
    approved = sums["invoices"]["Approve"]
    got = {"invoices": sums["invoice_count"], "approved": approved[0], "approved_value": f"{approved[1]:.2f}", "held": sums["invoices"]["Hold"][0], "rejected": sums["invoices"]["Reject"][0],
           "orders": sums["order_count"], "orders_value": f"{sums['order_value']:.2f}", "matched": sums["orders"]["Matched"][0], "unmatched": sums["order_count"] - sums["orders"]["Matched"][0],
           "needs_review": sums["orders"]["Needs review"][0], "no_invoice": sums["orders"]["No invoice"][0]}
    model = "perfect readings, no AI" if mode == "rules" else reader.MODEL[mode]
    lines = [f"# Accuracy: {mode} mode", "", f"{datetime.now():%d %b %Y, %H:%M}. Read by: {model}. 15 invoices, {sum(fields.values())} fields.", "",
             "| Pages | Fields read right | Decisions right |", "|---|---|---|", f"| **All** | **{score(fields, KINDS)}** | **{score(decisions, KINDS)}** |",
             *[f"| {k.capitalize()} | {score(fields, [k])} | {score(decisions, [k])} |" for k in KINDS], "",
             f"Mistakes: {verdicts['wrong value']} wrong values, {verdicts['invented']} invented, {verdicts['missed']} missed (marked missing or unreadable when they could be read).", "",
             "Run totals: " + ("all match the answer key." if got == want else "different from the answer key: " + ", ".join(f"{k} {got[k]} instead of {want[k]}" for k in want if got[k] != want[k]) + "."), ""]
    lines += ["| Invoice | Page | Field | Should be | Was | Problem |", "|---|---|---|---|---|---|", *wrong] if wrong else ["Nothing was wrong."]
    text = "\n".join(lines) + "\n"
    (HERE / f"accuracy_{mode}.md").write_text(text)
    print(text)


def check_images(mode):
    from PIL import Image
    key, found = {i["n"]: i for i in KEY["invoices"]}, sorted(p for p in (HERE / "gemini_images").glob("*.*") if p.stem.isdigit())
    if not found:
        sys.exit("There are no images in testing/gemini_images yet.")
    good = []
    for path in found:
        shot = io.BytesIO()
        Image.open(path).convert("RGB").save(shot, "JPEG", quality=92)
        n = int(path.stem)
        try:
            rows = compare(key[n]["fields"], reader.read([shot.getvalue()], "", mode))
        except reader.ReadError as problem:
            print(f"\n#{n} {path.name}: {problem}")
            continue
        bad = [r for r in rows if r[3] != "right"]
        good += [] if bad else [n]
        print(f"\n#{n} {path.name}: {'every value matches' if not bad else f'{len(bad)} of {len(rows)} do not match, so use the code version'}")
        for field, expected, read, verdict in rows:
            print(f"  {'  ' if verdict == 'right' else 'X '}{field:22} should be {expected:32} image shows {read}")
    print("\nLook at each picture yourself too. Then run:\n  python testing/images_to_pdf.py --use " + " ".join(map(str, good)) if good else "\nNone of the images can be used.")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("mode", choices=["rules", "claude", "api"])
    args.add_argument("--images", action="store_true")
    args = args.parse_args()
    problem = None if args.mode == "rules" else reader.problem_with(args.mode)
    if problem:
        sys.exit(problem)
    check_images(args.mode) if args.images else full_test(args.mode)
