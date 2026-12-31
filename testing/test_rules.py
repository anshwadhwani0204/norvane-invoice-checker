"""Checks the decision rules with perfect readings, so any failure here is a rule problem and not a reading problem.

python testing/test_rules.py
"""
import copy
import random
import sys
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import orders as orders_file
import rules
from facts import FACTS, expected_reading

VENDORS = orders_file.VENDORS
ORDERS = orders_file.starting_orders()  # whatever has been added to the real file since
READ = {f["n"]: expected_reading(f) for f in FACTS}


def invoice(n, file=None, **changes):
    """Test invoice n, with some fields replaced: text for a normal field, None for 'not on page', '?' for unreadable."""
    reading = copy.deepcopy(READ[n])
    for key, text in changes.items():
        target, key = (reading["line_items"][int(key[4])], key[6:]) if key.startswith("line") else \
            (reading["tax"][0], "amount") if key == "tax" else (reading, key)
        target[key] = {"text": text or "", "status": "not on page" if text is None else "unreadable" if "?" in text else "read"}
    return rules.Invoice(file or f"{n:02d}.pdf", reading, sha=f"{n:02d}{file}", digital=FACTS[n - 1]["kind"] == "digital")


def run(*invoices, **options):
    return {r["file"]: r for r in rules.decide_all(list(invoices), VENDORS, ORDERS, **options)}


def one(n, **changes):
    return run(invoice(n, **changes))[f"{n:02d}.pdf"]


def expect(result, decision, words=""):
    assert result["decision"] == decision and words.lower() in result["reason"].lower(), (result["decision"], result["reason"])


# the 15 test invoices, in many file orders
first = run(*[invoice(f["n"]) for f in FACTS])
for f in FACTS:
    got = first[f"{f['n']:02d}.pdf"]
    assert (got["decision"], got["order"], got["noted"]) == (f["decision"], f["order"], f.get("note", False)), (f["n"], got["decision"], got["reason"])
    assert got["suggested"] == ([f["suggest"]] if f.get("suggest") else []) and bool(got["copy_of"]) == ("duplicate_of" in f)
assert sum(D(r["total"]) for r in first.values() if r["decision"] == "Approve") == D("328653.60")
for _ in range(150):
    shuffled = [invoice(f["n"]) for f in FACTS]
    random.shuffle(shuffled)
    assert run(*shuffled) == first

# vendor
expect(one(1, vendor_name="Brightloom Printers LLP"), "Hold", "V-101 belongs to Brightloom Packaging")
expect(one(1, vendor_name="Brightloom", vendor_id=None), "Hold", "fits more than one")
expect(one(3, vendor_name="Kavrlx Fasteners LLP"), "Hold", "close to Kavrix")
expect(one(3, vendor_name="Kavrix Fasteners"), "Hold", "₹4.60")
expect(one(9, vendor_name="?"), "Hold", "name can't be read")
# duplicates
expect(run(invoice(1), invoice(1, "again.pdf"))["again.pdf"], "Reject", "second copy")
expect(run(invoice(1), invoice(2, invoice_date="02 Dec 2026"))["02.pdf"], "Hold")  # a different date is not a proven copy
expect(run(invoice(1), invoice(1, "b.pdf", invoice_number="BLP 2627-418"))["b.pdf"], "Reject")  # punctuation is ignored
approved = [{**r, "run": 1} for r in first.values() if r["decision"] == "Approve"]
again = run(*[invoice(f["n"]) for f in FACTS], earlier=approved)
assert [sum(r["decision"] == d for r in again.values()) for d in ("Approve", "Hold", "Reject")] == [0, 6, 9]
gap = {"invoice_number": "BLP/2627/4 8"}  # a reader that copies the gap but doesn't flag it
for first_one in (invoice(1), invoice(2, "a.pdf", invoice_number="BLP/2627/418")):  # the original is kept even when it is a picture too
    both = run(first_one, invoice(2, **gap))
    expect(both["02.pdf"], "Reject", "second copy")
    expect(both[first_one.file], "Approve")
