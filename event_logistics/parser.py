"""Parse WhatsApp-style chat text into structured event-logistics rows.

Input: pasted WhatsApp chat text (or a .txt chat export) in Hinglish,
Hindi (Roman script) or English.
Output: a list of row dicts with the columns used by the logistics sheet:

    date, time, vendor, category, item, quantity, location, status,
    contact, source

Rules the parser follows:
- It never invents prices or figures. Quantities come only from numbers
  actually written in a message.
- Vendor names come only from the message text or the sender name, matched
  against the real companies Ankur works with (or the sender's own name).
- Category comes from keyword matching (English + Roman Hindi).
- Status is a best-effort read of the message wording ("ho gaya" -> Done,
  "chahiye" -> Pending); anything unclear is "To do".
"""

from __future__ import annotations

import re
from datetime import datetime

# Real companies Ankur has worked with on events. Never invent others.
KNOWN_VENDORS = [
    "The Promising Knot",
    "Karan Decorators",
    "Majestic Event",
    "Vibrant Celebration",
    "Evvara",
    "WNR",
    "The Event Troops",
    "The Dream Weaviers",
]

# Category -> keywords (lowercase). English + Roman Hindi + a few Devanagari.
CATEGORY_KEYWORDS = {
    "Decor": [
        "decor", "decoration", "sajawat", "sajaawat", "flowers", "phool",
        "mandap", "backdrop", "lighting", "lights", "draping",
        "entry gate", "toran", "rangoli", "centrepiece",
        "centerpiece", "फूल", "सजावट",
    ],
    "F&B": [
        "food", "khana", "catering", "menu", "buffet", "snacks", "snack",
        "drinks", "drink", "juice", "sweets", "mithai", "dinner", "lunch",
        "breakfast", "chaat", "paneer", "dal", "rice", "roti", "dessert",
        "cake", "mocktail", "tea", "coffee", "chai", "water bottle",
        "plates", "cutlery", "खाना",
    ],
    "Logistics": [
        "chair", "kursi", "table", "transport", "truck", "gadi", "gaadi",
        "vehicle", "generator", "tent", "shamiana", "delivery", "load",
        "unloading", "parking", "security", "guard", "tenthouse",
        "fan", "cooler", "ac ", "power", "cable", "extension",
        "runner", "runners", "staff", "reporting",
        "बैठक",
    ],
    "Show Flow": [
        "show flow", "schedule", "baraat", "barat", "varmala", "phere",
        "pheras", "sangeet", "performance", "anchor", "sound", "dj ",
        "rehearsal", "walkthrough", "entry", "welcome", "ceremony",
        "haldi", "mehndi", "reception",
    ],
    "Hospitality": [
        "guest", "mehmaan", "mehman", "rooms", "room", "hotel", "stay",
        "check-in", "checkin", "pickup", "pick up", "drop", "airport",
        "gifts", "gift", "hampers", "hamper", "return gift",
        "welcome drink", "towel",
    ],
}

LOCATION_KEYWORDS = [
    "hall", "lawn", "garden", "stage area", "entrance", "main gate",
    "mandap area", "kitchen", "parking", "poolside", "terrace",
    "banquet", "venue", "farmhouse", "resort", "lobby", "green room",
    "dining area", "bar counter", "stage", "mandap",
]

DONE_WORDS = [
    "ho gaya", "ho gaya hai", "ho gya", "done", "confirmed", "confirm ho gaya",
    "booked", "ready hai", "ready ho gaya", "mil gaya", "aa gaya", "set hai",
    "complete", "bhej diya", "delivered", "paid", "ok done", "sorted",
]
PENDING_WORDS = [
    "chahiye", "karna hai", "pending", "baki", "baaki", "kab tak", "need",
    "please", "kar do", "bhejo", "confirm karo", "arrange", "book karo",
    "nahi aaya", "nahi hua", "missing", "unpaid", "incomplete",
]

