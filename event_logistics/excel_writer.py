"""Write parsed logistics rows to a clean .xlsx sheet (openpyxl)."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

COLUMNS = [
    ("date", "Date"),
    ("time", "Time"),
    ("vendor", "Vendor"),
    ("category", "Category"),
    ("item", "Item / Task"),
    ("quantity", "Quantity"),
    ("location", "Location / Venue Area"),
    ("status", "Status"),
    ("contact", "Contact"),
    ("source", "Source Message"),
]

# Column widths tuned for a readable logistics sheet.
WIDTHS = {
    "Date": 13,
    "Time": 8,
    "Vendor": 22,
    "Category": 13,
    "Item / Task": 52,
    "Quantity": 20,
    "Location / Venue Area": 20,
    "Status": 10,
    "Contact": 16,
    "Source Message": 52,
}

HEADER_FILL = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")
HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
BODY_FONT = Font(name="Calibri", size=11)
WRAP = Alignment(vertical="top", wrap_text=True)


def rows_to_workbook(rows):
    """Build an openpyxl Workbook from parsed row dicts."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Logistics Sheet"

    for col_idx, (_, header) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = WIDTHS[header]

    for row_idx, row in enumerate(rows, start=2):
        for col_idx, (key, _) in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=row.get(key, ""))
            cell.font = BODY_FONT
            cell.alignment = WRAP

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return wb


def write_xlsx(rows, path):
    """Write rows to a .xlsx file at ``path``."""
    wb = rows_to_workbook(rows)
    wb.save(path)
    return path


def rows_to_bytes(rows):
    """Serialise rows to .xlsx bytes (for the web download endpoint)."""
    buffer = BytesIO()
    wb = rows_to_workbook(rows)
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
