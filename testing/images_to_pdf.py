"""Builds testing/invoices/, the folder the accuracy test reads: 15 PDFs with neutral names, in shuffled order.

python testing/images_to_pdf.py                 the code version of every invoice
python testing/images_to_pdf.py --use 2 6 8     your Gemini images for these, the code version for the rest

Check the images against the answer key first: python testing/accuracy_test.py claude --images
"""
import argparse
import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageOps

from facts import FACTS

HERE = Path(__file__).parent
A4 = (1654, 2339)  # pixels at 200 dots per inch


def picture(n):
    """The Gemini image for invoice n, or None."""
    return next((p for p in sorted((HERE / "gemini_images").glob(f"{n:02d}.*")) if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--use", nargs="*", type=int, default=[], help="invoice numbers whose Gemini image you have checked")
    use = set(args.parse_args().use)
    digital = {f["n"] for f in FACTS if f["kind"] == "digital"}
    if use & digital:
        sys.exit(f"Invoice {min(use & digital)} has to contain real text, so it always uses the code version.")
    missing = [n for n in sorted(use) if not picture(n)]
    if missing:
        sys.exit(f"There is no image for invoice {missing[0]}. Save it as testing/gemini_images/{missing[0]:02d}.png")

    numbers = [f["n"] for f in FACTS]
    # shuffled the same way every time, so the demo script stays right. This seed puts the photocopy before its
    # original and part 2 before part 1, which is the harder order.
    random.Random(2030).shuffle(numbers)
    out = HERE / "invoices"
    out.mkdir(exist_ok=True)
    for old in out.glob("scan_*.pdf"):
        old.unlink()
    names = {}
    for place, n in enumerate(numbers, 1):
        name = f"scan_{place:03d}.pdf"
        names[name] = n
        if n in use:
            page = ImageOps.pad(Image.open(picture(n)).convert("RGB"), A4, Image.LANCZOS, color="white")
            page.save(out / name, "PDF", resolution=200, quality=88, title="Invoice")
        else:
            shutil.copy(HERE / "drawn" / f"{n:02d}.pdf", out / name)
    (HERE / "file_names.json").write_text(json.dumps(names, indent=1))  # only the accuracy test reads this
    print(f"testing/invoices/: 15 PDFs, {len(use)} from Gemini images, {15 - len(use)} from code")
    print("  ".join(f"{name}=#{n}" for name, n in names.items()))