# Quantity units the parser recognises (number + unit).
QUANTITY_UNITS = [
    "chairs", "chair", "kursi", "kursiyan", "tables", "table",
    "guests", "guest", "mehmaan", "mehman", "people", "persons",
    "plates", "plate", "boxes", "box", "packets", "packet",
    "kg", "kgs", "litre", "litres", "liter", "liters", "bottles", "bottle",
    "flowers", "flower", "lights", "light", "fans", "fan", "coolers",
    "rooms", "room", "sofas", "sofa", "stages", "pieces", "piece",
    "cartons", "carton", "dozen", "tents", "tent",
    "vehicles", "vehicle", "trucks", "truck", "generators", "generator",
    "hampers", "hamper", "gifts", "gift", "staff", "runners", "runner",
    "volunteers", "volunteer", "cameras", "camera", "speakers", "speaker",
    "mics", "mic", "banners", "banner",
]

PHONE_RE = re.compile(r"(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}")

# WhatsApp export line, two common shapes:
#   Android: 28/11/2026, 10:23 - Name: text
#   iOS:     [28/11/2026, 10:23:15] Name: text
TS_RE = re.compile(
    r"^\[?(?P<date>\d{1,2}/\d{1,2}/\d{2,4}),?\s+"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?\s*(?:[APap][Mm])?)\]?\s*"
    r"(?:[-–]\s*)?(?P<rest>.*)$"
)

# A pasted line that starts with "Name: " is a new message, not a
# continuation of the previous one.
SENDER_LINE_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{0,30}: ")

# Vendors also write the hour as a Hindi word: "saat baje shaam ko"
# is 19:00, "nau baje raat ko" is 21:00. Digit-only patterns read
# no time at all from those messages, so the row lost its time.
HINDI_HOURS = {
    "ek": 1, "do": 2, "teen": 3, "chaar": 4, "char": 4,
    "paanch": 5, "panch": 5, "chhah": 6, "chheh": 6, "chhe": 6,
    "saat": 7, "aath": 8, "nau": 9, "dus": 10,
    "gyarah": 11, "barah": 12,
}
_HOUR_WORD = "|".join(sorted(HINDI_HOURS, key=len, reverse=True))
_QUAL = r"(subah|morning|shaam|sham|evening|dopahar|afternoon|raat|night)"

