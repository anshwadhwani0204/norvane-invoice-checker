"""What is printed on each of the 15 test invoices, and the decision each one should get.

The drawn PDFs, the Gemini prompts and the answer key all come from this one list, so they cannot disagree.
Nothing in the app imports this file.
"""
from decimal import Decimal

GST = Decimal("0.18")
BUYER = "Norvane Appliances Pvt. Ltd., Pune"
FOOTER = "Sample document for software testing"

# "?" in a number is a character nobody can read. total: printed total when it differs from the sums. hidden: total is covered.
FACTS = [
    dict(n=1, look="modern", kind="digital", vendor="Brightloom Packaging Pvt. Ltd.", id="V-101", number="BLP/2627/418",
         date="01 Dec 2026", po="PO-2601", lines=[("Corrugated box, 12x10x8 in", 2000, "18.50")],
         order="PO-2601", decision="Approve", why="Everything matches"),
    dict(n=2, look="modern", kind="worn", vendor="Brightloom Packaging Pvt. Ltd.", id="V-101", number="BLP/2627/4?8",
         date="01 Dec 2026", po="PO-2601", lines=[("Corrugated box, 12x10x8 in", 2000, "18.50")],
         order="PO-2601", decision="Reject", duplicate_of=1, why="Duplicate of #1"),
    dict(n=3, look="dense", kind="digital", vendor="Kavrix Fasteners LLP", number="KF-1187", date="02/12/2026", po="PO-2602",
         lines=[("Hex bolt M8, 50 mm", 5000, "4.60"), ("Nyloc nut M8", 5000, "1.60")],
         order="PO-2602", decision="Hold", why="Bolt price is 4.60, the order says 4.20; 2,360 over"),
    dict(n=4, look="minimal", kind="digital", vendor="Nimbrook Office Supplies", number="NOS/1226/052", date="3 December 2026",
         po="PO-2603", lines=[("A4 paper, 75 gsm, ream", 120, "266.00")],
         order="PO-2603", decision="Approve", note=True, why="141.60 (0.38%) over, within tolerance"),
    dict(n=5, look="stripe", kind="digital", vendor="Ostrel Electricals Pvt. Ltd.", number="OE-2291", date="25-Nov-2026",
         po="PO-2604", lines=[("LED panel light, 36 W", 50, "1150.00")], split=True,
         order="PO-2604", decision="Approve", why="Part 1, 30 left on the order"),
    dict(n=6, look="letterhead", kind="scanned", vendor="Ostrel Electricals Pvt. Ltd.", number="OE-2340", date="08-Dec-2026",
         po="PO-2604", lines=[("LED panel light, 36 W", 30, "1150.00")], split=True,
         order="PO-2604", decision="Approve", why="Order now fully invoiced"),
    dict(n=7, look="letter", kind="digital", vendor="Zentrova Freight Services", number="ZFS/DEC/09", date="4th December 2026",
         po="PO-2605", lump=("Pallet storage, November 2026", "63720.00"),
         order="PO-2605", decision="Approve", note=True, why="Total matches, not itemised"),
    dict(n=8, look="press", kind="scanned", vendor="Brightloom Printers LLP", number=None, date="05 Dec 2026", po="PO-2606",
         lines=[("Product label roll", 150, "340.00")],
         order="PO-2606", decision="Hold", why="Invoice number missing"),
    dict(n=9, look="billbook", kind="handwritten", vendor="Haldrix Calibration Labs", number="HCL-76", date="07/12/2026",
         po="PO-2607", lines=[("Pressure gauge calibration", 24, "850.00")],
         order="PO-2607", decision="Approve", why="Everything matches"),
    dict(n=10, look="service", kind="scanned", vendor="Sarvotek IT Services", number="SIT/26/311", date="09 Dec 2026",
         po="PO-2608", lines=[("Laptop maintenance visit", 10, "2400.00"), ("Toner cartridge", 6, "3200.00")],
         order="PO-2608", decision="Approve", why="Everything matches"),
    dict(n=11, look="carbon", kind="handwritten", vendor="Greenmoor Facility Care", number="0457", date="01/12/2026",
         po="PO-2609", lines=[("Housekeeping staff, per day", 96, "780.00")],
         order="PO-2609", decision="Hold", why="96 days billed, 90 ordered"),
    dict(n=12, look="chemical", kind="worn", vendor="Tulsera Chemicals", number="TC-5820", date="10 Dec 2026", po="PO-2610",
         lines=[("Degreaser, 20 L can", 40, "1860.00")], hidden=True,
         order="PO-2610", decision="Hold", why="Total can't be read; lines plus tax come to 87,792.00"),
    dict(n=13, look="dense", kind="digital", vendor="Kavrix Fasteners LLP", number="KF-1214", date="11/12/2026", po="PO-2611",
         lines=[("Allen screw M6", 8000, "2.75")], total="26950.00",
         order="PO-2611", decision="Hold", why="Printed total does not equal lines plus tax"),
    dict(n=14, look="columns", kind="scanned", vendor="Nimbrook Office Supplies", number="NOS/1226/071", date="14 December 2026",
         po=None, lines=[("Office chair, mesh", 15, "4600.00")],
         order=None, suggest="PO-2612", decision="Hold", why="No PO number; suggest PO-2612"),
    dict(n=15, look="basic", kind="digital", vendor="Qwikora Traders", number="QT/889", date="12 Dec 2026", po=None,
         lines=[("Safety gloves, pair", 200, "95.00")],
         order=None, decision="Reject", why="Vendor not approved, no order"),
]


def money(x):
    return f"{Decimal(x):,.2f}"  # every invoice here is under 1,00,000, so Indian and Western commas are the same


def amounts(f):
    """Return (rows of printed text, subtotal, [(tax label, amount)], total), all as printed."""
    if "lump" in f:
        return [], None, [], money(f["lump"][1])
    subtotal = sum(q * Decimal(p) for _, q, p in f["lines"])
    tax = subtotal * GST
    taxes = [("CGST 9%", money(tax / 2)), ("SGST 9%", money(tax / 2))] if f.get("split") else [("GST 18%", money(tax))]
    rows = [(item, f"{q:,}", money(p), money(q * Decimal(p))) for item, q, p in f["lines"]]
    return rows, money(subtotal), taxes, money(f.get("total") or subtotal + tax)


def expected_reading(f):
    """What a perfect reader would return, in the same shape the app's reader uses."""
    def field(text):
        return {"text": text or "", "status": "not on page" if not text else "unreadable" if "?" in text else "read"}
    rows, subtotal, taxes, total = amounts(f)
    lines = [dict(zip(("description", "quantity", "unit_price", "amount"), map(field, row))) for row in rows]
    if "lump" in f:
        lines = [{"description": field(f["lump"][0]), "quantity": field(""), "unit_price": field(""), "amount": field(total)}]
    return {"vendor_name": field(f["vendor"]), "vendor_id": field(f.get("id")), "invoice_number": field(f["number"]),
            "invoice_date": field(f["date"]), "po_number": field(f["po"]), "line_items": lines, "subtotal": field(subtotal),
            "tax": [{"label": label, "amount": field(amount)} for label, amount in taxes],
            "total": {"text": "", "status": "unreadable"} if f.get("hidden") else field(total)}
