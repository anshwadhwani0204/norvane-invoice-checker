# Invoice checker

Reads a folder of vendor invoices, finds the purchase order behind each one, and decides: approve, hold for review, or reject, with a reason in plain English. Built for the accounts payable team of Norvane Appliances Pvt. Ltd., Pune. The company, its vendors and every invoice are invented.

**The idea in one line:** AI copies what is printed on the page. Fixed rules in ordinary code make every decision, so the same reading always gets the same answer and you can see why.

## How it works

| Stage | What happens | What can stop an invoice |
|---|---|---|
| 1. Open | Each page becomes a picture. If the PDF has real text, that is taken too. | File is damaged: could not read |
| 2. Read | AI copies each field exactly as printed and marks it read, not on page, or unreadable. | Still fails after six tries: could not read |
| | *Once every invoice is read, they are decided one at a time, in invoice-date order.* | |
| 3. Vendor | Is this vendor on the approved list? | Not on the list: reject. Unclear: hold |
| 4. Duplicate | Has this vendor already sent this invoice? | Yes: reject the less clear copy |
| 5. Order | Which purchase order is it for? | No usable PO number: hold, and suggest the likely order |
| 6. Checks | Number, date and total present? Sums right? Quantity within what is left? Price as agreed? | Any "no": hold |
| 7. Decision | Every check runs even if one fails. The most serious result wins. | |

A person decides every held invoice. Their note is logged beside the app's own decision.

## What you can do in it

1. **Sign in** as the company. The demo login is shown on the sign-in screen.
2. **Orders:** enter an order. It is saved in a database, and the Excel file is remade from it. Download the Excel any time.
3. **Run:** upload invoices as PDFs, photos (JPG, PNG), a folder or a zip.
4. **Results:** every field read, checked against the Excel, with a decision and a reason. Download it as Excel or JSON.

The same extraction works without the app. It writes one fixed JSON format for every invoice and checks each one against the Excel:

```bash
.venv/bin/python extract.py invoices --out extracted.json
```

`10_invoice_prompts.md` has ten prompts for making invoice pictures in ten formats.