TIME_PATTERNS = [
    # Time ranges: "khana 7 se 9 baje tak chalega" starts at 7, but
    # only the end hour carried "baje", so the sheet read 09:00 and
    # the setup row landed two hours late. The row time is the start
    # of the range; a qualifier before or after covers the whole range.
    (re.compile(
        r"\b" + _QUAL + r"\s+(?:ko\s+)?(\d{1,2})(?:[:.](\d{2}))?\s+se\s+"
        r"\d{1,2}(?:[:.]\d{2})?\s*(?:baje)?\b"),
     lambda qual, h, m: _qualified(qual, h, m)),
    (re.compile(
        r"\b(\d{1,2})(?:[:.](\d{2}))?\s+se\s+\d{1,2}(?:[:.]\d{2})?\s*baje"
        r"(?:\s+" + _QUAL + r"(?:\s+ko)?)?\b"),
     lambda h, m, qual: _qualified(qual, h, m) if qual else _clock(h, m or "00", None)),
    (re.compile(
        r"\b(\d{1,2})[:.](\d{2})\s+se\s+\d{1,2}[:.]\d{2}\s+"
        + _QUAL + r"(?:\s+ko)?\b"),
     lambda h, m, qual: _qualified(qual, h, m)),
    (re.compile(
        r"\b(" + _HOUR_WORD + r")\s+se\s+(?:" + _HOUR_WORD + r")\s*baje"
        r"(?:\s+" + _QUAL + r"(?:\s+ko)?)?\b"),
     lambda word, qual: _qualified(qual, HINDI_HOURS[word]) if qual
     else _clock(HINDI_HOURS[word], "00", None)),
    (re.compile(
        r"\b(saadhe|sade|sava|paune)\s+(" + _HOUR_WORD + r")(?:\s*baje)?\s+"
        + _QUAL + r"(?:\s+ko)?\b"),
     lambda frac, word, qual: _fractional(qual, frac, HINDI_HOURS[word])),
    (re.compile(
        r"\b" + _QUAL + r"\s+(?:ko\s+)?(saadhe|sade|sava|paune)\s+("
        + _HOUR_WORD + r")(?:\s*baje)?\b"),
     lambda qual, frac, word: _fractional(qual, frac, HINDI_HOURS[word])),
    (re.compile(
        r"\b(" + _HOUR_WORD + r")\s*baje\s+" + _QUAL + r"(?:\s+ko)?\b"),
     lambda word, qual: _qualified(qual, HINDI_HOURS[word])),
    (re.compile(
        r"\b" + _QUAL + r"\s+(?:ko\s+)?(" + _HOUR_WORD + r")(?:\s*baje)?\b"),
     lambda qual, word: _qualified(qual, HINDI_HOURS[word])),
    (re.compile(r"\b(saadhe|sade|sava|paune)\s+(" + _HOUR_WORD + r")(?:\s*baje)?\b"),
     lambda frac, word: _fractional(None, frac, HINDI_HOURS[word])),
    (re.compile(r"\b(" + _HOUR_WORD + r")\s*baje\b"),
     lambda word: _clock(HINDI_HOURS[word], "00", None)),
    # Qualifier AFTER the time: "7 baje shaam ko", "11 baje raat ko",
    # "saadhe 7 baje shaam ko", "7:30 shaam ko". Vendors write it both
    # ways; without these the bare rules read 07:00 / 11:00 / 07:30,
    # so an evening varmala landed in the morning sheet.
    (re.compile(
        r"\b(saadhe|sade|sava|paune)\s+(\d{1,2})(?:\s*baje)?\s+"
        r"(subah|morning|shaam|sham|evening|dopahar|afternoon|raat|night)"
        r"(?:\s+ko)?\b"),
     lambda frac, h, qual: _fractional(qual, frac, h)),
    (re.compile(
        r"\b(\d{1,2})(?:[:.](\d{2}))?\s*baje\s+"
        r"(subah|morning|shaam|sham|evening|dopahar|afternoon|raat|night)"
        r"(?:\s+ko)?\b"),
     lambda h, m, qual: _qualified(qual, h, m)),
    (re.compile(
        r"\b(\d{1,2})[:.](\d{2})\s+"
        r"(subah|morning|shaam|sham|evening|dopahar|afternoon|raat|night)"
        r"(?:\s+ko)?\b"),
     lambda h, m, qual: _qualified(qual, h, m)),
    # saadhe 7 baje (7:30) / sava 7 (7:15) / paune 8 (7:45), with an
    # optional qualifier: "shaam saadhe 6 baje" is 18:30. Without this
    # the bare-baje rule read "saadhe 7 baje" as 07:00 and "paune 8
    # baje" as 08:00, and "subah saadhe 9" matched nothing at all.
    (re.compile(
        r"\b(?:(subah|morning|shaam|sham|evening|dopahar|afternoon|raat|night)"
        r"\s+(?:ko\s+)?)?(saadhe|sade|sava|paune)\s+(\d{1,2})(?:\s*baje)?\b"),
     lambda qual, frac, h: _fractional(qual, frac, h)),
    # dedh baje is 1:30, dhai baje is 2:30: the two hours Hinglish
    # never writes as a number. Bare event-chat hours mean PM.
    (re.compile(r"\b(dedh|dhai)\s+baje\b"),
     lambda word: "13:30" if word == "dedh" else "14:30"),
    # 6:30 PM / 18:30 / 10:30
    (re.compile(r"\b(\d{1,2}):(\d{2})\s*([APap][Mm])?\b"),
     lambda h, m, ap: _clock(h, m, ap)),
    # 7.30 baje / 4.30 PM: vendors write the dot form often. Without
    # this, the bare-baje pattern below read the minutes as the hour
    # ("7.30 baje" became 30:00). Baje or AM/PM is required so a
    # decimal quantity like "2.50 kg" is never read as a time.
    (re.compile(r"\b(\d{1,2})\.(\d{2})\s*(?:baje\b|([APap][Mm])\b)"),
     lambda h, m, ap: _clock(h, m, ap)),
    # 10 baje / subah 9 / shaam 6 baje / shaam ko 7 baje: the "ko" form
    # is how vendors actually write it; without it "shaam ko 7 baje"
    # fell through to bare-baje and read 07:00, not 19:00.
    (re.compile(r"\b(?:subah|morning)\s+(?:ko\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(?:baje)?\b"),
     lambda h, m=None: f"{int(h):02d}:{m or '00'}"),
    (re.compile(r"\b(?:shaam|sham|evening)\s+(?:ko\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(?:baje)?\b"),
     lambda h, m=None: f"{(int(h) % 12) + 12:02d}:{m or '00'}"),
    (re.compile(r"\b(?:dopahar|afternoon)\s+(?:ko\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(?:baje)?\b"),
     lambda h, m=None: f"{(int(h) % 12) + 12:02d}:{m or '00'}"),
    (re.compile(r"\b(?:raat|night)\s+(?:ko\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(?:baje)?\b"),
     lambda h, m=None: _raat(h, m)),
    (re.compile(r"\b(\d{1,2})\s*baje\b"), lambda h: _clock(h, "00", None)),
    # 2 pm / 6 pm
    (re.compile(r"\b(\d{1,2})\s*([APap][Mm])\b"),
     lambda h, ap: _clock(h, "00", ap)),
]


