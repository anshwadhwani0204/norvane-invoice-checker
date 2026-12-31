# Assumptions

Where the case study or the brief left room, this is what was chosen and why.

## The process

1. **The folder stands in for the AP mailbox.** The case study says invoices arrive by email. Fetching them from a mailbox is left out; the app starts from the folder of PDFs.
2. **This is a two-way match:** invoice against purchase order. There is no record of goods received, so the app cannot tell whether what was billed actually arrived. A held quantity asks the clerk to check.
3. **18% GST on everything.** Real rates differ by item. One rate keeps the test data simple; it is a single number in `settings.toml`.
4. **Rupees only, English only, no credit notes.** GSTIN checks, TDS and e-invoice QR codes are also left out.
5. **An invoice has up to 5 pages and 15 MB, and a run has up to 30 invoices.** This also stops a public link from running up a bill.

## Vendors

6. **Match on vendor ID if printed, otherwise on name.** "Pvt. Ltd.", "LLP" and "M/s" are ignored. A shortened name is accepted only if it fits exactly one vendor, so "Brightloom" alone is held.
7. **A near-miss name is held, not rejected.** "Kavrlx Fasteners" may be one misread letter, or somebody imitating a vendor. Either way a person should look.

## Duplicates

8. **Same vendor and same number is a duplicate,** ignoring spaces and punctuation.
9. **If part of the number can't be read,** it counts as a duplicate only when the vendor, date and total are the same and every character that can be read appears in the same order in the other number.
10. **The clearer copy is kept:** the one with fewer unreadable fields. Real text beats a picture.
11. **The vendor list has no repeats.** If one supplier were listed twice under two IDs, the same invoice sent to each would not be caught, because duplicates are checked within one vendor.
12. **Runs don't remember each other unless you tick a box.** With "Also check against earlier runs" off, the same folder always gives the same answer, which suits testing and demos. With it on, the app also catches an invoice approved last month. In daily use it should be on.

## Orders and quantities

13. **Invoices are decided in invoice-date order,** after all of them are read, so the order of the files never matters.
14. **Only approved invoices use up an order's quantity.** Held and rejected ones use up nothing until a person approves them.
15. **A PO number that isn't in the file, or belongs to another vendor, is treated like a missing one:** hold, and suggest an order if exactly one fits.
16. **Items are matched on their words, in any order, but sizes must agree.** "Hex bolt M8, 50 mm" is "M8 hex bolt, 50 mm". A 60 mm bolt is not.

## Amounts

17. **The amount is compared with the order price for the quantity billed,** not with the whole order. Otherwise every part-invoice would be held for being too small.
18. **A difference is allowed only if it is within both 1% and ₹500,** in either direction. It is checked on each line as well as on the total, so two wrong prices can't cancel out.
19. **Quantity has no tolerance.**
20. **Sums on the page must agree to within ₹1,** to allow for rounding.
21. **Anything printed but unreadable is held,** even if the rest adds up.
22. **When the total can't be read,** the figure worked out from the lines and tax is shown, always labelled as calculated. It is also the value used in the summary for that invoice.

## Reading

23. **Dates are day first.** 02/12/2026 is 2 December.
24. **The decision is repeatable; the reading may not be.** The same reading always gets the same decision, but a model can read a hard page differently on another day. That is why the arithmetic and order checks exist. In three runs on the 15 test invoices the readings were identical.
25. **A file nobody could open or read is a fourth outcome, "Could not read",** counted apart from held invoices.

## Screens

26. **The live view has seven stages, not six.** Duplicate has its own column, because it is one of the main cases to show.
27. **One login per company, not per person.** The reviewer writes who agreed and why in the note. A real rollout would give each person their own account and store passwords hashed.
28. **A reviewer can approve more than was ordered,** after a warning. The app advises; a person is responsible.

## Test data

29. **The 10 sample invoices were made with Gemini, and 15 more were drawn by code for testing.** The Gemini prompts, the 15 drawings and the answer key all come from one list of facts, and the numbers on the 10 pictures were checked against it.
30. **On the drawn invoice 12 the total's digits are left out, not just covered,** so no model can recover them.
31. **The case study asks for 2 to 4 edge cases.** Three are presented: a disguised duplicate, an unreadable total and a missing PO number. The app also handles one order split over two invoices. The other samples check ordinary rules.
