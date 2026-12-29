"""Unit tests for the chat parser and the Excel round-trip."""

from pathlib import Path

from openpyxl import load_workbook

from event_logistics import parse_chat, write_xlsx
from event_logistics.parser import (
    _extract_category,
    _extract_quantities,
    _extract_status,
    _extract_time,
    _extract_vendor,
    split_messages,
)

SAMPLE = Path(__file__).parent.parent / "sample_chat.txt"


def test_split_whatsapp_export():
    text = (
        "[02/12/2026, 10:15:23] Ankur: hello\n"
        "[02/12/2026, 10:16:00] Karan: ok done\n"
        "continued line joins the previous message\n"
    )
    msgs = split_messages(text)
    assert len(msgs) == 2
    assert msgs[0]["sender"] == "Ankur"
    assert msgs[0]["date"] == "2026-12-02"
    assert msgs[1]["text"] == "ok done continued line joins the previous message"


def test_split_plain_lines_without_timestamps():
    msgs = split_messages("Ankur: chairs 150 chahiye\nKaran: ho gaya")
    assert len(msgs) == 2
    assert msgs[0]["sender"] == "Ankur"


def test_time_baje():
    assert _extract_time("decor 4 baje tak ready chahiye") == "16:00"
    assert _extract_time("khana shaam 7 baje serve hoga") == "19:00"
    assert _extract_time("subah 9 baje reporting") == "09:00"
    assert _extract_time("dopahar 12 baje tak") == "12:00"


def test_time_pm_formats():
    assert _extract_time("sound check 4:30 PM") == "16:30"
    assert _extract_time("dinner 7 PM lawn side") == "19:00"
    assert _extract_time("meeting 10:30") == "10:30"


def test_time_first_mentioned_wins():
    """With two times in one message, the earliest mention is the row
    time, whatever format each is written in."""
    assert _extract_time("baraat 6 PM, varmala 7:30 PM") == "18:00"
    assert _extract_time("baraat 6 baje, varmala 7:30 PM") == "18:00"
    assert _extract_time("sound check 4:30 PM, dinner 7 PM") == "16:30"
    # A qualifier still beats the bare time inside it.
    assert _extract_time("khana shaam 7 baje serve hoga") == "19:00"
    assert _extract_time("subah 9 baje reporting") == "09:00"


def test_quantity_extraction():
    assert _extract_quantities("chairs 150 aur tables 20 chahiye") == "150 chairs; 20 tables"
    assert _extract_quantities("dinner 200 guests ka hai, paneer 50 kg") == "200 guests; 50 kg"
    assert _extract_quantities("flowers 200 pieces") == "200 pieces"
    assert _extract_quantities("koi number nahi hai") == ""


def test_vendor_known_company_in_text():
    row = parse_chat("Ankur: Karan Decorators — stage ka decor ready karo")[0]
    assert row["vendor"] == "Karan Decorators"


def test_vendor_sender_is_company():
    msgs = split_messages("[02/12/2026, 10:18:40] Karan Decorators: ho gaya sir")
    row = parse_chat("[02/12/2026, 10:18:40] Karan Decorators: ho gaya sir")[0]
    assert row["vendor"] == "Karan Decorators"
    assert msgs[0]["sender"] == "Karan Decorators"


def test_category_hinglish():
    assert _extract_category("khana 7 baje serve hoga, paneer 50 kg") == "F&B"
    assert _extract_category("kursi 150 chahiye hall me") == "Logistics"
    assert _extract_category("stage aur mandap ka decor, flowers 200") == "Decor"
    assert _extract_category("baraat entry 6 baje, varmala 7 baje") == "Show Flow"
    assert _extract_category("guest rooms 10 book karo, airport pickup") == "Hospitality"


def test_status_detection():
    assert _extract_status("ho gaya sir, stage setup complete") == "Done"
    assert _extract_status("chairs 150 chahiye, arrange kar do") == "Pending"
    assert _extract_status("200 hampers kab tak milenge?") == "Pending"
    assert _extract_status("photography team 6 PM entry") == "To do"