def _qualified(qualifier, hour, minute=None):
    """Apply a subah/shaam/dopahar/raat qualifier to an hour, wherever
    the qualifier sits in the message."""
    hour = int(hour)
    qualifier = (qualifier or "").lower()
    if qualifier in ("subah", "morning"):
        return f"{hour % 12:02d}:{minute or '00'}"
    if qualifier in ("raat", "night"):
        return _raat(hour, minute)
    return f"{(hour % 12) + 12:02d}:{minute or '00'}"


def _fractional(qualifier, fraction, hour):
    """Hinglish fractional hours: saadhe 7 = 7:30, sava 7 = 7:15,
    paune 8 = 7:45 (a quarter to 8, so the hour drops by one).
    The qualifier sets AM/PM the same way the plain patterns do;
    with no qualifier the bare event-chat heuristic applies."""
    hour = int(hour)
    if fraction == "paune":
        hour -= 1
        minute = 45
    elif fraction == "sava":
        minute = 15
    else:  # saadhe / sade
        minute = 30
    qualifier = (qualifier or "").lower()
    if qualifier in ("subah", "morning"):
        hour %= 12
    elif qualifier in ("shaam", "sham", "evening", "dopahar", "afternoon"):
        hour = (hour % 12) + 12
    elif qualifier in ("raat", "night"):
        return _raat(hour % 12 if hour % 12 else 12, f"{minute:02d}")
    elif 1 <= hour <= 6:
        hour += 12
    return f"{hour % 24:02d}:{minute:02d}"


def _raat(hour, minute=None):
    """'raat 11' is 23:00, but 'raat 12' is midnight (00:00) and
    'raat 1' is 01:00, not 13:00. Hours 7-11 are evening (+12);
    12 wraps to 0 and 1-6 stay as written."""
    hour = int(hour)
    if hour == 12:
        hour = 0
    elif 7 <= hour <= 11:
        hour += 12
    return f"{hour:02d}:{minute or '00'}"


def _clock(hour, minute, ampm):
    hour = int(hour)
    minute = int(minute)
    if ampm:
        ampm = ampm.lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
    elif 1 <= hour <= 6:
        # Bare early-hour times in event chats almost always mean PM
        # ("4 baje" at a wedding is 4 PM, not 4 AM). Documented heuristic.
        hour += 12
    return f"{hour:02d}:{minute:02d}"


def _extract_time(text):
    """Find the first time mentioned in the text, as HH:MM, or ''.

    "First" means earliest in the message, not first pattern in
    TIME_PATTERNS: in "baraat 6 PM, varmala 7:30 PM" the row time is
    18:00, even though the HH:MM pattern is checked before the PM one.
    Pattern order only breaks ties, and a qualified match ("shaam 7
    baje") starts before the bare "7 baje" inside it, so it still wins.
    """
    best = None  # (start, pattern index, value)
    for index, (pattern, fn) in enumerate(TIME_PATTERNS):
        m = pattern.search(text)
        if not m:
            continue
        try:
            value = fn(*m.groups())
        except (ValueError, TypeError):
            continue
        candidate = (m.start(), index, value)
        if best is None or candidate[:2] < best[:2]:
            best = candidate
    return best[2] if best else ""


