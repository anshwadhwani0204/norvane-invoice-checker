# 10 invoice image prompts

Paste one prompt at a time into Gemini (or any image generator) and save the pictures as `01.png` to `10.png`. Every order in them is already in the app.

Check the numbers on each picture against its prompt. Image generators sometimes change a digit; if one does, generate it again.

| Image | Format | What the app should decide |
|---|---|---|
| 1 | Modern colour layout | Approve |
| 2 | Worn black-and-white photocopy, one digit faded | Reject, copy of image 1 |
| 3 | Dense accounting-software table | Hold, bolt price too high |
| 4 | Typed letter, no table | Approve, with a note |
| 5 | Colourful print-shop letterhead | Hold, no invoice number |
| 6 | Handwritten in blue pen | Approve |
| 7 | Phone photo, tilted, with a shadow | Approve |
| 8 | Faint handwritten carbon copy | Hold, 96 billed but 90 ordered |
| 9 | Folded, with a tea stain on the total | Hold, total can't be read |
| 10 | Two-column office scan | Hold, no PO number |

## Prompt 1: Modern colour layout

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Brightloom Packaging Pvt. Ltd.
[heading, smaller] Corrugated boxes and transit packaging
[title] TAX INVOICE
[details] Invoice number: BLP/2627/418
[details] Date: 01 Dec 2026
[details] Vendor ID: V-101
[details] Purchase order: PO-2601
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Corrugated box, 12x10x8 in | 2,000 | 18.50 | 37,000.00
[totals] Subtotal: 37,000.00
[totals] GST 18%: 6,660.00
[totals] Total: ₹43,660.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: Modern. A full-width teal band across the top holds the company name in white with a simple outlined box icon, and TAX INVOICE at the right. Below it, 'Billed to' on the left and the invoice details on the right. The table has a pale teal heading row. The total sits in a solid teal box.

Condition: A clean page straight from a computer: pure white background, crisp text, perfectly straight, no paper texture and no shadow.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 2: Worn black-and-white photocopy, one digit faded

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Brightloom Packaging Pvt. Ltd.
[heading, smaller] Corrugated boxes and transit packaging
[title] TAX INVOICE
[details] Invoice number: BLP/2627/4 8
[details] Date: 01 Dec 2026
[details] Vendor ID: V-101
[details] Purchase order: PO-2601
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Corrugated box, 12x10x8 in | 2,000 | 18.50 | 37,000.00
[totals] Subtotal: 37,000.00
[totals] GST 18%: 6,660.00
[totals] Total: ₹43,660.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: The same design as a modern invoice with a dark band across the top holding the company name in white and TAX INVOICE at the right, but in black and white. 'Billed to' on the left, invoice details on the right, one table, and the total in a dark box.

Condition: A worn photocopy of a photocopy: grey paper, faded toner in uneven patches, fine black specks, two round punch holes near the left edge, and the whole page tilted 3 degrees. IMPORTANT: in the invoice number, the character between the 4 and the 8 has worn away. Leave an empty gap exactly one digit wide there, with two or three tiny specks. Do not print any digit in the gap. Everything else stays readable.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 3: Dense accounting-software table

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Kavrix Fasteners LLP
[heading, smaller] Industrial fasteners
[heading, smaller] Terms of Payment: 30 days
[title] TAX INVOICE
[details] Invoice number: KF-1187
[details] Date: 02/12/2026
[details] Purchase order: PO-2602
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Hex bolt M8, 50 mm | 5,000 | 4.60 | 23,000.00
[table row 2] Nyloc nut M8 | 5,000 | 1.60 | 8,000.00
[totals] Subtotal: 31,000.00
[totals] GST 18%: 5,580.00
[totals] Total: ₹36,580.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: Dense black-and-white accounting-software style, all in small plain type. Everything sits inside one ruled box divided by thin black lines: vendor and buyer at the left, a grid of small labelled cells at the right, then a tall ruled table and a tax summary. No colour at all.

Condition: A clean page straight from a computer: pure white background, crisp text, perfectly straight, no paper texture and no shadow.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 4: Typed letter, no table

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Zentrova Freight Services
[heading, smaller] Warehousing and road freight
[details] Invoice number: ZFS/DEC/09
[details] Date: 4th December 2026
[details] Purchase order: PO-2605
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[letter] Dear Accounts team,
[letter] Thank you for storing your goods with us last month. Our charge, as one lump sum, is:
[letter] Pallet storage, November 2026: ₹63,720.00
[letter] The total payable is ₹63,720.00. This includes GST at 18%.
[letter] Please pay within 30 days and quote the invoice number above.
[letter] Yours faithfully, Accounts Department
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: A letter, not a form. No table, no boxes. Company name at the top right in dark blue serif type, then the date, the addressee and short paragraphs in serif type.

Condition: A clean page straight from a computer: pure white background, crisp text, perfectly straight, no paper texture and no shadow.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 5: Colourful print-shop letterhead

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] BRIGHTLOOM
[title] TAX INVOICE
[details] Date: 05 Dec 2026
[details] Purchase order: PO-2606
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Product label roll | 150 | 340.00 | 51,000.00
[totals] Subtotal: 51,000.00
[totals] GST 18%: 9,180.00
[totals] Total: ₹60,180.00
[tiny footer] Brightloom Printers LLP. GSTIN: SAMPLE. Sample document for software testing

