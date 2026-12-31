"""Opens every screen and every invoice with finished results, uses the review buttons, and fails if anything shows an error.

python testing/test_screens.py
"""
import json
import logging
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
logging.disable(logging.WARNING)  # Streamlit is chatty when it runs without a browser

from streamlit.testing.v1 import AppTest

import orders
import reader
import rules
import store
from facts import FACTS, expected_reading

store.DB = Path(tempfile.mkdtemp()) / "history.db"
orders.DB, orders.FILE = store.DB.with_name("orders.db"), store.DB.with_name("orders.xlsx")
SOURCE = (ROOT / "app.py").read_text()
SETUP = f"__file__ = {str(ROOT / 'app.py')!r}\n" + SOURCE[:SOURCE.index("pages = st.navigation(")]


def a_finished_run():
    """The 15 sample invoices with perfect readings, plus one file that could not be read."""
    vendors, book = orders.VENDORS, orders.starting_orders()
    facts, names = {f["n"]: f for f in FACTS}, json.loads((HERE / "file_names.json").read_text())
    run, invoices = store.start("claude", "test", "Sample folder", False, vendors, book, []), {}
    for name, n in names.items():
        data = (HERE / "invoices" / name).read_bytes()
        invoices[name] = data, rules.Invoice(name, expected_reading(facts[n]), reader.fingerprint(data), facts[n]["kind"] == "digital")
    for result in rules.decide_all([i for _, i in invoices.values()], vendors, book):
        data, invoice = invoices[result["file"]]
        store.save(run, result["file"], data, invoice.sha, True, 1.0, invoice.reading, result)
    store.save(run, "broken.pdf", b"not a pdf", "broken", False, 0.1, None, rules.unread("broken.pdf", "The file is damaged, or it is not a PDF."))
    store.finish(run, "Complete")
    return str(run), {n: name for name, n in names.items()}


def open_screen(page, **address):
    at = AppTest.from_string(SETUP + f"\n{page}()", default_timeout=30)
    for key, value in address.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception, f"{page} {address}: {at.exception[0].message}"
    return at


def press(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception, f"pressing {label}: {at.exception[0].message}"


if __name__ == "__main__":
    run, files = a_finished_run()
    for page in ("run_page", "history_page", "orders_page"):
        open_screen(page)
    open_screen("results_page", run=run)
    for file in [*files.values(), "broken.pdf"]:
        open_screen("results_page", run=run, file=file)

    at = open_screen("results_page", run=run, file=files[14])
    press(at, "Confirm PO-2612")
    at = open_screen("results_page", run=run, file=files[11])
    press(at, "Approve anyway")  # without a note, nothing may change
    final = lambda n: next(r for r in store.load(int(run))["results"] if r["file"] == files[n])["final"]
    assert (final(14), final(11)) == ("Approve", "Hold")
    at.text_input[0].set_value("Agreed with the site").run()
    press(at, "Reject")
    assert final(11) == "Reject" and len(store.load(int(run))["actions"]) == 2
    open_screen("results_page", run=run)

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()  # nothing shows before signing in
    login = lambda word: (at.text_input[0].set_value("norvane"), at.text_input[1].set_value(word), press(at, "Sign in"))
    assert not at.exception and [t.value for t in at.title] == ["Norvane Appliances"]
    login("wrong")
    assert [t.value for t in at.title] == ["Norvane Appliances"]
    login(orders.tomllib.loads((ROOT / "settings.toml").read_text())["login"]["password"])
    assert [t.value for t in at.title] == ["Run"]

    before = orders.saved()[1]
    po = orders.add("V-107", [{"item": "Test item", "qty": orders.Decimal(2), "price": orders.Decimal("9.50")}])
    assert orders.saved() == orders.load(orders.FILE) and len(orders.saved()[1]) == len(before) + 1 and po == "PO-2614"
    print(f"All screens opened without an error: 4 pages and {len(files) + 1} invoices. Confirm, approve without a note, and reject all behave. Sign-in works, and the database and Excel file agree.")
