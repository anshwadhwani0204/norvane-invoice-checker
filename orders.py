"""Orders. They are saved in a database (data/orders.db), and the Excel file is made from it after every change."""
import os
import re
import sqlite3
import threading
import tomllib
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

FILE = Path(__file__).with_name("purchase_orders.xlsx")
DB = Path(__file__).with_name("data") / "orders.db"
TABLES = """
CREATE TABLE IF NOT EXISTS vendors (vendor_id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE IF NOT EXISTS orders (po TEXT PRIMARY KEY, order_date TEXT, vendor_id TEXT);
CREATE TABLE IF NOT EXISTS order_lines (po TEXT, item TEXT, quantity TEXT, unit_price TEXT);
"""
GST = Decimal(str(tomllib.loads(Path(__file__).with_name("settings.toml").read_text())["rules"]["gst_percent"]))
COLUMNS = {"PO number": 12, "Order date": 13, "Vendor ID": 11, "Vendor": 31, "Item": 38, "Quantity": 11,
           "Unit price (₹)": 15, "Subtotal (₹)": 15, "GST (₹)": 14, "Total (₹)": 15}
LOCK = threading.Lock()  # one change at a time

VENDORS = {
    "V-101": "Brightloom Packaging Pvt. Ltd.", "V-102": "Kavrix Fasteners LLP", "V-103": "Nimbrook Office Supplies",
    "V-104": "Zentrova Freight Services", "V-105": "Ostrel Electricals Pvt. Ltd.", "V-106": "Brightloom Printers LLP",
    "V-107": "Haldrix Calibration Labs", "V-108": "Sarvotek IT Services", "V-109": "Greenmoor Facility Care",
    "V-110": "Tulsera Chemicals"}
ORDERS = [  # PO, day in November 2026, vendor, [(item, quantity, unit price)]
    ("PO-2601", 2, "V-101", [("Corrugated box, 12x10x8 in", 2000, "18.50")]),
    ("PO-2602", 3, "V-102", [("M8 hex bolt, 50 mm", 5000, "4.20"), ("M8 nyloc nut", 5000, "1.60")]),
    ("PO-2603", 5, "V-103", [("A4 paper, 75 gsm, ream", 120, "265.00")]),
    ("PO-2604", 6, "V-105", [("LED panel light, 36 W", 80, "1150.00")]),
    ("PO-2605", 9, "V-104", [("Pallet storage, one month, per pallet", 60, "900.00")]),
    ("PO-2606", 10, "V-106", [("Product label roll", 150, "340.00")]),
    ("PO-2607", 12, "V-107", [("Pressure gauge calibration", 24, "850.00")]),
    ("PO-2608", 16, "V-108", [("Laptop maintenance visit", 10, "2400.00"), ("Toner cartridge", 6, "3200.00")]),
    ("PO-2609", 18, "V-109", [("Housekeeping staff, per day", 90, "780.00")]),
    ("PO-2610", 20, "V-110", [("Degreaser, 20 L can", 40, "1860.00")]),
    ("PO-2611", 23, "V-102", [("M6 allen screw", 8000, "2.75")]),
    ("PO-2612", 25, "V-103", [("Mesh office chair", 15, "4600.00")]),
    ("PO-2613", 26, "V-105", [("Copper wire, 2.5 sq mm, 90 m coil", 25, "2180.00")])]


def value(lines):
    """Order value including GST, for lines of {"item", "qty", "price"}."""
    return sum((line["qty"] * line["price"] for line in lines), Decimal(0)) * (1 + GST / 100)


def _rows(book, sheet, columns):
    """Yield (row number, values) for the named columns, wherever they sit in the sheet."""
    if sheet not in book.sheetnames:
        raise ValueError(f'The orders file has no "{sheet}" sheet.')
    header = [str(c.value or "").strip() for c in book[sheet][1]]
    missing = [c for c in columns if c not in header]
    if missing:
        raise ValueError(f'The "{sheet}" sheet is missing the column "{missing[0]}".')
    places = [header.index(c) for c in columns]
    for number, row in enumerate(book[sheet].iter_rows(min_row=2, values_only=True), start=2):
        if any(row[p] not in (None, "") for p in places):
            yield number, [row[p] for p in places]


def load(file=FILE):
    """Return vendors {id: name} and orders {po: {"po", "date", "vendor_id", "lines"}}, in order-date sequence."""
    try:
        book = load_workbook(file, data_only=True)
    except Exception as error:
        raise ValueError("The orders file could not be opened. It must be an Excel .xlsx file.") from error
    vendors = {str(code).strip(): str(name).strip() for _, (code, name) in _rows(book, "Vendors", ["Vendor ID", "Vendor name"])}
    orders = {}
    for number, (po, when, vendor, item, qty, price) in _rows(
            book, "Orders", ["PO number", "Order date", "Vendor ID", "Item", "Quantity", "Unit price (₹)"]):
        try:
            line = {"item": str(item).strip(), "qty": Decimal(str(qty)), "price": Decimal(str(price))}
        except InvalidOperation:
            raise ValueError(f"Row {number} of the Orders sheet has a quantity or price that is not a number.") from None
        if str(vendor).strip() not in vendors:
            raise ValueError(f'Row {number} of the Orders sheet uses vendor "{vendor}", which is not on the Vendors sheet.')
        if not isinstance(when, (date, datetime)):
            raise ValueError(f"Row {number} of the Orders sheet has no valid order date.")
        order = orders.setdefault(str(po).strip(), {"po": str(po).strip(), "vendor_id": str(vendor).strip(), "lines": [],
                                                    "date": when.date() if isinstance(when, datetime) else when})
        order["lines"].append(line)
    if not orders:
        raise ValueError("The orders file has no orders in it.")
    return vendors, dict(sorted(orders.items(), key=lambda o: (o[1]["date"], o[0])))


