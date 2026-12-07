# Event Logistics Agent — Pitch Deck (Homingo Hack Days 2026)

Built for the Homingo submission, which requires a pitch-deck link.
Every fact below comes from the project's README and verified local run
(28 Nov 2026). Nothing invented: no prices, no made-up users or revenue.
Commit this file with the repo and link the GitHub page as the deck link,
or paste the slides into Google Slides / Canva for a prettier version.

Built solo by Ankur Mishra — Pass ID HK26-6D237F.
Repo (once created): https://github.com/immishra13/homingo-2026-event-logistics-agent

---

## Slide 1 — Title

**Event Logistics Agent**
WhatsApp chats in. Excel logistics sheet out.

Built solo by Ankur Mishra — 50+ weddings, 3 years of real event work.
Homingo Hack Days 2026

## Slide 2 — The problem

Wedding and event logistics live in scattered WhatsApp chats.
Vendors message in Hinglish, Hindi and English — "stage aur mandap ka
decor shaam 4 baje tak ready chahiye", "150 chairs + 20 tables dopahar
12 baje tak hall me lag jayenge".

Somebody has to retype all of it into a sheet, by hand, before the
show. That is slow, and one missed time or quantity becomes chaos
on show day.

## Slide 3 — The solution

Paste a WhatsApp chat export (or a pasted chat) into the web UI,
press **Parse chat**, download a clean `.xlsx`.

One sheet, 9 columns: Date | Time | Vendor | Category |
Item / Task | Quantity | Location | Status | Contact.

Sample run: 19 messages from one wedding chat → 19 structured rows.

## Slide 4 — How it works

- **Split** — reads WhatsApp export lines, joins continuation lines.
- **Extract** — time ("10 baje", "6:30 PM", "shaam 7 baje"),
  quantities ("150 chairs", "50 kg paneer"), vendor, location,
  phone numbers.
- **Classify** — Decor, F&B, Logistics, Show Flow, Hospitality
  (English + Roman Hindi keywords: khana, kursi, mehmaan, sajawat,
  baraat). Unclear items become General.
- **Status** — reads the wording: "ho gaya" → Done,
  "chahiye" → Pending, otherwise To do.

Rule-based NLP. No LLM, no external model, no API call, no paid
service, no keys. **It never invents prices or figures** — quantities
come only from numbers actually written in a message, and there is
no price column at all.

## Slide 5 — Grounded in real event work

Not a toy dataset. The sample chat uses the real companies Ankur
has worked with: The Promising Knot, Karan Decorators, Majestic
Event, Vibrant Celebration, Evvara, WNR, The Event Troops,
The Dream Weaviers — 50+ weddings over 3 years.

The parser works the same way on any real chat export.

## Slide 6 — Proof it works

- Sample chat: 19 messages → 19 rows, all 5 categories, all 8 companies.
- Tests: **13/13 passing** (pytest, verified 28 Nov 2026) — time,
  quantity and vendor extraction, Hinglish categories, status
  detection, full sample chat, and an Excel round-trip
  (write → read back → same rows).
- Two ways to use it: Flask web UI (paste → preview → download .xlsx)
  and CLI (`python cli.py sample_chat.txt`).
- Stack: Python 3.12, Flask + openpyxl only. Plain HTML/CSS/JS,
  no frameworks.

## Slide 7 — Why this wins / what's next

- Solves a real, daily pain for event coordinators — the sheet the
  whole team actually runs the show from.
- Works in the language vendors really write in (Hinglish).
- Free to run, no accounts, no API bills — a coordinator can use it
  on show day with nothing to set up.
- Next: multi-day events, vendor-wise summary view, and direct
  share to the team.

**Thank you — Ankur Mishra, solo, Homingo Hack Days 2026.**
Demo video + live code in the public repo (link on the dashboard).