def test_contact_extraction():
    row = parse_chat("Ankur: 6 runners chahiye, contact 9812345670")[0]
    assert row["contact"] == "9812345670"


def test_no_prices_invented():
    """The parser never outputs a price — rows carry no price column and
    no currency symbols."""
    rows = parse_chat(SAMPLE.read_text(encoding="utf-8"))
    assert rows
    for row in rows:
        assert "price" not in row
        assert "₹" not in row["item"]


def test_sample_chat_end_to_end():
    rows = parse_chat(SAMPLE.read_text(encoding="utf-8"))
    assert len(rows) == 19
    vendors = {row["vendor"] for row in rows}
    for company in ("Karan Decorators", "Vibrant Celebration", "Majestic Event",
                    "The Promising Knot", "Evvara", "WNR", "The Event Troops",
                    "The Dream Weaviers"):
        assert company in vendors
    categories = {row["category"] for row in rows}
    assert {"Decor", "F&B", "Logistics", "Show Flow", "Hospitality"} <= categories
    # A row with a real quantity and a real time.
    dinner = [r for r in rows if "200 guests" in r["quantity"]]
    assert dinner and dinner[0]["time"] == "19:00"
    done_rows = [r for r in rows if r["status"] == "Done"]
    assert len(done_rows) >= 3
    # No false-positive quantities (e.g. "DJ set 5 PM" is not "5 set").
    assert all("set" not in r["quantity"] for r in rows)
    # Runners are logistics, not decor.
    runners = [r for r in rows if "runners" in r["item"]][0]
    assert runners["category"] == "Logistics"


def test_export_timestamp_time_normalised():
    """When the message text has no time, the row time comes from the
    export timestamp and must be 24-hour HH:MM — PM/AM and seconds in
    the timestamp must not leak through raw."""
    cases = [
        ("[02/12/2026, 2:30:15 PM] Ankur: chairs lagao", "14:30"),
        ("[02/12/2026, 12:05:00 AM] Ankur: chairs lagao", "00:05"),
        ("02/12/2026, 7:45 PM - Ankur: chairs lagao", "19:45"),
        ("[02/12/2026, 14:30:15] Ankur: chairs lagao", "14:30"),
        ("[02/12/2026, 2:30:15] Ankur: chairs lagao", "02:30"),
    ]
    for line, expected in cases:
        assert parse_chat(line)[0]["time"] == expected, line


def test_excel_roundtrip(tmp_path):
    rows = parse_chat(SAMPLE.read_text(encoding="utf-8"))
    out = tmp_path / "sheet.xlsx"
    write_xlsx(rows, str(out))
    wb = load_workbook(out)
    ws = wb["Logistics Sheet"]
    headers = [cell.value for cell in ws[1]]
    assert headers == ["Date", "Time", "Vendor", "Category", "Item / Task",
                       "Quantity", "Location / Venue Area", "Status",
                       "Contact", "Source Message"]
    assert ws.max_row == len(rows) + 1
    # Spot-check one data row: the dinner row keeps its quantity and time.
    dinner = [r for r in ws.iter_rows(min_row=2, values_only=True)
              if r[5] and "200 guests" in str(r[5])]
    assert dinner and dinner[0][1] == "19:00"


def test_added_removed_vendor_updates_kept_system_lines_skipped():
    text = (
        "[17/12/2026, 09:00:00] Ankur added Ravi\n"
        "[17/12/2026, 09:01:00] Sharma Tent: added 50 chairs hall me\n"
        "[17/12/2026, 09:02:00] Sharma Tent: removed 10 tables stage se\n"
        "[17/12/2026, 09:03:00] Ankur removed Ravi\n"
    )
    rows = parse_chat(text)
    assert len(rows) == 2
    assert rows[0]["quantity"] == "50 chairs"
    assert rows[1]["quantity"] == "10 tables"