def write(vendors, orders, file=None):
    """Write the whole file, with subtotal, GST and total as Excel formulas."""
    file = file or FILE
    book = Workbook()
    sheets = {"Vendors": {"Vendor ID": 11, "Vendor name": 34}, "Orders": COLUMNS}
    book.active.title = "Vendors"
    book.create_sheet("Orders")
    for name, columns in sheets.items():
        book[name].append(list(columns))
    for code, name in vendors.items():
        book["Vendors"].append([code, name])
    sheet, n = book["Orders"], 1
    for order in sorted(orders.values(), key=lambda o: (o["date"], o["po"])):
        for line in order["lines"]:
            n += 1
            sheet.append([order["po"], order["date"], order["vendor_id"], vendors[order["vendor_id"]], line["item"],
                          float(line["qty"]), float(line["price"]),
                          f"=F{n}*G{n}", f"=H{n}*{GST}/100", f"=H{n}+I{n}"])
    for name, columns in sheets.items():
        sheet = book[name]
        for cell, (place, width) in zip(sheet[1], enumerate(columns.values(), start=1)):
            cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="E9ECEB")
            cell.alignment = Alignment(horizontal="right" if place > 5 else "left")
            sheet.column_dimensions[cell.column_letter].width = width
        sheet.freeze_panes = "A2"
    for row in book["Orders"].iter_rows(min_row=2):
        row[1].number_format, row[5].number_format = "dd mmm yyyy", "#,##0.##"
        for cell in row[6:]:
            cell.number_format = "[>=100000]##\\,##\\,##0.00;#,##0.00"
    spare = Path(f"{file}.tmp")  # write beside it, then swap, so a crash can't leave half a file
    book.save(spare)
    os.replace(spare, file)


def starting_orders():
    return {po: {"po": po, "date": date(2026, 11, day), "vendor_id": vendor,
                 "lines": [{"item": i, "qty": Decimal(q), "price": Decimal(p)} for i, q, p in lines]} for po, day, vendor, lines in ORDERS}


def _database():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=30)
    db.executescript(TABLES)
    return closing(db)


def _read(db):
    vendors = dict(db.execute("SELECT vendor_id, name FROM vendors ORDER BY vendor_id"))
    orders = {po: {"po": po, "date": date.fromisoformat(day), "vendor_id": vendor, "lines": []}
              for po, day, vendor in db.execute("SELECT po, order_date, vendor_id FROM orders ORDER BY order_date, po")}
    for po, item, quantity, price in db.execute("SELECT po, item, quantity, unit_price FROM order_lines ORDER BY rowid"):
        orders[po]["lines"].append({"item": item, "qty": Decimal(quantity), "price": Decimal(price)})
    return vendors, orders


def _insert(db, order):
    db.execute("INSERT INTO orders VALUES (?,?,?)", (order["po"], order["date"].isoformat(), order["vendor_id"]))
    db.executemany("INSERT INTO order_lines VALUES (?,?,?,?)", [(order["po"], n["item"], str(n["qty"]), str(n["price"])) for n in order["lines"]])


def reset():
    """Put back the 10 vendors and 13 orders the app starts with, in the database and in the Excel file."""
    with LOCK, _database() as db, db:
        for name in ("vendors", "orders", "order_lines"):
            db.execute(f"DELETE FROM {name}")
        db.executemany("INSERT INTO vendors VALUES (?,?)", VENDORS.items())
        for order in starting_orders().values():
            _insert(db, order)
        write(*_read(db))


def saved():
    """All vendors and orders in the database. The first time, it is filled with the starting orders."""
    with _database() as db:
        empty = not db.execute("SELECT 1 FROM vendors").fetchone()
    if empty:
        reset()
    with _database() as db:
        vendors, orders = _read(db)
    if not FILE.exists():
        write(vendors, orders)
    return vendors, orders


def add(vendor_id, lines, when=None):
    """Save a new order in the database, remake the Excel file from it, and return the PO number."""
    if not lines:
        raise ValueError("Add at least one item.")
    if any(not line["item"] or line["qty"] <= 0 or line["price"] <= 0 for line in lines):
        raise ValueError("Every item needs a name, a quantity above zero and a price above zero.")
    vendors, orders = saved()
    if vendor_id not in vendors:
        raise ValueError("Pick a vendor from the approved list.")
    with LOCK, _database() as db, db:
        _, orders = _read(db)
        po = f"PO-{max(int(re.sub(r'[^0-9]', '', p) or 0) for p in orders) + 1}"
        _insert(db, {"po": po, "date": when or date.today(), "vendor_id": vendor_id, "lines": lines})
        write(*_read(db))
    return po


if __name__ == "__main__":  # python orders.py  -> back to the starting orders, then checks the Excel file
    reset()
    vendors, orders = load()
    assert (vendors, orders) == saved(), "the database and the Excel file must agree"
    assert (len(vendors), len(orders), sum(len(o["lines"]) for o in orders.values())) == (10, 13, 15)
    assert sum(value(o["lines"]) for o in orders.values()) == Decimal("765230")
    for row in list(load_workbook(FILE)["Orders"].iter_rows())[1:]:  # each formula must use its own row
        r = row[0].row
        assert [c.value for c in row[7:]] == [f"=F{r}*G{r}", f"=H{r}*{GST}/100", f"=H{r}+I{r}"], r
    print(f"{FILE.name}: 10 vendors, 13 orders, 15 rows, total 7,65,230.00")
