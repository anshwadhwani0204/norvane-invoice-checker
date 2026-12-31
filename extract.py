"""Reads a folder of invoices (PDFs or pictures), saves every field as JSON in one fixed format, and checks it against the orders Excel file.

python extract.py my_invoices                                  uses Claude, writes extracted.json
python extract.py my_invoices --mode api --excel orders.xlsx --out result.json
"""
import argparse
import json
import os
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import orders
import pipeline
import reader
import report
import rules


def read(path):
    try:
        pictures, text = reader.open_pdf(path.read_bytes())
        return path, reader.read(pictures, text, args.mode), bool(text), None
    except reader.ReadError as problem:
        return path, None, False, str(problem)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("folder", type=Path)
    args.add_argument("--mode", choices=["claude", "api"], default="claude")
    args.add_argument("--excel", type=Path, default=orders.FILE)
    args.add_argument("--out", type=Path, default=Path("extracted.json"))
    args = args.parse_args()
    secrets = Path(__file__).with_name(".streamlit") / "secrets.toml"
    if secrets.exists():  # the same saved key the app uses
        for name, value in tomllib.loads(secrets.read_text()).items():
            os.environ.setdefault(name, str(value))
    files = sorted(p for p in args.folder.glob("*") if p.suffix.lower()[1:] in pipeline.KINDS)
    if not files:
        sys.exit(f"There are no PDFs or pictures in {args.folder}.")
    if reader.problem_with(args.mode):
        sys.exit(reader.problem_with(args.mode))
    vendors, book = orders.load(args.excel)
    with ThreadPoolExecutor(reader.SETTINGS["parallel"]) as pool:
        pages = list(pool.map(read, files))
    invoices = [rules.Invoice(p.name, reading, reader.fingerprint(p.read_bytes()), digital) for p, reading, digital, problem in pages if not problem]
    results = {r["file"]: r for r in rules.decide_all(invoices, vendors, book)}
    out = [report.as_json(p.name, reading, results.get(p.name) or rules.unread(p.name, problem)) for p, reading, _, problem in pages]
    args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    for i in out:
        print(f"{i['file']:24}{i['check']['decision']:16}{i['check']['order'] or '':10}{i['check']['reason']}")
    print(f"\nSaved {len(out)} invoices to {args.out}")