def test_qualified_time_keeps_minutes():
    """'shaam 7:30 baje' is 19:30, not 19:00: the qualified pattern
    starts before the bare clock time inside it, so it must carry
    the minutes itself instead of dropping them."""
    assert _extract_time("khana shaam 7:30 baje serve hoga") == "19:30"
    assert _extract_time("subah 9:30 baje reporting") == "09:30"
    assert _extract_time("dopahar 2:15 baje lunch") == "14:15"
    assert _extract_time("raat 11:45 baje generator band") == "23:45"
    assert _extract_time("khana shaam 7 baje serve hoga") == "19:00"


def test_raat_midnight_and_early_hours():
    """'raat 12 baje' is midnight, not noon; 'raat 1' is 01:00."""
    assert _extract_time("baraat raat 12 baje niklegi") == "00:00"
    assert _extract_time("sound check raat 12:30 baje") == "00:30"
    assert _extract_time("wrap up raat 1 baje") == "01:00"
    assert _extract_time("khana raat 11 baje") == "23:00"
    assert _extract_time("generator raat 8 baje on") == "20:00"


def test_decimal_quantities_kept_whole():
    """'2.5 kg' is 2.5 kg, not 5 kg: the integer pattern used to match
    only the digits after the dot."""
    assert _extract_quantities("2.5 kg paneer chahiye") == "2.5 kg"
    assert _extract_quantities("10.5 litre juice") == "10.5 litre"
    assert _extract_quantities("150 chairs, 1,500 guests") == "150 chairs; 1500 guests"


def test_chahiye_is_not_chai():
    """'chahiye' (needed) contains 'chai' (tea): substring matching put
    chair requests in F&B. Keywords now match whole words only."""
    assert _extract_category("50 chairs hall me chahiye") == "Logistics"
    assert _extract_category("chai chahiye guests ke liye") == "F&B"
    assert _extract_category("generator chahiye parking me") == "Logistics"


def test_negated_done_is_pending_not_done():
    """A negation flips a done word: 'paid nahi hua' is unpaid, and
    'ready nahi hai' is not ready. Plain substring matching marked
    both Done (or missed them), so the sheet lied about the work."""
    assert _extract_status("payment paid nahi hua") == "Pending"
    assert _extract_status("stage ready nahi hai") == "Pending"
    assert _extract_status("decor not done yet") == "Pending"
    assert _extract_status("payment paid ho gaya") == "Done"
    assert _extract_status("stage ready hai") == "Done"


def test_unpaid_and_incomplete_are_pending_not_done():
    """'unpaid' contains 'paid' and 'incomplete' contains 'complete':
    substring matching filed both as Done, the exact opposite."""
    assert _extract_status("vendor payment unpaid hai") == "Pending"
    assert _extract_status("decor incomplete hai") == "Pending"
    assert _extract_status("payment paid ho gaya") == "Done"
    assert _extract_status("kaam complete hai") == "Done"


def test_dot_times_are_times_not_minutes_as_hour():
    """Vendors write "7.30 baje" with a dot. The bare-baje pattern
    used to read the minutes as the hour: 30:00, an hour that does
    not exist, and "shaam 7.30" dropped the minutes to 19:00."""
    assert _extract_time("baraat 4.30 baje niklegi") == "16:30"
    assert _extract_time("sound check 4.30 PM") == "16:30"
    assert _extract_time("khana shaam 7.30 baje serve hoga") == "19:30"
    assert _extract_time("subah 9.30 baje reporting") == "09:30"
    # A decimal quantity is not a time.
    assert _extract_time("2.50 kg paneer chahiye") == ""