def _extract_quantities(text):
    """Find (number, unit) pairs in the text; join as '150 chairs; 20 tables'.

    Both orders occur in Hinglish chats: '150 chairs' and 'chairs 150'.
    Number-first matches win when the two overlap ('flowers 200 pieces'
    is '200 pieces', not '200 flowers').
    """
    units = "|".join(re.escape(u) for u in QUANTITY_UNITS)
    # Decimals count whole: "2.5 kg" is 2.5, not the "5 kg" a plain
    # integer pattern finds after the dot.
    number = r"\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?"
    num_first = re.compile(
        r"(?<![\d.,])(" + number + r")\s*(?:" + units + r")\b", re.IGNORECASE
    )
    unit_first = re.compile(
        r"\b(" + units + r")\s+(" + number + r")\b", re.IGNORECASE
    )
    found = []
    taken_spans = []
    for m in num_first.finditer(text):
        number = m.group(1).replace(",", "")
        unit = m.group(0)[len(m.group(1)):].strip().lower()
        found.append((m.start(), f"{number} {unit}"))
        taken_spans.append(m.span())
    for m in unit_first.finditer(text):
        span = m.span()
        if any(s <= span[0] < e or s < span[1] <= e for s, e in taken_spans):
            continue
        number = m.group(2).replace(",", "")
        found.append((m.start(), f"{number} {m.group(1).lower()}"))
        taken_spans.append(span)
    found.sort()
    return "; ".join(item for _, item in found)


def _extract_vendor(text, sender):
    """Vendor = a real company named in the text, else the sender if it is
    a known company, else the sender's name (the person coordinating)."""
    lowered = text.lower()
    for vendor in KNOWN_VENDORS:
        if vendor.lower() in lowered:
            return vendor
    if sender:
        for vendor in KNOWN_VENDORS:
            if vendor.lower() in sender.lower():
                return vendor
    return sender or ""


def _keyword_hit(keyword, lowered):
    """Whole-word match for ASCII keywords, substring for the rest.

    Plain substring matching read "chai" (tea) inside "chahiye"
    (needed), so "50 chairs chahiye" landed in F&B, not Logistics.
    """
    kw = keyword.strip().lower()
    if kw.isascii():
        return re.search(r"\b" + re.escape(kw) + r"s?\b", lowered) is not None
    return kw in lowered


def _extract_category(text):
    lowered = text.lower()
    best, best_hits = "General", 0
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if _keyword_hit(kw, lowered))
        if hits > best_hits:
            best, best_hits = category, hits
    return best


def _extract_location(text):
    lowered = text.lower()
    for loc in LOCATION_KEYWORDS:
        if loc in lowered:
            return loc.title()
    return ""


# A done word with a negation next to it means the opposite:
# "payment paid nahi hua" (not paid yet), "stage ready nahi hai"
# (not ready), "decor not done". Hinglish puts "nahi" after the verb,
# English puts "not" before it, so both shapes are checked first.
NEGATED_DONE_RE = re.compile(
    r"\b(?:paid|done|ready|confirmed|confirm|booked|complete|delivered|"
    r"sorted|ho gaya|ho gya|aa gaya|mil gaya|bhej diya)\b[^.]{0,12}\bnahi\b"
    r"|\bnot\s+(?:done|ready|paid|confirmed|booked|complete|delivered)\b"
    r"|\b(?:ready|confirm|booked|paid|done)\s+nahi\b"
)


def _extract_status(text):
    lowered = text.lower()
    if NEGATED_DONE_RE.search(lowered):
        return "Pending"
    # Whole words only: "unpaid" contains "paid" and "incomplete"
    # contains "complete", so substring matching filed both as Done.
    # The prefix is the meaning, not noise, so those two win first.
    if re.search(r"\b(?:unpaid|incomplete)\b", lowered):
        return "Pending"
    for word in DONE_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", lowered):
            return "Done"
    for word in PENDING_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", lowered):
            return "Pending"
    return "To do"


