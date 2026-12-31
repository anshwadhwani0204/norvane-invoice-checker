"""Every decision the app makes.

There is no AI, no file and no screen in here, so the same invoices and orders always give the same answers.
Read it from the bottom up: decide_all() takes the invoices in date order, decide() runs one invoice through the
checks, and each check returns rows that say what was compared and whether it passed.
"""
import re
import tomllib
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from pathlib import Path

_settings = tomllib.loads(Path(__file__).with_name("settings.toml").read_text())["rules"]
ROUNDING, PERCENT, RUPEES, GST = (Decimal(str(_settings[k])) for k in
                                  ("arithmetic_rupees", "amount_percent", "amount_rupees", "gst_percent"))
STAGES = ["Open", "Read", "Vendor", "Duplicate", "Order", "Checks", "Decision"]
RANK = {"Pass": 0, "Not checked": 0, "Note": 1, "Hold": 2, "Reject": 3}


# ---- turning what was read into values ------------------------------------------------------------------------------

def to_number(text):
    """'Rs. 24,072.00' -> 24072.00, '5,000 nos' -> 5000. None if there is no number."""
    found = re.search(r"-?\d[\d,]*(?:\.\d+)?", text or "")
    return Decimal(found.group().replace(",", "")) if found else None


def to_date(text):
    """Indian invoices put the day first, so 02/12/2026 is 2 December."""
    plain_text = re.sub(r"[\s,./-]+", " ", re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", text or "", flags=re.I)).strip()
    for pattern in ("%d %m %Y", "%d %m %y", "%d %b %Y", "%d %B %Y", "%d %b %y", "%d %B %y", "%Y %m %d", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(plain_text, pattern).date()
        except ValueError:
            pass
    return None


class Invoice:
    """One reading as values the rules can compare. Anything missing or unreadable is None, never a guess."""

    def __init__(self, file, reading, sha="", digital=False):
        def value(field, convert=str):
            return convert(field["text"]) if field["status"] == "read" else None
        self.file, self.sha, self.reading = file, sha, reading
        self.vendor = value(reading["vendor_name"])
        self.vendor_id = value(reading["vendor_id"], lambda t: t.upper().replace(" ", ""))
        self.number, self.number_text = value(reading["invoice_number"]), reading["invoice_number"]["text"]
        self.date = value(reading["invoice_date"], to_date)
        self.po, self.po_status = value(reading["po_number"]), reading["po_number"]["status"]
        self.subtotal, self.total = value(reading["subtotal"], to_number), value(reading["total"], to_number)
        self.lines = [{"item": value(line["description"]), "qty": value(line["quantity"], to_number),
                       "price": value(line["unit_price"], to_number), "amount": value(line["amount"], to_number)}
                      for line in reading["line_items"]]
        self.lump_sum = all(line["quantity"]["status"] == "not on page" for line in reading["line_items"])
        printed = [t for t in reading["tax"] if t["amount"]["status"] != "not on page"]
        amounts = [value(t["amount"], to_number) for t in printed]
        self.tax_printed = bool(printed)
        self.tax = sum(amounts) if printed and None not in amounts else None
        rates = [re.search(r"(\d+(?:\.\d+)?)\s*%", t["label"]) for t in printed]
        self.tax_rate = sum(Decimal(r.group(1)) for r in rates) if printed and all(rates) else None
        everything = [f for f in reading.values() if isinstance(f, dict)] + [t["amount"] for t in reading["tax"]] + \
                     [f for line in reading["line_items"] for f in line.values()]
        self.unreadable = sum(f["status"] == "unreadable" for f in everything)
        self.gap = bool(re.search(r"\d\s+\d", self.number or ""))  # 4 8: perhaps a character has worn away
        self.clearness = (self.unreadable + self.gap, not digital, sha, file)  # smallest is clearest; real text beats a picture

    @property
    def lines_total(self):
        """What the printed lines add up to, or None if any of them is missing or unreadable."""
        amounts = [line["amount"] if line["amount"] is not None else
                   line["qty"] * line["price"] if None not in (line["qty"], line["price"]) else None for line in self.lines]
        return sum(amounts) if amounts and None not in amounts else None

    @property
    def calculated_total(self):
        """Subtotal plus tax, worked out from what is printed. Only ever shown labelled as calculated."""
        base = self.subtotal if self.subtotal is not None else self.lines_total
        if base is None or (self.tax_printed and self.tax is None):
            return None
        return cents(base + (self.tax or 0))


# ---- small helpers ---------------------------------------------------------------------------------------------------

def cents(x):
    return Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _commas(digits):  # 328653 -> 3,28,653
    head, tail = digits[:-3], digits[-3:]
    return re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail if head else tail


def rupees(x):
    whole, paise = str(cents(abs(Decimal(x)))).split(".")
    return ("-" if Decimal(x) < 0 else "") + "₹" + _commas(whole) + "." + paise


def count(x):
    whole, _, part = f"{abs(Decimal(x)):f}".partition(".")
    return ("-" if Decimal(x) < 0 else "") + _commas(whole) + ("." + part.rstrip("0") if part.rstrip("0") else "")


def show(value, unit, signed=False):
    """A stored value as people write it. unit is '₹', 'n' for a quantity, '%' or '' for plain text."""
    if value in ("", None) or not unit:
        return value or ""
    plus = "+" if signed and Decimal(value) > 0 else ""
    return plus + {"₹": rupees, "n": count, "%": lambda v: count(v) + "%"}[unit](value)


def row(stage, check, result, invoice="", order="", difference="", unit="", reason="", next_step=""):
    """One line of the checks table. result is Pass, Note, Not checked, Hold or Reject."""
    return {"stage": stage, "check": check, "result": result, "invoice": "" if invoice is None else str(invoice),
            "order": "" if order is None else str(order), "difference": str(difference), "unit": unit,
            "reason": reason, "next_step": next_step}


def within_tolerance(difference, base):
    return abs(difference) <= RUPEES and abs(difference) <= abs(base) * PERCENT / 100


def words(name):
    """The words that tell two companies apart: 'M/s Kavrix Fasteners LLP' -> kavrix, fasteners."""
    return [w for w in re.findall(r"[a-z0-9]+", (name or "").lower()) if w not in ("m", "s", "pvt", "ltd", "private", "limited", "llp")]


def alike(a, b):
    """How much of the shorter description is found in the other, from 0 to 1, in any word order.

    Sizes must agree, so a 60 mm bolt is never a 50 mm bolt. Words may differ by a misread letter.
    """
    a, b = (re.findall(r"\d+(?:\.\d+)?|[a-z]+", (s or "").lower()) for s in (a, b))
    sizes_a, sizes_b = ({w for w in part if w[0].isdigit()} for part in (a, b))
    if not a or not b or (sizes_a - sizes_b and sizes_b - sizes_a):
        return 0
    short, long = sorted((a, b), key=len)
    return sum(any(x == y or (x.isalpha() and SequenceMatcher(None, x, y).ratio() >= 0.8) for y in long) for x in short) / len(short)


def plain(number):
    return re.sub(r"[^A-Z0-9]", "", (number or "").upper())


def best_line(item, lines):
    """Which order line an invoice line is for, or None. 'Hex bolt M8, 50 mm' finds 'M8 hex bolt, 50 mm'."""
    score, place = max((alike(item, line["item"]), -i) for i, line in enumerate(lines))
    return -place if score >= 0.6 else None


# ---- the checks ------------------------------------------------------------------------------------------------------

def check_vendor(inv, vendors):
    """Return the vendors it could be, and one row."""
    printed = words(inv.vendor)
    fits = [v for v, name in vendors.items() if printed and set(printed) <= set(words(name)) and words(name)[0] in printed]
    near = [v for v, name in vendors.items() if v not in fits and printed and (
        set(words(name)) <= set(printed) or SequenceMatcher(None, " ".join(printed), " ".join(words(name))).ratio() >= .85)]
    on_page = " ".join(filter(None, (inv.vendor_id, inv.vendor)))

    def say(result, who=(), reason="", next_step="Check who sent it before going further."):
        return list(who), row("Vendor", "Approved vendor", result, on_page or "Not readable",
                              ", ".join(f"{v} {vendors[v]}" for v in who), reason=reason, next_step=next_step if reason else "")

    if inv.vendor_id in vendors and (inv.vendor_id in fits or not inv.vendor):
        return say("Pass", [inv.vendor_id])
    if inv.vendor_id and (inv.vendor_id in vendors or fits):
        owner = vendors.get(inv.vendor_id, "nobody on the approved list")
        return say("Hold", fits or [inv.vendor_id], f"The vendor ID {inv.vendor_id} belongs to {owner}, but the name on the page is {inv.vendor}.")
    if len(fits) == 1:
        return say("Pass", fits)
    if fits:
        return say("Hold", fits, f"The name “{inv.vendor}” fits more than one approved vendor: {' and '.join(vendors[v] for v in fits)}.")
    if not inv.vendor:
        return say("Hold", (), "The vendor's name can't be read.")
    if near:
        return say("Hold", near, f"The name “{inv.vendor}” is close to {vendors[near[0]]} but not the same.")
    return say("Reject", (), f"{inv.vendor} is not on the approved vendor list.",
               "Do not pay. Ask procurement if anyone ordered this.")


def same_invoice(a, b):
    """Same vendor and number. If part of a number can't be read: same vendor, date and total, and nothing readable conflicts.

    A gap between two digits, as in 4 8, may be a character that has worn away, so it is treated the same way.
    """
    x, y = plain(a["number"]), plain(b["number"])
    if a["vendor"] != b["vendor"] or not x or not y:
        return False
    if a["read"] and b["read"] and x == y:
        return True
    if a["clear"] and b["clear"]:
        return False
    if None in (a["date"], a["total"]) or (a["date"], a["total"]) != (b["date"], b["total"]):
        return False
    short, rest = min(x, y, key=len), iter(max(x, y, key=len))
    return all(character in rest for character in short)  # every readable character appears, in the same order


def find_copies(invoices, vendors, earlier=()):
    """{file: the clearer copy it repeats}. Invoices approved in earlier runs come first, then clearest first."""
    def identity(i):
        who = check_vendor(i, vendors)[0]
        return {"file": i.file, "vendor": who[0] if len(who) == 1 else " ".join(words(i.vendor)), "number": i.number_text,
                "read": i.number is not None, "clear": i.number is not None and not i.gap, "date": i.date and i.date.isoformat(), "total": i.total}
    kept = [{"file": f"{r['file']} in run {r['run']}", "vendor": r["vendor_id"], "number": r["invoice_number"], "read": True, "clear": True,
             "date": r["date"], "total": r["total"] and Decimal(r["total"])} for r in earlier]
    copies = {}
    for me in map(identity, sorted(invoices, key=lambda i: i.clearness)):
        original = next((k for k in kept if same_invoice(me, k)), None)
        if original:
            copies[me["file"]] = original
        else:
            kept.append(me)
    return copies


def check_duplicate(inv, original):
    name = "Duplicate"
    if original:
        how = "" if inv.number and plain(inv.number) == plain(original["number"]) else " Part of the number is missing or can't be read, but the vendor, date and total are the same and every readable character agrees."
        return row("Duplicate", name, "Reject", inv.number_text, original["number"],
                   reason=f"This is a second copy of invoice {original['number']} ({original['file']}).{how}",
                   next_step="Do not pay it again.")
    if not plain(inv.number_text):
        return row("Duplicate", name, "Not checked", "No invoice number to compare")
    return row("Duplicate", name, "Pass", inv.number_text)


def check_order(inv, candidates, book, confirmed=None):
    """Return the order to compare with, the orders to suggest, and one row."""
    name, orders = "Purchase order", book["orders"]
    if confirmed:
        return orders[confirmed], [], row("Order", name, "Pass", inv.po or "Not printed", f"{confirmed}, confirmed by a reviewer")
    digits = re.sub(r"\D", "", inv.po or "")
    found = next((o for po, o in orders.items() if inv.po and (plain(po) == plain(inv.po) or digits == plain(inv.po) == re.sub(r"\D", "", po))), None)
    if found and found["vendor_id"] in candidates:
        return found, [], row("Order", name, "Pass", inv.po, found["po"])
    if found:
        problem = f"{found['po']} belongs to {book['vendors'][found['vendor_id']]}, not to this vendor."
    elif inv.po:
        problem = f"{inv.po} is not in the orders file."
    else:
        problem = "The purchase order number can't be read." if inv.po_status == "unreadable" else "No purchase order number is printed."
    still_open = [o for o in orders.values() if o["vendor_id"] in candidates and any(q > 0 for q in book["left"][o["po"]])]

    def could_be(order):
        if inv.lump_sum:
            worth = order_value(order, book["left"][order["po"]])
            return inv.total is not None and within_tolerance(inv.total - worth, worth)
        return all(best_line(line["item"], order["lines"]) is not None for line in inv.lines)

    fits = [o["po"] for o in still_open if could_be(o)]
    if len(fits) == 1:
        more, step = f" The items match one open order from this vendor: {fits[0]}.", f"Confirm {fits[0]} if it is the right order."
    elif fits:
        more, step = f" It could be any of {', '.join(fits)}.", "Choose the right order, or ask the vendor for its number."
    elif still_open:
        more, step = f" None of this vendor's open orders ({', '.join(o['po'] for o in still_open)}) has these items.", "Ask the vendor which order this is for."
    else:
        more, step = " This vendor has no open orders.", "Ask procurement if anyone ordered this."
    return (orders[fits[0]] if len(fits) == 1 else None), fits, \
        row("Order", name, "Hold", inv.po or "Not printed", ", ".join(fits), reason=problem + more, next_step=step)


def check_fields(inv):
    """The number, date and total must be there. Anything else that is printed but can't be read also needs a person."""
    rows, calculated = [], inv.calculated_total
    for key, label, value in (("invoice_number", "Invoice number", inv.number), ("invoice_date", "Invoice date", inv.date),
                              ("total", "Total", inv.total)):
        field = inv.reading[key]
        if value is not None:
            rows.append(row("Checks", label, "Pass", field["text"]))
            continue
        missing = field["status"] == "not on page"
        reason = f"The {label.lower()} is missing." if missing else f"The {label.lower()} can't be read."
        step = "Ask the vendor to send the invoice again with it." if missing else "Check the original, or ask the vendor for a clean copy."
        if key == "total" and calculated is not None:
            reason += f" The lines plus tax add up to {rupees(calculated)} (calculated, not printed)."
        rows.append(row("Checks", label, "Hold", "Missing" if missing else field["text"] or "Not readable",
                        reason=reason, next_step=step))
    others = [("Subtotal", inv.reading["subtotal"])] + [(t["label"] or "Tax", t["amount"]) for t in inv.reading["tax"]]
    for n, line in enumerate(inv.reading["line_items"], 1):
        others += [(f"Line {n} {part.replace('_', ' ')}", field) for part, field in line.items()]
    for label, field in others:
        if field["status"] == "unreadable":
            rows.append(row("Checks", label, "Hold", field["text"] or "Not readable",
                            reason=f"{label} is printed but can't be read.", next_step="Check the original, or ask the vendor for a clean copy."))
    return rows


def check_arithmetic(inv):
    """Each sum on the page must hold to within a rupee."""
    rows = []

    def compare(label, printed, worked_out, sentence):
        if printed is None or worked_out is None:
            return rows.append(row("Checks", label, "Not checked", printed, worked_out, unit="₹"))
        gap = cents(printed - worked_out)
        wrong = abs(gap) > ROUNDING
        rows.append(row("Checks", label, "Hold" if wrong else "Pass", cents(printed), cents(worked_out), gap, "₹",
                        sentence.format(rupees(printed), rupees(worked_out), rupees(abs(gap)), "too high" if gap > 0 else "too low") if wrong else "",
                        "Ask the vendor for a corrected invoice." if wrong else ""))

    for n, line in enumerate(inv.lines, 1):
        if None not in (line["qty"], line["price"]):
            compare(f"Line {n}: quantity × price", line["amount"], line["qty"] * line["price"],
                    f"Line {n} is printed as {{}}, but quantity × price is {{}}. That is {{}} {{}}.")
    if inv.reading["subtotal"]["status"] != "not on page":
        compare("Lines add up to the subtotal", inv.subtotal, inv.lines_total, "The subtotal is printed as {}, but the lines add up to {}. That is {} {}.")
    compare("Subtotal + tax = total", inv.total, inv.calculated_total,
            "The total is printed as {}, but the lines plus tax add up to {}. That is {} {}.")
    return rows


def order_value(order, quantities=None):
    """Value including GST, for the whole order or for the quantities given."""
    quantities = quantities or [line["qty"] for line in order["lines"]]
    return sum((q * line["price"] for q, line in zip(quantities, order["lines"])), Decimal(0)) * (1 + GST / 100)


def check_against_order(inv, order, left, who):
    """Compare with the order. Returns rows, and the quantity billed for each order line."""
    rows, po, billed, matched = [], order["po"], {}, True

    def total_row(expected):
        if inv.total is None:
            return rows.append(row("Checks", "Total at order prices", "Not checked", "", cents(expected), unit="₹"))
        gap = cents(inv.total - expected)
        percent = cents(abs(gap) / expected * 100) if expected else 100
        over = "more" if gap > 0 else "less"
        if abs(gap) <= ROUNDING:
            result, reason = "Pass", ""
        elif within_tolerance(gap, expected):
            result, reason = "Note", f"The total is {rupees(abs(gap))} ({percent}%) {over} than the order price, which is within tolerance."
        else:
            result, reason = "Hold", f"The total is {rupees(abs(gap))} ({percent}%) {over} than the order price for what was billed."
        rows.append(row("Checks", "Total at order prices", result, cents(inv.total), cents(expected), gap, "₹", reason,
                        "Ask the vendor for a corrected invoice." if result == "Hold" else ""))

    if inv.lump_sum:
        if not any(q > 0 for q in left):
            return [row("Checks", "Left to invoice", "Hold", "One lump sum", "0", reason=f"{po} is already fully invoiced, so nothing is left to bill.",
                        next_step="Ask the vendor what this invoice is for.")], {}
        rows.append(row("Checks", "Items, quantities and prices", "Note", "One lump sum", f"{len(order['lines'])} priced item(s)",
                        reason="It was billed as one lump sum, so quantities and prices could not be checked."))
        total_row(order_value(order, left))
        return rows, {i: q for i, q in enumerate(left)}

    for line in inv.lines:
        place = best_line(line["item"], order["lines"]) if line["item"] else None
        if place is None or line["qty"] is None:
            matched = False
            if line["item"] and place is None:
                rows.append(row("Checks", "Item is on the order", "Hold", line["item"], "Not on " + po,
                                reason=f"“{line['item']}” is not on {po}.", next_step="Ask procurement if it was ordered separately."))
            elif line["item"]:
                rows.append(row("Checks", f"Quantity: {order['lines'][place]['item']}", "Hold", "No quantity", count(left[place]),
                                reason=f"No quantity is given for {line['item']}.", next_step="Ask the vendor for an itemised invoice."))
            continue
        ordered = order["lines"][place]
        billed[place] = billed.get(place, 0) + line["qty"]
        if line["price"] is None:
            continue
        extra = line["qty"] * (line["price"] - ordered["price"]) * (1 + GST / 100)
        base = line["qty"] * ordered["price"] * (1 + GST / 100)
        fine = within_tolerance(extra, base)
        result = "Pass" if not extra else "Note" if fine else "Hold"
        rows.append(row("Checks", f"Unit price: {ordered['item']}", result, line["price"], ordered["price"], line["price"] - ordered["price"], "₹",
                        "" if result != "Hold" else f"{who} billed {ordered['item']} at {rupees(line['price'])}; the order says {rupees(ordered['price'])}. "
                        f"That is {rupees(abs(extra))} {'more' if extra > 0 else 'less'} than agreed, including GST.",
                        "Ask the vendor for a corrected invoice." if result == "Hold" else ""))
    for place, quantity in billed.items():
        ordered, over = order["lines"][place], quantity - left[place]
        if over <= 0:
            reason = ""
        elif left[place] <= 0:
            reason = f"{ordered['item']} on {po} is already fully invoiced, so nothing is left to bill."
        else:
            untouched = left[place] == ordered["qty"]
            reason = (f"{who} billed {count(quantity)} of {ordered['item']}; {count(left[place])} {'were ordered' if untouched else 'are left on ' + po}. "
                      f"That is {count(over)} too many, worth {rupees(over * ordered['price'] * (1 + GST / 100))} including GST.")
        rows.append(row("Checks", f"Quantity: {ordered['item']}", "Hold" if over > 0 else "Pass", quantity, left[place], over, "n", reason,
                        "Check the quantity with the team that received it, then ask for a corrected invoice." if over > 0 else ""))
    base = inv.subtotal if inv.subtotal is not None else inv.lines_total
    rate = inv.tax_rate if inv.tax_rate is not None else cents(inv.tax / base * 100) if inv.tax is not None and base else None
    if rate is not None:
        wrong = abs(rate - GST) > Decimal("0.1")
        rows.append(row("Checks", "GST rate", "Hold" if wrong else "Pass", rate, GST, rate - GST, "%",
                        f"GST is charged at {count(rate)}%; the order uses {count(GST)}%." if wrong else "",
                        "Ask the vendor for a corrected invoice." if wrong else ""))
    if matched and billed:
        total_row(order_value(order, [billed.get(i, 0) for i in range(len(order["lines"]))]))
    return rows, billed


# ---- one invoice, then all of them -------------------------------------------------------------------------------------

def open_book(vendors, orders, approved=()):
    """What is still left to invoice on every order, after the invoices already approved."""
    book = {"vendors": vendors, "orders": orders, "left": {po: [line["qty"] for line in o["lines"]] for po, o in orders.items()},
            "parts": dict.fromkeys(orders, 0)}
    for result in approved:
        take(book, result)
    return book


def take(book, result):
    """An approved invoice uses up the quantity it billed. Held and rejected ones use up nothing."""
    if result["order"] in book["left"]:
        book["parts"][result["order"]] += 1
        for place, quantity in result["billed"].items():
            book["left"][result["order"]][int(place)] -= Decimal(quantity)


def approval_reason(order, rows, billed, book):
    po, left = order["po"], [q - billed.get(i, 0) for i, q in enumerate(book["left"][order["po"]])]
    notes = [r["reason"] for r in rows if r["result"] == "Note" and r["reason"]]
    if notes and any(r["check"] == "Total at order prices" and r["result"] == "Pass" for r in rows):
        notes.insert(0, f"The total matches {po}.")
    reason = " ".join(notes) or f"The vendor, items, quantities, prices and total all match {po}."
    remaining = [f"{count(q)} of {line['item']}" for q, line in zip(left, order["lines"]) if q > 0]
    if remaining:
        return reason + f" This is part {book['parts'][po] + 1} of the order; {' and '.join(remaining)} still to be invoiced."
    return reason + (f" {po} is now fully invoiced." if book["parts"][po] else "")


def decide(inv, book, original=None, confirmed=None, tell=lambda *_: None):
    """Run one invoice through every check. Every check runs, even after one fails; the most serious result wins."""
    rows = []

    def stage(name, new, text):
        rows.extend(new)
        tell(inv.file, name, max((r["result"] for r in new), key=RANK.get), text)

    tell(inv.file, "Vendor", "Running", "")
    who, checked = check_vendor(inv, book["vendors"])
    stage("Vendor", [checked], " or ".join(who) or "Not approved" if checked["result"] != "Hold" else "Unclear")

    tell(inv.file, "Duplicate", "Running", "")
    checked = check_duplicate(inv, original)
    stage("Duplicate", [checked], {"Pass": "None found", "Reject": "Second copy"}.get(checked["result"], "No number"))

    tell(inv.file, "Order", "Running", "")
    order, suggested, checked = check_order(inv, who, book, confirmed)
    stage("Order", [checked], order["po"] + ("?" if suggested else "") if order else "None" if not suggested else "Several fit")

    tell(inv.file, "Checks", "Running", "")
    vendor_id = order["vendor_id"] if order else who[0] if len(who) == 1 else None
    name = book["vendors"].get(vendor_id) or inv.vendor or "This vendor"
    checked, billed = check_fields(inv) + check_arithmetic(inv), {}
    if order:
        against, billed = check_against_order(inv, order, book["left"][order["po"]], name)
        checked += against
    problems = sum(RANK[r["result"]] >= 2 for r in checked)
    ran = sum(r["result"] != "Not checked" for r in checked)
    stage("Checks", checked, f"{ran - problems} of {ran} passed")

    worst = max(rows, key=lambda r: RANK[r["result"]])  # max() keeps the first of equals, so the earliest check leads
    decision = worst["result"] if RANK[worst["result"]] >= 2 else "Approve"
    if decision == "Approve":
        reason, next_step = approval_reason(order, rows, billed, book), "Ready to pay."
    else:
        reason, next_step = worst["reason"], worst["next_step"]
    amount = inv.total if inv.total is not None else inv.calculated_total
    tell(inv.file, "Decision", decision, "")
    return {"file": inv.file, "decision": decision, "final": decision, "reason": reason, "next_step": next_step,
            "noted": decision == "Approve" and any(r["result"] == "Note" for r in rows),
            "vendor_id": vendor_id, "vendor": name, "invoice_number": inv.number_text, "date": inv.date and inv.date.isoformat(),
            "order": order["po"] if order and not suggested else None, "suggested": suggested,
            "total": None if inv.total is None else str(cents(inv.total)), "amount": None if amount is None else str(cents(amount)),
            "billed": {str(i): str(q) for i, q in billed.items()}, "lump_sum": inv.lump_sum, "checks": rows,
            "copy_of": original and original["file"]}


def unread(file, problem):
    """The result for a file nobody could read. It never stops the others."""
    return {"file": file, "decision": "Could not read", "final": "Could not read", "reason": problem,
            "next_step": "Open the file to check it, or ask the vendor to send it again.", "noted": False, "vendor_id": None, "vendor": "",
            "invoice_number": "", "date": None, "order": None, "suggested": [], "total": None, "amount": None, "billed": {},
            "lump_sum": False, "checks": [], "copy_of": None}


def decide_all(invoices, vendors, orders, earlier=(), tell=lambda *_: None):
    """Decide every invoice in invoice-date order, so the order the files arrive in never changes a result."""
    book, copies = open_book(vendors, orders, earlier), find_copies(invoices, vendors, earlier)
    results = []
    for inv in sorted(invoices, key=lambda i: (i.date or date.max, i.file in copies, plain(i.number_text), i.sha)):
        result = decide(inv, book, copies.get(inv.file), tell=tell)
        if result["decision"] == "Approve":
            take(book, result)
        results.append(result)
    return results