def test_qualified_ko_times_keep_their_qualifier():
    """Vendors write "shaam ko 7 baje", with "ko" between the qualifier
    and the hour. The qualifier patterns did not allow it, so the bare
    "7 baje" rule won and evening times landed in the morning."""
    assert _extract_time("baraat shaam ko 7 baje niklegi") == "19:00"
    assert _extract_time("sound raat ko 9 baje band hoga") == "21:00"
    assert _extract_time("reporting subah ko 9 baje hai") == "09:00"
    assert _extract_time("lunch dopahar ko 2 baje serve hoga") == "14:00"
    assert _extract_time("khana shaam ko 7.30 baje serve hoga") == "19:30"


def test_fractional_hinglish_times():
    """Vendors write "saadhe 7 baje" for 7:30, "sava 7" for 7:15 and
    "paune 8" for 7:45. The bare-baje rule read them as 07:00 and
    08:00, and "subah saadhe 9" matched no time at all."""
    assert _extract_time("baraat shaam saadhe 7 baje niklegi") == "19:30"
    assert _extract_time("entry sava 6 baje hai") == "18:15"
    assert _extract_time("varmala paune 7 baje hai") == "18:45"
    assert _extract_time("khana shaam saadhe 6 baje serve hoga") == "18:30"
    assert _extract_time("reporting subah saadhe 9 baje hai") == "09:30"
    assert _extract_time("lunch saadhe 12 baje hai") == "12:30"
    assert _extract_time("sound check dedh baje hai") == "13:30"
    assert _extract_time("baraat dhai baje niklegi") == "14:30"


def test_qualifier_after_the_time():
    """Vendors also write the qualifier after the hour: "7 baje shaam
    ko". The bare rules read those as morning times."""
    assert _extract_time("varmala 7 baje shaam ko hai") == "19:00"
    assert _extract_time("entry 11 baje raat ko hai") == "23:00"
    assert _extract_time("reporting 9 baje subah ko hai") == "09:00"
    assert _extract_time("lunch 2 baje dopahar ko serve hoga") == "14:00"
    assert _extract_time("baraat saadhe 7 baje shaam ko niklegi") == "19:30"
    assert _extract_time("khana 7:30 shaam ko serve hoga") == "19:30"
    assert _extract_time("vidaai 12 baje raat ko hai") == "00:00"
    assert _extract_time("wrap up 1 baje raat ko hoga") == "01:00"


def test_hindi_word_hours_are_times():
    """Vendors write the hour as a word: "saat baje shaam ko" is
    19:00. Digit-only patterns read no time from those messages."""
    assert _extract_time("varmala saat baje shaam ko hai") == "19:00"
    assert _extract_time("khana nau baje raat ko serve hoga") == "21:00"
    assert _extract_time("reporting dus baje subah hai") == "10:00"
    assert _extract_time("baraat chhah baje niklegi") == "18:00"
    assert _extract_time("lunch ek baje dopahar ko hai") == "13:00"
    assert _extract_time("vidaai barah baje raat ko hai") == "00:00"
    assert _extract_time("entry saadhe saat baje shaam ko hai") == "19:30"
    # A word hour with no "baje" and no qualifier is not a time.
    assert _extract_time("do chairs aur chahiye") == ""


def test_time_range_row_time_is_the_start():
    """Vendors write ranges: "khana 7 se 9 baje tak". Only the end
    hour carried "baje", so the sheet read the end, 09:00, and the
    setup row landed two hours late. The row time is the start."""
    assert _extract_time("khana 7 se 9 baje tak chalega") == "07:00"
    assert _extract_time("khana 7 se 9 baje shaam tak chalega") == "19:00"
    assert _extract_time("reporting subah 9 se 11 baje tak hai") == "09:00"
    assert _extract_time("DJ shaam 8 se 11 baje tak bajega") == "20:00"
    assert _extract_time("entry 6:30 se 7:30 shaam tak hai") == "18:30"
    assert _extract_time("khana saat se nau baje shaam tak chalega") == "19:00"
    # A quantity range is not a time range.
    assert _extract_time("50 se 100 chairs chahiye") == ""