Design: A colourful print-shop letterhead: a strip of cyan, magenta, yellow and black across the top and the single word BRIGHTLOOM in very large bold magenta letters. The words 'Printers LLP' must NOT appear near the heading; they appear only in the tiny footer line. There is no invoice number anywhere, and no label or empty space for one.

Condition: A scan of colour-printed paper: faint paper grain, tilted by less than one degree, colours slightly muted.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 6: Handwritten in blue pen

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Haldrix Calibration Labs
[heading, smaller] Instrument testing and calibration
[title] TAX INVOICE
[details] Invoice number: HCL-76
[details] Date: 07/12/2026
[details] Purchase order: PO-2607
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Pressure gauge calibration | 24 | 850.00 | 20,400.00
[totals] Subtotal: 20,400.00
[totals] GST 18%: 3,672.00
[totals] Total: ₹24,072.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: A page from a printed bill book. The company name, border, column rules, horizontal ruled lines and labels are printed in dark red. Every value (bill number, date, customer, order number, item, quantity, rate, amounts, total) is handwritten.

Condition: Written by hand in blue ballpoint on cream ruled paper, in neat but natural handwriting that sits slightly unevenly on the lines. Photographed flat, tilted about 1 degree.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 7: Phone photo, tilted, with a shadow

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Sarvotek IT Services
[title] TAX INVOICE
[details] Invoice number: SIT/26/311
[details] Date: 09 Dec 2026
[details] Purchase order: PO-2608
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Laptop maintenance visit | 10 | 2,400.00 | 24,000.00
[table row 2] Toner cartridge | 6 | 3,200.00 | 19,200.00
[totals] Subtotal: 43,200.00
[totals] GST 18%: 7,776.00
[totals] Total: ₹50,976.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: A clean business invoice: company name in navy at the top left, INVOICE at the top right, a navy heading row on the table, thin grey lines between the two items, and the total in a navy outlined box.

Condition: A phone photo of the printed page lying on a dark wooden desk. The page is tilted 8 degrees and fills almost the whole frame, with a little desk showing at the corners. One horizontal crease runs across the middle, and the soft shadow of the person taking the photo falls over the lower right corner. All text stays readable.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 8: Faint handwritten carbon copy

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Greenmoor Facility Care
[heading, smaller] Housekeeping and site services
[title] TAX INVOICE
[details] Invoice number: 0457
[details] Date: 01/12/2026
[details] Purchase order: PO-2609
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Housekeeping staff, per day | 96 | 780.00 | 74,880.00
[totals] Subtotal: 74,880.00
[totals] GST 18%: 13,478.40
[totals] Total: ₹88,358.40
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: A page from a printed bill book. The company name, border, column rules, ruled lines and labels are printed in green, and the bill number is stamped in red. Every other value is handwritten.

Condition: A faint carbon copy on thin pale-yellow paper: the handwriting is a weak, slightly blurred blue-violet, lighter in some places than others, but still possible to read. Tilted about 1 degree.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 9: Folded, with a tea stain on the total

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Tulsera Chemicals
[heading, smaller] Industrial cleaning and process chemicals
[title] TAX INVOICE
[details] Invoice number: TC-5820
[details] Date: 10 Dec 2026
[details] Purchase order: PO-2610
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Degreaser, 20 L can | 40 | 1,860.00 | 74,400.00
[totals] Subtotal: 74,400.00
[totals] GST 18%: 13,392.00
[totals] TOTAL
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: A bordered form with a dark green double-weight frame, company name in green serif type, a ruled table, and the subtotal, GST and total listed at the lower right.

Condition: An old paper invoice that was folded in three and opened again: clear fold lines, yellowed and slightly crumpled. A large brown tea stain sits over the total. IMPORTANT: print the word TOTAL, but no amount after it; the stain there is dark, with smeared ink, so nobody could read a number. The subtotal and GST above it stay readable at the edge of the stain.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```

## Prompt 10: Two-column office scan

```text
Create one photorealistic image of a single complete A4 page in portrait, seen from straight above, filling the whole frame from edge to edge. It is a made-up vendor invoice for testing software.

Print exactly the text below and no other text. Copy every digit, comma, slash and full stop exactly as written. The words in [square brackets] only tell you where the text goes, and | only separates table columns; do not print either.

[heading] Nimbrook Office Supplies
[title] TAX INVOICE
[details] Invoice number: NOS/1226/071
[details] Date: 14 December 2026
[details] Bill to: Norvane Appliances Pvt. Ltd., Pune
[table headings] Description | Quantity | Unit price | Amount
[table row 1] Office chair, mesh | 15 | 4,600.00 | 69,000.00
[totals] Subtotal: 69,000.00
[totals] GST 18%: 12,420.00
[totals] Total: ₹81,420.00
[tiny footer] GSTIN: SAMPLE. Sample document for software testing

Design: Two columns. A pale grey column on the left holds the vendor name and all the invoice details, one under another. The wide white column on the right holds the title, one item and the totals.

Condition: A plain office scan, straight, with very light grain. There is no purchase order number anywhere on the page, and no label for one.

Do not add a real company, logo, person, signature, stamp, address, phone number, email, website, bank detail, tax number, QR code or barcode. If a number would look wrong to you, still print it exactly as given.
```