## Run it on your Mac

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/streamlit run app.py --server.address localhost
```

`--server.address localhost` keeps it on your computer. Without it, anyone on the same Wi-Fi can open the app.

## The two ways of reading

Both send the same pages and instructions to the model, and get the same form back.

**Claude mode** needs no key. It calls Claude Code on your Mac with your own login. Sign in once:

```bash
claude auth login
```

**API mode** is for the hosted link. Get a key from Google AI Studio and set it before starting the app:

```bash
export GEMINI_API_KEY="paste-your-key-here"
```

To use Anthropic instead, set `ANTHROPIC_API_KEY` and `AI_PROVIDER=anthropic`. Model names, tolerances and limits are all in `settings.toml`. Keys never go in a file that Git tracks.

Google says free-tier content may be used to improve its products, so only send it invented invoices.

## Put it online

1. On [share.streamlit.io](https://share.streamlit.io), sign in with GitHub. To let it see a private repository, click your username, then **Settings**, **Linked accounts**, and under Source control **Connect here**.
2. Click **Create app**, then **Yup, I have an app**. Pick the repository, branch `main` and file `app.py`.
3. Open **Advanced settings**. Leave Python on 3.12, paste this line into **Secrets** with your own key, and save: `GEMINI_API_KEY = "your key"`
4. **Make it public:** click **Share** in the app, then **Make this app public**. An app from a private repository is private until you do this, so nobody else could open the link.
5. Open the link in a private browser window and run one invoice.

What to know about the free host:

- **It sleeps.** After 12 hours without visitors the app goes to sleep, and the next visitor has to click a button to wake it. Open it yourself before the interview.
- **It forgets.** Run history and new orders can be lost when it restarts. The app then starts again with the 13 original orders and an empty history. Nothing breaks.
- **The demo login is public.** It is printed on the sign-in screen so reviewers can get in. To use a private password, add `APP_PASSWORD = "..."` to Secrets.
- **It is shared.** Everyone with the link sees the same orders and history, and uses your free quota. A run is limited to 30 invoices.
- **Claude mode is not offered there,** because it needs your login on your computer.

## Test it

| Command | What it proves |
|---|---|
| `python testing/test_rules.py` | The rules, on the 15 invoices in 150 random file orders and on cases the 15 don't cover |
| `python testing/test_screens.py` | Every screen and every invoice opens without an error, and the review buttons work |
| `python testing/accuracy_test.py rules` | Decisions and totals when every page is read perfectly |
| `python testing/accuracy_test.py claude` | Real reading accuracy in Claude mode, field by field, by type of page |
| `python testing/accuracy_test.py api` | The same in API mode |
| `python testing/stress_test.py claude` | Where reading breaks: 48 new invoices on pages worn harder and harder (needs a Mac) |

### Results, 28 December 2026

**15 invoices drawn by code** (in `testing/`). Read three times in each mode. All 188 fields and all 15 decisions were right every time, and the totals matched the answer key.

| Mode | Model | Time for all 15 |
|---|---|---|
| Claude | Sonnet, through Claude Code | About 20 seconds |
| API | `gemini-3.5-flash-lite`, free tier | 82 to 138 seconds |

API mode was slow because Google's servers were overloaded that evening (error 503), not because of the app. A call that got through usually took 3 to 6 seconds. The bigger `gemini-3.8-flash` did not answer at all, which is why the smaller model is the default. To try it again, change `gemini_model` in `settings.toml`.

**10 invoice pictures made with Gemini,** the samples in the app: 4 approved, 5 on hold, 1 rejected, as planned, in both modes. Claude mode read all 158 values correctly. Gemini matched it except on invoice 02, where it copied the gap in the worn number without marking it unreadable; the rules now treat such a gap as a possible missing character.

**48 invoices neither had seen,** with new numbers, on pages worn harder and harder. All of them are correct, so a perfect reading is always approved:

| Pages | Mode | Fields read right | Marked unreadable | Wrong value | Approved with a wrong amount |
|---|---|---|---|---|---|
| Same wear as the test invoices | Claude | 200 of 200 | 0 | 0 | None |
| | API | 200 of 200 | 0 | 0 | None |
| Harder: more blur, fading and tilt | Claude | 199 of 200 | 1 | 0 | None |
| | API | 200 of 200 | 0 | 0 | None |
| Very hard: close to unreadable for a person too | Claude | 26 of 200 | 173 | 1 | None |
| | API | 26 of 124 | 24 | **74** | None |

**The two modes fail differently.** On a page it can't read, Claude says so. The small Gemini model guesses, despite being told not to, and its guesses can even add up. None was approved, because the made-up PO numbers, items and prices didn't match an order. That is the reason the rules check every reading against the order instead of trusting the model. (Six of the 16 very hard API pages never got an answer from Google, so they are not counted.)

**What these numbers don't show.** Every page here was drawn by code or made by an image generator, including the handwriting, and real invoices will be messier. The instructions to the model were also written by someone who knew what the first 15 look like. A misread invoice number is the hardest mistake to catch, because no sum depends on it.

Each test writes its numbers, including every mistake, to a file in `testing/`.

## What is in here

| File | What it does |
|---|---|
| `app.py`, `style.css` | The screens |
| `rules.py` | Every decision. No AI in this file |
| `reader.py` | Opens PDFs and asks a model to copy them, in either mode |
| `pipeline.py` | One run: read several at a time, then decide one by one |
| `orders.py` | Orders, in the database `data/orders.db`, and the Excel file made from it |
| `extract.py` | Folder of invoices to JSON, checked against the Excel, without the app |
| `store.py` | Run history, in `data/history.db` |
| `report.py` | The summary numbers and the Excel report |
| `settings.toml` | Tolerances, models and limits |
| `invoices/` | The 10 sample invoices shown in the app, each in a different format |
| `sample_output.json` | What the app extracted from those 10 |
| `testing/` | 15 more invoices with an answer key, and all the tests. The app never opens this folder |
| `10_invoice_prompts.md` | Ten prompts for invoice pictures in ten formats |
| `ASSUMPTIONS.md` | Choices made |

To make an invoice for an order you have just raised (needs a Mac):

```bash
.venv/bin/python testing/make_invoices.py --for PO-2614
```