def _extract_contact(text):
    m = PHONE_RE.search(text)
    return m.group(0) if m else ""


def _clean_item(text):
    cleaned = " ".join(text.split())
    return cleaned[:200]


def split_messages(chat_text):
    """Split chat text into messages: (date, time, sender, text).

    Handles WhatsApp export lines with timestamps; continuation lines join
    the previous message. Lines without any timestamp are treated as their
    own messages, with an optional 'Name: text' sender split.
    """
    messages = []
    for raw_line in chat_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = TS_RE.match(line)
        if m:
            date_raw = m.group("date")
            try:
                date = datetime.strptime(date_raw, "%d/%m/%Y").date().isoformat()
            except ValueError:
                try:
                    date = datetime.strptime(date_raw, "%d/%m/%y").date().isoformat()
                except ValueError:
                    date = date_raw
            rest = m.group("rest")
            if ": " in rest:
                sender, text = rest.split(": ", 1)
            else:
                sender, text = "", rest
            messages.append(
                {"date": date, "time": m.group("time"), "sender": sender.strip(),
                 "text": text.strip()}
            )
        elif messages and not SENDER_LINE_RE.match(line):
            # Continuation of the previous message.
            messages[-1]["text"] += " " + line
        else:
            if ": " in line:
                sender, text = line.split(": ", 1)
            else:
                sender, text = "", line
            messages.append(
                {"date": "", "time": "", "sender": sender.strip(),
                 "text": text.strip()}
            )
    return messages


def _normalise_export_time(raw):
    """Normalise a WhatsApp export timestamp time to 24-hour HH:MM.

    Handles "14:30:15" (24-hour, seconds dropped), "2:30:15 PM" and
    "7:45 PM" (12-hour). A bare time with no AM/PM is already 24-hour
    in an export, so the message-text PM heuristic must not apply.
    """
    m = re.match(r"\s*(\d{1,2}):(\d{2})(?::\d{2})?\s*([APap][Mm])?\s*$", raw or "")
    if not m:
        return raw or ""
    hour, minute, ampm = int(m.group(1)), int(m.group(2)), m.group(3)
    if ampm:
        if ampm.lower() == "pm" and hour < 12:
            hour += 12
        elif ampm.lower() == "am" and hour == 12:
            hour = 0
    return f"{hour:02d}:{minute:02d}"


def parse_message(msg):
    """Turn one split message into a logistics row dict."""
    text = msg["text"]
    time = _extract_time(text) or _normalise_export_time(msg.get("time", ""))
    return {
        "date": msg.get("date", ""),
        "time": time,
        "vendor": _extract_vendor(text, msg.get("sender", "")),
        "category": _extract_category(text),
        "item": _clean_item(text),
        "quantity": _extract_quantities(text),
        "location": _extract_location(text),
        "status": _extract_status(text),
        "contact": _extract_contact(text),
        "source": _clean_item(text),
    }


def parse_chat(chat_text):
    """Parse full chat text into a list of logistics row dicts.

    Skips system lines (e.g. 'Messages are end-to-end encrypted') and
    messages with no usable text.
    """
    rows = []
    for msg in split_messages(chat_text):
        text = msg["text"].strip()
        if not text:
            continue
        lowered = text.lower()
        if any(skip in lowered for skip in (
            "end-to-end encrypted",
            "messages and calls are end-to-end",
            "created this group",
            "changed the group",
        )):
            continue
        # "X added Y" / "X removed Y" are WhatsApp system lines, but a
        # vendor can also write "added 50 chairs hall me". Only treat
        # added/removed as system noise when there is no sender and no
        # quantity, so real logistics updates are never dropped.
        if ("added " in lowered or "removed " in lowered) and not (
            msg.get("sender", "").strip() or _extract_quantities(text)
        ):
            continue
        rows.append(parse_message(msg))
    return rows
