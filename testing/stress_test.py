"""Reads invoices nobody has seen before, on pages worn harder and harder, to find where reading breaks and what happens then.

python testing/stress_test.py claude     or: api        (needs a Mac, because it draws new invoices)

Every invoice here is correct and matches its order, so a perfect reading is always approved. What matters most is the last
column: a wrong value that still got approved is money paid on a misreading.
"""
import argparse
import io
import random
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pypdfium2
from PIL import Image, ImageFilter

import make_invoices
from accuracy_test import HERE, compare
from facts import FACTS, expected_reading
import reader
import rules

LEVELS = {  # how much worse than the 15 test invoices: (blur, how much ink is lost, extra tilt in degrees, height in pixels)
    "Same wear, new numbers": (0, 0, 0, None),
    "Harder": (1.3, .35, 3, 1300),
    "Very hard": (2.2, .55, 6, 950),
}


def new_facts(seed):
    """The eight picture designs again, with new numbers, dates, quantities and prices, and nothing missing or hidden."""
    rng, out = random.Random(seed), []
    for f in FACTS:
        if f["kind"] == "digital":
            continue
        number = "".join(str(rng.randint(0, 9)) if c.isdigit() else c for c in (f["number"] or "BPL/2627/000").replace("?", "0"))
        lines = [(item, rng.randint(3, 980), f"{rng.randint(50, 90000) / 20:.2f}") for item, _, _ in f["lines"]]
        while sum(q * Decimal(p) for _, q, p in lines) > 80000:  # keep the amounts the size the designs have room for
            lines = [(item, max(1, q // 2), p) for item, q, p in lines]
        day = date(2026, 4, 1) + timedelta(days=rng.randint(0, 260))
        out.append({**f, "number": number, "date": day.strftime(rng.choice(["%d/%m/%Y", "%d %b %Y"])), "lines": lines, "hidden": False,
                    "po": f"PO-{rng.randint(1000, 9999)}"})
    return out


def worsen(picture, level, rng):
    blur, lost, tilt, height = LEVELS[level]
    if height:
        picture = picture.resize((int(picture.width * height / picture.height), height), Image.LANCZOS)
        picture = picture.rotate(float(rng.uniform(-tilt, tilt)), Image.BICUBIC, fillcolor=(150, 148, 142)).filter(ImageFilter.GaussianBlur(blur))
        a = np.asarray(picture).astype(np.float32) / 255
        paper = np.median(a, axis=(0, 1))
        picture = Image.fromarray((np.clip(a + (paper - a) * lost + rng.normal(0, .035, a.shape), 0, 1) * 255).astype(np.uint8))
    shot = io.BytesIO()
    picture.save(shot, "JPEG", quality=80)
    return shot.getvalue()


def draw(f):
    """The clean picture of one new invoice. Drawn one at a time, because the PDF library can't be used by two threads at once."""
    with tempfile.TemporaryDirectory() as folder:
        # invoices 2 and 12 lose their gap and their stain here, because every value on these pages is meant to be readable
        make_invoices.draw({**f, "n": {2: 6, 12: 14}.get(f["n"], f["n"])}, Path(folder, "page.pdf"))
        page = pypdfium2.PdfDocument(Path(folder, "page.pdf").read_bytes())
        picture = page[0].render(scale=reader.LONG_EDGE / max(page[0].get_size())).to_pil().convert("RGB")
        page.close()
    return picture


def one(job):
    f, level, mode, shot = job
    try:
        got = reader.read([shot], "", mode)
    except reader.ReadError as problem:
        return level, None, str(problem), None
    vendors = {"V-101": f["vendor"]}
    order = {"po": f["po"], "date": date(2026, 4, 1), "vendor_id": "V-101", "lines": [{"item": i, "qty": Decimal(q), "price": Decimal(p)} for i, q, p in f["lines"]]}
    decision = rules.decide_all([rules.Invoice("page", got, "page")], vendors, {f["po"]: order})[0]
    return level, compare(expected_reading(f), got), decision["decision"], f


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("mode", choices=["claude", "api"])
    args.add_argument("--sets", type=int, nargs="+", default=[1, 2], help="each number draws another set of eight new invoices")
    args = args.parse_args()
    if reader.problem_with(args.mode):
        sys.exit(reader.problem_with(args.mode))
    pages = [(f, draw(f)) for seed in args.sets for f in new_facts(seed)]
    jobs = [(f, level, args.mode, worsen(picture, level, np.random.default_rng(f["n"]))) for level in LEVELS for f, picture in pages]
    with ThreadPoolExecutor(reader.SETTINGS["parallel"]) as pool:
        done = list(pool.map(one, jobs))
    lines = [f"# Stress test: {args.mode} mode", "", f"{datetime.now():%d %b %Y, %H:%M}. Read by: {reader.MODEL[args.mode]}. {len(done)} pages with new numbers, none of them among the 15 test invoices.", "",
             "Pages at every level are correct and match their order. \"Harder\" adds blur, fading, noise and tilt. \"Very hard\" is close to unreadable for a person too.", "",
             "| Pages | Fields read right | Marked unreadable or missing | Wrong value | Pages approved | Approved with a wrong amount, quantity or price |", "|---|---|---|---|---|---|"]
    mistakes = []
    for level in LEVELS:
        fields, approved, slipped, pages = Counter(), 0, 0, [d for d in done if d[0] == level]
        for _, rows, decision, f in pages:
            if rows is None:
                fields["failed"] += 1
                mistakes.append(f"| {level} | | whole page | | {decision} |")
                continue
            fields.update(r[3] for r in rows)
            approved += decision == "Approve"
            wrong = [r for r in rows if r[3] in ("wrong value", "invented")]
            slipped += decision == "Approve" and any(r[0] in ("total", "subtotal", "tax") or r[0].startswith("line") and "description" not in r[0] for r in wrong)
            mistakes += [f"| {level} | {f['vendor']} | {r[0]} | {r[1]} | {r[2]} | {decision} |" for r in rows if r[3] in ("wrong value", "invented") or (r[3] == "missed" and level != "Very hard")]
        total = sum(v for k, v in fields.items() if k != "failed")
        lines.append(f"| {level} | {fields['right']} of {total} ({fields['right'] / total:.1%}) | {fields['missed']} | {fields['wrong value'] + fields['invented']} | {approved} of {len(pages)} | {slipped} |")
    lines += ["", "Every wrong value is listed here, and every field marked unreadable or missing except on the very hard pages, where there are too many."] if mistakes else []
    lines += ["", "| Pages | Vendor | Field | Should be | Was | Decision |", "|---|---|---|---|---|---|", *mistakes] if mistakes else ["", "Nothing was wrong."]
    text = "\n".join(lines) + "\n"
    (HERE / f"stress_{args.mode}.md").write_text(text)
    print(text)
