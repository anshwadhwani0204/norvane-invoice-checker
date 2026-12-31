"""Writes 10_invoice_prompts.md from facts.py, so every number in a prompt is the number in the answer key.

python testing/make_prompts.py
"""
from pathlib import Path

from facts import BUYER, FACTS, FOOTER, amounts

CLEAN = "A clean page straight from a computer: pure white background, crisp text, perfectly straight, no paper texture and no shadow."
LOOKS = {  # n: (what the design looks like, what condition the page is in)
    1: ("Modern. A full-width teal band across the top holds the company name in white with a simple outlined box icon, and TAX INVOICE at the right. Below it, 'Billed to' on the left and the invoice details on the right. The table has a pale teal heading row. The total sits in a solid teal box.", CLEAN),
    2: ("The same design as a modern invoice with a dark band across the top holding the company name in white and TAX INVOICE at the right, but in black and white. 'Billed to' on the left, invoice details on the right, one table, and the total in a dark box.",
        "A worn photocopy of a photocopy: grey paper, faded toner in uneven patches, fine black specks, two round punch holes near the left edge, and the whole page tilted 3 degrees. IMPORTANT: in the invoice number, the character between the 4 and the 8 has worn away. Leave an empty gap exactly one digit wide there, with two or three tiny specks. Do not print any digit in the gap. Everything else stays readable."),
    3: ("Dense black-and-white accounting-software style, all in small plain type. Everything sits inside one ruled box divided by thin black lines: vendor and buyer at the left, a grid of small labelled cells at the right, then a tall ruled table and a tax summary. No colour at all.", CLEAN),
    4: ("Minimal. Lots of white space, no boxes, one light grey hairline above and below the items, a very large word 'Invoice' in thin type, small grey labels.", CLEAN),
    5: ("A burnt-orange stripe down the left edge, company name in bold dark type, 'Tax invoice' in orange at the right, and three outlined boxes in a row for the invoice number, date and PO number. The two tax lines are listed separately above the total.", CLEAN),
    6: ("A traditional letterhead: company name centred in brown serif type over a double brown rule. Everything below it is typed on a typewriter in black.",
        "An office scan of the paper letter: slightly off-white paper, a soft grey shadow down the left side, tilted by less than one degree. All text is sharp and readable."),
    7: ("A letter, not a form. No table, no boxes. Company name at the top right in dark blue serif type, then the date, the addressee and short paragraphs in serif type.", CLEAN),
    8: ("A colourful print-shop letterhead: a strip of cyan, magenta, yellow and black across the top and the single word BRIGHTLOOM in very large bold magenta letters. The words 'Printers LLP' must NOT appear near the heading; they appear only in the tiny footer line. There is no invoice number anywhere, and no label or empty space for one.",
        "A scan of colour-printed paper: faint paper grain, tilted by less than one degree, colours slightly muted."),
    9: ("A page from a printed bill book. The company name, border, column rules, horizontal ruled lines and labels are printed in dark red. Every value (bill number, date, customer, order number, item, quantity, rate, amounts, total) is handwritten.",
        "Written by hand in blue ballpoint on cream ruled paper, in neat but natural handwriting that sits slightly unevenly on the lines. Photographed flat, tilted about 1 degree."),
    10: ("A clean business invoice: company name in navy at the top left, INVOICE at the top right, a navy heading row on the table, thin grey lines between the two items, and the total in a navy outlined box.",
         "A phone photo of the printed page lying on a dark wooden desk. The page is tilted 8 degrees and fills almost the whole frame, with a little desk showing at the corners. One horizontal crease runs across the middle, and the soft shadow of the person taking the photo falls over the lower right corner. All text stays readable."),
    11: ("A page from a printed bill book. The company name, border, column rules, ruled lines and labels are printed in green, and the bill number is stamped in red. Every other value is handwritten.",
         "A faint carbon copy on thin pale-yellow paper: the handwriting is a weak, slightly blurred blue-violet, lighter in some places than others, but still possible to read. Tilted about 1 degree."),
    12: ("A bordered form with a dark green double-weight frame, company name in green serif type, a ruled table, and the subtotal, GST and total listed at the lower right.",
         "An old paper invoice that was folded in three and opened again: clear fold lines, yellowed and slightly crumpled. A large brown tea stain sits over the total. IMPORTANT: print the word TOTAL, but no amount after it; the stain there is dark, with smeared ink, so nobody could read a number. The subtotal and GST above it stay readable at the edge of the stain."),
    13: ("Exactly the same design as invoice 3: dense black-and-white accounting-software style inside one ruled box, with a grid of small labelled cells, a tall ruled table and a tax summary. No colour at all.", CLEAN),
    14: ("Two columns. A pale grey column on the left holds the vendor name and all the invoice details, one under another. The wide white column on the right holds the title, one item and the totals.",
         "A plain office scan, straight, with very light grain. There is no purchase order number anywhere on the page, and no label for one."),
    15: ("A basic free spreadsheet template: the word INVOICE in large bold type, a small table with grey heading cells and visible cell borders, and two empty rows under the item.", CLEAN),
}
EXTRA = {1: ["Corrugated boxes and transit packaging"], 3: ["Industrial fasteners", "Terms of Payment: 30 days"], 7: ["Warehousing and road freight"],
         9: ["Instrument testing and calibration"], 11: ["Housekeeping and site services"], 12: ["Industrial cleaning and process chemicals"]}


