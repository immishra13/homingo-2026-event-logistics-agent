# Homingo Hack Days 2026 — Demo video script (Event Logistics Agent)

Prepared 3 Dec 2026 for the submission step "short demo video (YouTube / Loom / Drive link)".
Repo: `homingo-2026-event-logistics-agent` (still to be created by Ankur — empty PUBLIC repo,
then push this folder). Submission window 4–6 Dec 2026, closes Sun 6 Dec 23:59 IST.
A first version can be submitted as soon as the repo exists and edited until the deadline.

Target length: 60–75 seconds, screen recording + short voiceover in simple English.
No faces, no prices, no invented figures — only the sample chat and the real output.

## Shots

1. (0–8s) Browser on the web UI. Voiceover: "Event vendors send WhatsApp
   messages. This turns them into an Excel logistics sheet."
2. (8–20s) Click "Load sample chat" — the Mehta wedding sample chat appears.
   Voiceover: "Paste any WhatsApp chat export, in Hinglish, Hindi or English."
3. (20–35s) Click "Parse chat" — the preview table appears (19 rows).
   Voiceover: "It pulls out date, time, vendor, item, quantity, location and status."
4. (35–50s) Click "Download .xlsx", open the file — show the sheet with
   header, freeze panes, filters; point at one Decor row and one F&B row.
   Voiceover: "One click, and you get a clean Excel sheet the whole team can use."
5. (50–65s) Terminal: `python -m pytest -q` — 13/13 passing (last verified 28 Nov 2026).
   Voiceover: "Rule-based NLP — no LLM, no API key, no paid service. 13 out of 13 tests pass."
6. (65–75s) README on screen, closing line on screen: "Built solo by Ankur Mishra —
   50+ weddings, 3 years of real event work." End.

## Submission checklist (from Homingo mail, 3 Dec 17:15 IST)

1. Public GitHub repo — BLOCKER: Ankur creates empty PUBLIC repo
   `homingo-2026-event-logistics-agent` (no README ticked, or push conflicts).
2. README — DONE: what it does, install & run, AI tools used (rule-based NLP, no LLM/API).
3. Demo video link (this script) — TO DO: record, upload to YouTube/Loom/Drive.
4. Dashboard https://hackathon.homingo.co.in/me — open, check track/team.
5. "Submit project" form — submit a first version early, edit until 6 Dec 23:59 IST.
6. Verify every link works.

## Open question at submission

Registered under the Agents track (Pass ID HK26-6D237F, solo); this idea fits the
Automation track — confirm the track choice on the submission form.
