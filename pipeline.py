"""One run: open and read every invoice, several at a time, then decide them one by one in invoice-date order.

The work happens in the background, so moving around the app never interrupts it. LIVE holds what each invoice is
doing right now; the Run screen draws exactly that.
"""
import io
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

import orders as orders_file
import reader
import rules
import store

LIVE = {}  # run number -> {"board": {file: {stage: {"state", "text"}}}, "started", "done", "problem"}
LIMIT = reader.SETTINGS["max_invoices"]
KINDS = ["pdf", "png", "jpg", "jpeg", "webp"]


def collect(uploads):
    """Every invoice in a mix of PDFs, pictures, folders and zips, as [(name, bytes)], plus the names that were skipped."""
    found, skipped = [], []

    def keep(path, get, size):
        name = PurePosixPath(path.replace("\\", "/")).name
        if name.startswith(".") or "__MACOSX" in path:
            return  # files macOS adds by itself
        if PurePosixPath(name).suffix.lower()[1:] not in KINDS or size > reader.SETTINGS["max_file_mb"] * 1024 * 1024:
            return skipped.append(name)
        stem, ending, taken = PurePosixPath(name).stem, PurePosixPath(name).suffix, {n for n, _ in found}
        copies = 2
        while name in taken:
            name, copies = f"{stem} ({copies}){ending}", copies + 1
        found.append((name, get()))
        if len(found) > LIMIT:
            raise ValueError(f"One run can take up to {LIMIT} invoices.")

    for path, data in uploads:
        if path.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    for entry in sorted(archive.infolist(), key=lambda e: e.filename):
                        if not entry.is_dir():
                            keep(entry.filename, lambda: archive.read(entry), entry.file_size)
            except (zipfile.BadZipFile, RuntimeError):
                raise ValueError(f"{path} could not be opened. It may be damaged or password-protected.") from None
        else:
            keep(path, lambda: data, len(data))
    return found, skipped


def start(files, orders_source, mode, source, memory=False):
    """Begin a run in the background and return its number."""
    vendors, orders = orders_file.load(orders_source)
    earlier = store.approved_before() if memory else []
    run = store.start(mode, reader.MODEL[mode], source, memory, vendors, orders, earlier)
    LIVE[run] = {"board": {name: {} for name, _ in files}, "started": time.time(), "done": False, "problem": None}
    threading.Thread(target=_work, args=(run, files, vendors, orders, mode, earlier), daemon=True).start()
    return run


def _work(run, files, vendors, orders, mode, earlier):
    live = LIVE[run]

    def tell(file, stage, state, text=""):
        live["board"][file][stage] = {"state": state, "text": text}

    def open_and_read(item):
        name, data = item
        began, stage, digital = time.monotonic(), "Open", False
        try:
            tell(name, "Open", "Running")
            pictures, text = reader.open_pdf(data)
            digital = bool(text)
            tell(name, "Open", "Pass", "Text and picture" if digital else "Picture only")
            stage = "Read"
            tell(name, "Read", "Running")
            reading = reader.read(pictures, text, mode, tell=lambda note: tell(name, "Read", "Running", note))
            seconds = time.monotonic() - began
            tell(name, "Read", "Pass", f"{seconds:.1f} s")
            return name, data, digital, seconds, reading, None
        except Exception as error:  # one bad file must never stop the others
            problem = str(error) if isinstance(error, reader.ReadError) else f"Something unexpected went wrong: {error}"
            tell(name, stage, "Failed", "Could not read")
            tell(name, "Decision", "Could not read", problem)
            return name, data, digital, time.monotonic() - began, None, problem

    try:
        with ThreadPoolExecutor(reader.SETTINGS["parallel"]) as pool:
            pages = {page[0]: page for page in pool.map(open_and_read, files)}
        readable = [rules.Invoice(name, reading, reader.fingerprint(data), digital)
                    for name, data, digital, _, reading, problem in pages.values() if not problem]
        results = {r["file"]: r for r in rules.decide_all(readable, vendors, orders, earlier, tell)}
        for name, data, digital, seconds, reading, problem in pages.values():
            store.save(run, name, data, reader.fingerprint(data), digital, seconds, reading,
                       rules.unread(name, problem) if problem else results[name])
        store.finish(run, "Complete")
    except Exception as error:
        live["problem"] = f"The run stopped: {error}"
        store.finish(run, "Failed")
    live["ended"], live["done"] = time.time(), True


def state(row):
    """A run's status as people should see it. A run that was going when the app restarted is shown as interrupted."""
    if row["status"] == "Running" and row["id"] not in LIVE:
        return "Interrupted"
    waiting, unread = (sum(final == f for final, _ in row["finals"]) for f in ("Hold", "Could not read"))
    if row["status"] == "Complete" and (waiting or unread):
        return f"{waiting} to review" if waiting else f"{unread} not read"
    return row["status"]


# ---- what a reviewer can do with a held invoice -----------------------------------------------------------------------

def review(run, file, action, note=""):
    """Approve or reject a held invoice. The app's own decision and reason stay on record beside it."""
    result = next(r for r in store.load(run)["results"] if r["file"] == file)
    result["final"], result["review"] = action, {"action": action, "note": note}
    store.act(run, file, {"Approve": "Approved", "Reject": "Rejected"}[action], note, result)
    return result


def confirm_order(run, file, po):
    """A person has said which order it is, so run every check again against that order."""
    whole = store.load(run)
    invoice = next(i for i in whole["invoices"] if i["file"] == file)
    approved = whole["earlier"] + [r for r in whole["results"] if r["final"] == "Approve"]
    book = rules.open_book(whole["vendors"], whole["orders"], approved)
    result = rules.decide(rules.Invoice(file, invoice["reading"], invoice["sha"], bool(invoice["digital"])), book, confirmed=po)
    result["review"] = {"action": f"Confirmed {po}", "note": ""}
    store.act(run, file, f"Confirmed {po}", "", result)
    return result


def over_order(run, file):
    """What would go over the order if this held invoice were approved, as plain text, or None."""
    whole = store.load(run)
    result = next(r for r in whole["results"] if r["file"] == file)
    if not result["order"]:
        return None
    left = rules.open_book(whole["vendors"], whole["orders"], whole["earlier"] + [r for r in whole["results"] if r["final"] == "Approve"])["left"][result["order"]]
    lines = whole["orders"][result["order"]]["lines"]
    over = [f"{rules.count(rules.Decimal(q) - left[int(i)])} more of {lines[int(i)]['item']}" for i, q in result["billed"].items() if rules.Decimal(q) > left[int(i)]]
    return f"Approving this takes {result['order']} over: {' and '.join(over)} than ordered." if over else None