expect(run(invoice(1), invoice(2, invoice_date="02 Dec 2026", **gap))["02.pdf"], "Hold")
expect(one(1, invoice_number="INV 2026 118"), "Approve")  # an ordinary number with spaces is fine
# order
expect(one(1, po_number="PO-2606"), "Hold", "belongs to Brightloom Printers")
expect(one(1, po_number="PO-9999"), "Hold", "not in the orders file")
assert one(1, po_number=None)["suggested"] == ["PO-2601"]
expect(one(1, po_number="P.O. 2601"), "Approve")
expect(one(1, po_number="2601"), "Approve")
expect(one(9, line0_description="Torque wrench calibration set"), "Hold", "not on PO-2607")
expect(one(9, line0_description="Pressure gange calibratian"), "Approve")  # misread letters
expect(one(5, line0_description="LED panel light"), "Approve")  # size left out
expect(one(5, line0_description="LED panel light, 18 W"), "Hold", "not on PO-2604")  # different size
# required fields and arithmetic
expect(one(1, invoice_date=None), "Hold", "date is missing")
expect(one(1, line0_amount="37,0?0.00"), "Hold", "can't be read")
expect(one(1, line0_amount="37,002.00"), "Hold", "quantity × price")
expect(one(1, line0_amount="37,000.50"), "Approve")
# comparison with the order
expect(one(6), "Approve", "50 of LED")
expect(run(invoice(5), invoice(6), invoice(6, "x.pdf", invoice_number="OE-2399", invoice_date="09 Dec 2026"))["x.pdf"], "Hold", "already fully invoiced")
expect(one(3, line1_unit_price="1.20", line0_amount="23,000.00", line1_amount="6,000.00", subtotal="29,000.00", tax="5,220.00", total="34,220.00"), "Hold", "₹4.60")  # two wrong prices that cancel out
invoice_7 = {"invoice_number": "ZFS/DEC/10", "invoice_date": "20 Dec 2026"}
expect(run(invoice(7), invoice(7, "x.pdf", **invoice_7))["x.pdf"], "Hold", "already fully invoiced")
expect(one(7, total="64,219.00", line0_amount="64,219.00"), "Approve", "within tolerance")
expect(one(7, total="64,221.00", line0_amount="64,221.00"), "Hold", "more than the order price")  # 501 is over the limit
expect(one(7, total="63,000.00", line0_amount="63,000.00"), "Hold", "less than the order price")
expect(one(4, line0_unit_price="270.00", line0_amount="32,400.00", subtotal="32,400.00", tax="5,832.00", total="38,232.00"), "Hold", "₹270.00")  # 1.9% over
no_label = {"line0_quantity": "120", "tax": "3,816.00", "subtotal": "31,800.00", "line0_unit_price": "265.00", "line0_amount": "31,800.00", "total": "35,616.00"}
low_tax = invoice(4, **no_label)
low_tax.tax_rate = None  # the page gives an amount but no rate, so the rate is worked out: 12%
expect(run(low_tax)["04.pdf"], "Hold", "GST is charged at 12%")
# a person confirms the suggested order
book = rules.open_book(VENDORS, ORDERS)
expect(rules.decide(invoice(14), book, confirmed="PO-2612"), "Approve", "PO-2612")
# reading values
assert [str(rules.to_date(s)) for s in ("02/12/2026", "4th December 2026", "25-Nov-2026", "7.12.26", "2026-12-01", "Dec 14, 2026", "soon")] == \
    ["2026-12-02", "2026-12-04", "2026-11-25", "2026-12-07", "2026-12-01", "2026-12-14", "None"]
assert [rules.to_number(s) for s in ("Rs. 24,072.00", "₹3,28,653.60", "5,000 nos", "24,072/-", "nil")] == [D("24072.00"), D("328653.60"), 5000, 24072, None]
assert [rules.rupees(x) for x in (0, 141.6, 2360, 328653.6, -990, 12345678)] == ["₹0.00", "₹141.60", "₹2,360.00", "₹3,28,653.60", "-₹990.00", "₹1,23,45,678.00"]
assert [rules.count(x) for x in (D("2000"), D("2.50"), D("-30"), D("100000"))] == ["2,000", "2.5", "-30", "1,00,000"]

if __name__ == "__main__":
    for f in FACTS:
        r = first[f"{f['n']:02d}.pdf"]
        print(f"#{f['n']:<3}{r['decision']:8}{r['reason']} {r['next_step']}")
    print("\nAll rule checks passed: 15 of 15 decisions right, in 150 random file orders, plus the extra cases.")
