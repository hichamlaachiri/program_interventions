"""Integration tests for M6 Excel reading, style cloning, and appending."""

from __future__ import annotations

from datetime import time
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from src.config import M6_HEADERS, TARGET_SHEET_NAME
from src.excel_service import (
    append_rows_to_m6,
    find_last_non_empty_row,
    format_rows_for_sharepoint,
    load_m6_dataset,
)
from src.models import InterventionRow


def _create_sample_m6_workbook(path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = TARGET_SHEET_NAME

    # Row 1: exact headers A..L
    for col_idx, header in enumerate(M6_HEADERS, start=1):
        ws.cell(row=1, column=col_idx, value=header)

    # Sample rows including int, float, and datetime.time in Column I (Time)
    sample_rows = [
        [
            "WK48-1",
            "HICHAM LACHIRI",
            "JLR",
            "MEGA 551",
            "Morning",
            "ROB 1",
            "Missing reference in C:// path",
            "Copied reference file and verified",
            10,
            None,
            "N",
            None,
        ],
        [
            "WK48-2",
            "Merouane Oussama",
            "Cordset",
            "AMS 1",
            "Evning",
            "C-Marking",
            "Printer ribbon error",
            "Replaced ribbon and calibrated",
            15.0,
            None,
            "Y",
            None,
        ],
        # Last row mimics real M6 row 135 having a datetime.time value in Time column
        [
            "WK48-5",
            "Ossama Akarkoub",
            "MFA II",
            "650",
            "Admin",
            "ALS",
            "PFT traceability error",
            "Reset ini file and restarted",
            time(11, 20),
            None,
            "N",
            None,
        ],
    ]

    thin = Side(border_style="thin", color="333333")
    row_border = Border(left=thin, right=thin, top=thin, bottom=thin)
    row_font = Font(name="Calibri", size=11, bold=False, color="111111")
    row_fill = PatternFill(fill_type="solid", fgColor="F2F2F2")
    row_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r_offset, values in enumerate(sample_rows, start=2):
        ws.row_dimensions[r_offset].height = 24
        for c_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=r_offset, column=c_idx, value=val)
            cell.font = row_font
            cell.border = row_border
            cell.fill = row_fill
            cell.alignment = row_align
            if r_offset == 4 and c_idx == 9:
                # Mimic time format on last row's Time cell
                cell.number_format = "hh:mm"

    # Add trailing empty styled row (row 5) to ensure last-non-empty-row ignores it
    ws.cell(row=5, column=1, value=None).border = row_border

    wb.save(path)
    wb.close()


def test_load_m6_dataset_filters_time_and_extracts_records(tmp_path: Path) -> None:
    xlsx = tmp_path / "Programmers shopfloor interventions Tracker.xlsx"
    _create_sample_m6_workbook(xlsx)

    dataset = load_m6_dataset(xlsx)
    assert dataset.loaded is True
    assert dataset.last_data_row == 4
    assert dataset.total_rows == 3
    # datetime.time(11, 20) MUST be ignored; only 10 and 15 kept
    assert dataset.time_distribution == [10, 15]
    assert len(dataset.historical_records) == 3
    assert "HICHAM LACHIRI" in dataset.programmers
    assert "Evning" in dataset.shifts


def test_append_rows_clones_styles_and_forces_integer_time_format(tmp_path: Path) -> None:
    xlsx = tmp_path / "Programmers shopfloor interventions Tracker.xlsx"
    _create_sample_m6_workbook(xlsx)

    new_rows = [
        InterventionRow(
            date_code="WK49-1",
            programmer="HICHAM LACHIRI",
            project="JLR",
            family="MEGA 551",
            shift="Morning",
            equipment="ROB 1",
            issue_description="Focus App window focus issue",
            intervention_description="Restarted FocusLock service",
            time_minutes=5,
            timing="",
            maintenance_resp="N",
            comment="",
        ),
        InterventionRow(
            date_code="WK49-1",
            programmer="HICHAM LACHIRI",
            project="Cutting (QCC)",
            family="Heavy Gauge Area",
            shift="Evning",
            equipment="Press 02",
            issue_description="Mini QCC app configuration",
            intervention_description="Updated Mini QCC config and verified",
            time_minutes=30,
            timing="SHOULD_BE_IGNORED",
            maintenance_resp="Y",
            comment="",
        ),
    ]

    written = append_rows_to_m6(xlsx, new_rows)
    assert written == [5, 6]

    wb = openpyxl.load_workbook(xlsx)
    ws = wb[TARGET_SHEET_NAME]
    assert find_last_non_empty_row(ws) == 6

    # Check row 5 values and cloned styles
    assert ws.cell(5, 1).value == "WK49-1"
    assert ws.cell(5, 9).value == 5
    assert ws.cell(5, 9).number_format == "0"  # Not "hh:mm"!
    assert ws.cell(5, 10).value is None  # Timing strictly None
    assert ws.cell(5, 11).value == "N"
    assert ws.cell(5, 12).value is None
    assert ws.cell(5, 1).font.name == "Calibri"
    assert ws.cell(5, 1).border.left.style == "thin"
    assert ws.row_dimensions[5].height == 24

    # Check row 6 enforces Timing = None even if non-empty string was passed
    assert ws.cell(6, 9).value == 30
    assert ws.cell(6, 9).number_format == "0"
    assert ws.cell(6, 10).value is None
    assert ws.cell(6, 11).value == "Y"
    wb.close()

    # Check SharePoint TSV export
    tsv = format_rows_for_sharepoint(new_rows)
    lines = tsv.splitlines()
    assert len(lines) == 2
    assert lines[0].split("\t")[9] == ""
    assert lines[1].split("\t")[9] == ""


def test_sharepoint_url_helpers() -> None:
    from src.sharepoint_excel import is_sharepoint_url, normalize_sharepoint_url

    web_url = (
        "https://versigent-my.sharepoint.com/personal/younes_aanaba_versigent_com/"
        "Documents/Programmers%20shopfloor%20interventions%20Tracker.xlsx?web=1"
    )
    direct = normalize_sharepoint_url(web_url)
    assert is_sharepoint_url(web_url) is True
    assert is_sharepoint_url(r"C:\Users\cnp9bo\Downloads\Tracker.xlsx") is False
    assert direct.endswith("Programmers%20shopfloor%20interventions%20Tracker.xlsx")
    assert "?web=1" not in direct

    doc_aspx_url = (
        "https://versigent-my.sharepoint.com/:x:/r/personal/younes_aanaba_versigent_com/"
        "_layouts/15/Doc.aspx?sourcedoc=%7BB5D65B45%7D"
        "&file=Programmers%20shopfloor%20interventions%20Tracker.xlsx&action=default"
    )
    assert normalize_sharepoint_url(doc_aspx_url) == direct
