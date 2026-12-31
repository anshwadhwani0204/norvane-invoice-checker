"""Run history: every run, its invoices, the PDFs and the reviewers' actions, in one SQLite file (data/history.db)."""
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

DB = Path(__file__).with_name("data") / "history.db"
TABLES = """
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, started TEXT, finished TEXT, mode TEXT, model TEXT, source TEXT,
                                 memory INTEGER, status TEXT, book TEXT);
CREATE TABLE IF NOT EXISTS files (sha TEXT PRIMARY KEY, pdf BLOB);
CREATE TABLE IF NOT EXISTS invoices (run INTEGER, file TEXT, sha TEXT, digital INTEGER, seconds REAL, reading TEXT, result TEXT,
                                     PRIMARY KEY (run, file));
CREATE TABLE IF NOT EXISTS actions (id INTEGER PRIMARY KEY, run INTEGER, file TEXT, at TEXT, action TEXT, note TEXT);
"""


def _database():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    return closing(db)


def now():
    """The time in India, wherever the server is."""
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None, microsecond=0)


def start(mode, model, source, memory, vendors, orders, earlier):
    """Save a new run with a copy of the orders as they are now, so old results still make sense after orders change."""
    book = json.dumps({"vendors": vendors, "orders": orders, "earlier": earlier}, default=str)
    with _database() as db, db:
        return db.execute("INSERT INTO runs (started, mode, model, source, memory, status, book) VALUES (?,?,?,?,?,'Running',?)",
                          (now().isoformat(), mode, model, source, int(memory), book)).lastrowid


def finish(run, status):
    with _database() as db, db:
        db.execute("UPDATE runs SET finished = ?, status = ? WHERE id = ?", (now().isoformat(), status, run))


def save(run, file, data, sha, digital, seconds, reading, result):
    with _database() as db, db:
        db.execute("INSERT OR IGNORE INTO files VALUES (?,?)", (sha, data))  # the same PDF is only stored once
        db.execute("INSERT OR REPLACE INTO invoices VALUES (?,?,?,?,?,?,?)",
                   (run, file, sha, int(digital), seconds, json.dumps(reading), json.dumps(result)))


def runs():
    """Every run, newest first, with the final decision of each of its invoices."""
    with _database() as db:
        rows = [dict(r) for r in db.execute("SELECT id, started, finished, mode, model, source, memory, status FROM runs ORDER BY id DESC")]
        finals = db.execute("SELECT run, json_extract(result, '$.final') AS final, json_extract(result, '$.amount') AS amount FROM invoices").fetchall()
    for row in rows:
        row["finals"] = [(f["final"], Decimal(f["amount"] or 0)) for f in finals if f["run"] == row["id"]]
    return rows


def load(run):
    """One run with its orders and invoices, or None."""
    with _database() as db:
        found = db.execute("SELECT * FROM runs WHERE id = ?", (run,)).fetchone()
        if not found:
            return None
        invoices = [dict(r) for r in db.execute("SELECT * FROM invoices WHERE run = ?", (run,))]
        actions = [dict(r) for r in db.execute("SELECT * FROM actions WHERE run = ? ORDER BY id", (run,))]
    whole = dict(found) | json.loads(found["book"])
    for order in whole["orders"].values():
        order["date"] = date.fromisoformat(order["date"])
        order["lines"] = [{"item": line["item"], "qty": Decimal(line["qty"]), "price": Decimal(line["price"])} for line in order["lines"]]
    for invoice in invoices:
        invoice["reading"], invoice["result"] = json.loads(invoice["reading"]), json.loads(invoice["result"])
    whole["invoices"] = sorted(invoices, key=lambda i: (i["result"]["date"] or "9999", i["file"]))
    whole["results"], whole["actions"] = [i["result"] for i in whole["invoices"]], actions
    return whole


def pdf(sha):
    with _database() as db:
        return db.execute("SELECT pdf FROM files WHERE sha = ?", (sha,)).fetchone()["pdf"]


def act(run, file, action, note, result):
    """Log what a reviewer did, and save the invoice's new result."""
    with _database() as db, db:
        db.execute("INSERT INTO actions (run, file, at, action, note) VALUES (?,?,?,?,?)", (run, file, now().isoformat(), action, note))
        db.execute("UPDATE invoices SET result = ? WHERE run = ? AND file = ?", (json.dumps(result), run, file))


def approved_before():
    """Invoices approved in earlier runs, each once, for the 'Also check against earlier runs' option."""
    with _database() as db:
        rows = db.execute("SELECT run, result FROM invoices WHERE json_extract(result, '$.final') = 'Approve' ORDER BY run").fetchall()
    seen = {}
    for row in rows:
        result = json.loads(row["result"]) | {"run": row["run"]}
        seen.setdefault((result["vendor_id"], result["invoice_number"]), result)
    return list(seen.values())
