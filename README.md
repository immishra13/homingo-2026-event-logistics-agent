# Event Logistics Agent

Turns vendor/guest **WhatsApp-style messages into an Excel logistics sheet**
for weddings and events. Paste a chat (Hinglish / Hindi / English) or upload
a `.txt` chat export — get a clean `.xlsx` with structured rows:

| Date | Time | Vendor | Category | Item / Task | Quantity | Location | Status | Contact |
|---|---|---|---|---|---|---|---|---|
| 2026-12-02 | 19:00 | Vibrant Celebration | F&B | confirmed, 200 guests dinner, buffet 7 PM lawn side | 200 guests | Lawn | Done | |
| 2026-12-02 | 16:00 | Karan Decorators | Decor | stage aur mandap ka decor shaam 4 baje tak ready chahiye… | 200 pieces | Stage | Pending | |
| 2026-12-02 | 12:00 | Majestic Event | Logistics | 150 chairs + 20 tables dopahar 12 baje tak hall me lag jayenge… | 150 chairs; 20 tables | Hall | To do | |

Built for **Homingo Hack Days 2026** by Ankur Mishra (solo). Grounded in his
real event work: 50+ weddings, 3 years, with The Promising Knot, Karan
Decorators, Majestic Event, Vibrant Celebration, Evvara, WNR, The Event
Troops and The Dream Weaviers. Sample data uses only these real company
names and is labelled as sample.

## How it works

- **Split** — reads WhatsApp export lines (`[02/12/2026, 10:15] Name: text`),
  joins continuation lines; plain pasted lines work too.
- **Extract** — time (`10 baje`, `6:30 PM`, `shaam 7 baje`), quantities
  (`150 chairs`, `50 kg paneer`), vendor (real company names in the text or
  sender), location (hall, lawn, stage, entrance…) and phone numbers.
- **Classify** — category by keyword: Decor, F&B, Logistics, Show Flow,
  Hospitality (English + Roman Hindi: `khana`, `kursi`, `mehmaan`,
  `sajawat`, `baraat`…). Anything unclear is `General`.
- **Status** — best-effort read of the wording (`ho gaya` → Done,
  `chahiye` → Pending, else `To do`).

**It never invents prices or figures.** Quantities come only from numbers
actually written in a message, and there is no price column at all.

Time heuristic (documented): bare early-hour times in event chats usually
mean PM — `4 baje` reads as 16:00. When a message mentions two times, the
first one mentioned is the row time (`baraat 6 PM, varmala 7:30 PM` →
18:00); a qualifier still beats the bare time inside it (`shaam 7 baje`
reads as 19:00, not 07:00).

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Web UI

```bash
python app.py
# open http://127.0.0.1:5000
```

Paste chat text (or upload a `.txt` export), press **Parse chat** to preview
the rows, then **Download .xlsx**. A **Load sample chat** button fills in
`sample_chat.txt`.

### CLI

```bash
python cli.py sample_chat.txt
# Parsed 19 messages -> sample_chat_logistics.xlsx
#   Decor: 5
#   Logistics: 4
#   Show Flow: 4
#   Hospitality: 4
#   F&B: 2

python cli.py my-chat.txt -o wedding-logistics.xlsx
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Covers time/quantity/vendor extraction, Hinglish category matching, status
detection, the full sample chat (19 rows, all 8 companies, all 5 categories)
and an Excel round-trip (write → read back → same rows).

## Project structure

```
app.py                  Flask web UI (paste chat -> preview -> download .xlsx)
cli.py                  CLI: .txt chat export -> .xlsx
event_logistics/
  __init__.py           Package exports (parse_chat, write_xlsx)
  parser.py             WhatsApp splitting + field extraction (the core)
  excel_writer.py       openpyxl sheet: header, freeze panes, filters
sample_chat.txt         Sample wedding chat (fictional messages, real companies)
tests/test_parser.py     Unit tests
templates/index.html    Web UI page (plain HTML/CSS/JS)
static/style.css        Normal CSS, no frameworks
static/app.js           Vanilla JS, no libraries
DEMO_SCRIPT.md          60-75s demo video script (screen recording + voiceover)
PITCH_DECK.md           7-slide pitch deck (submission requirement)
requirements.txt        Runtime deps: Flask + openpyxl
requirements-dev.txt    Dev deps: pytest
```

## Notes

- Python 3.12, Flask + openpyxl only. No paid APIs, no accounts, no keys.
- AI approach: rule-based NLP — regex/keyword extraction and classification (time, quantity, vendor, category, status). No LLM, no external model or API call.
- `sample_chat.txt` is clearly sample data (fictional messages, 2 Dec 2026,
  Mehta wedding) — the parser works on any real chat export the same way.
- Homingo Hack Days 2026: submitted 7 Dec 2026, 16:50 IST, Agents track
  (Pass ID `HK26-6D237F`, solo), in the reopened final window. Results
  21 Dec 2026, 18:00 IST.