def text_to_print(f):
    """Every line of text on the page, in reading order, each with a [place] that Gemini is told not to print."""
    rows, subtotal, taxes, total = amounts(f)
    title = {4: "Invoice", 7: "", 15: "INVOICE"}.get(f["n"], "TAX INVOICE")
    lines = [("heading", "BRIGHTLOOM" if f["n"] == 8 else f["vendor"])] + [("heading, smaller", s) for s in EXTRA.get(1 if f["n"] == 2 else f["n"], [])]
    lines += [("title", title)] if title else []
    details = [("Invoice number", (f["number"] or "").replace("?", " ")), ("Date", f["date"]), ("Vendor ID", f.get("id")), ("Purchase order", f["po"]), ("Bill to", BUYER)]
    lines += [("details", f"{label}: {value}") for label, value in details if value]
    if "lump" in f:
        lines += [("letter", s) for s in ("Dear Accounts team,", "Thank you for storing your goods with us last month. Our charge, as one lump sum, is:", f"{f['lump'][0]}: ₹{total}",
                                          f"The total payable is ₹{total}. This includes GST at 18%.", "Please pay within 30 days and quote the invoice number above.", "Yours faithfully, Accounts Department")]
    else:
        lines += [("table headings", "Description | Quantity | Unit price | Amount")] + [(f"table row {i}", " | ".join(row)) for i, row in enumerate(rows, 1)]
        lines += [("totals", f"Subtotal: {subtotal}")] + [("totals", f"{label}: {amount}") for label, amount in taxes]
        lines.append(("totals", "TOTAL" if f.get("hidden") else f"Total: ₹{total}"))
    lines.append(("tiny footer", (f"{f['vendor']}. " if f["n"] == 8 else "") + f"GSTIN: SAMPLE. {FOOTER}"))
    return [f"[{place}] {words}" for place, words in lines]


def prompt(f):
    look, condition = LOOKS[f["n"]]
    return "\n".join([
        "Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.", "",
        "Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. "
        "The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.", "", *text_to_print(f), "",
        f"Design: {look}", "", f"Condition: {condition}", "",
        "Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given."])


TEN = {  # the ten to generate: (invoice in facts.py, the format in a few words, what the app should decide)
    1: (1, "Modern colour layout", "Approve"), 2: (2, "Worn black-and-white photocopy, one digit faded", "Reject, copy of image 1"),
    3: (3, "Dense accounting-software table", "Hold, bolt price too high"), 4: (7, "Typed letter, no table", "Approve, with a note"),
    5: (8, "Colourful print-shop letterhead", "Hold, no invoice number"), 6: (9, "Handwritten in blue pen", "Approve"),
    7: (10, "Phone photo, tilted, with a shadow", "Approve"), 8: (11, "Faint handwritten carbon copy", "Hold, 96 billed but 90 ordered"),
    9: (12, "Folded, with a tea stain on the total", "Hold, total can't be read"), 10: (14, "Two-column office scan", "Hold, no PO number")}


if __name__ == "__main__":
    by_number = {f["n"]: f for f in FACTS}
    parts = ["# 10 invoice image prompts", "", "Paste one prompt at a time into Gemini (or any image generator) and save the pictures as `01.png` to `10.png`. Every order in them is already in the app.", "",
             "Check the numbers on each picture against its prompt. Image generators sometimes change a digit; if one does, generate it again.", "",
             "| Image | Format | What the app should decide |", "|---|---|---|", *[f"| {k} | {name} | {result} |" for k, (_, name, result) in TEN.items()], ""]
    for k, (n, name, _) in TEN.items():
        parts += [f"## Prompt {k}: {name}", "", "```text", prompt(by_number[n]), "```", ""]
    Path(__file__).parent.parent.joinpath("10_invoice_prompts.md").write_text("\n".join(parts))
    print("Wrote 10_invoice_prompts.md")
