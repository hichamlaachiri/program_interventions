"""Excel reader/writer service for the M6 worksheet using openpyxl."""

from __future__ import annotations

from copy import copy
from datetime import datetime, time
from pathlib import Path
from typing import Iterable

import openpyxl
from openpyxl.worksheet.worksheet import Worksheet

from src.config import (
    DEFAULT_PROGRAMMERS,
    DEFAULT_PROJECTS,
    DEFAULT_SHIFTS,
    DEFAULT_TIME_DISTRIBUTION,
    SEED_ALL_EQUIPMENT,
    SEED_EQUIPMENT_BY_PROJECT,
    SEED_FAMILIES_BY_PROJECT,
    TARGET_SHEET_NAME,
)
from src.models import HistoricalRecord, InterventionRow, M6Dataset
from src.sharepoint_excel import (
    append_rows_to_sharepoint_m6,
    is_sharepoint_url,
    normalize_sharepoint_url,
    read_m6_rows_from_sharepoint,
)


def _merge_unique(primary: Iterable[str], secondary: Iterable[str]) -> list[str]:
    """Merge two iterables preserving order and deduplicating by stripped text."""
    result: list[str] = []
    seen: set[str] = set()
    for item in (*primary, *secondary):
        cleaned = str(item).strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def _clean_cell_str(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _parse_numeric_time(value: object) -> int | None:
    """Extract a positive integer duration in minutes, ignoring datetime/time values."""
    if value is None or isinstance(value, (bool, time, datetime)) or hasattr(value, "hour"):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    if isinstance(value, float):
        if value >= 1:
            return int(round(value))
        return None
    if isinstance(value, str):
        text = value.strip()
        try:
            num = float(text)
            if num >= 1:
                return int(round(num))
        except ValueError:
            return None
    return None


def find_last_non_empty_row(ws: Worksheet, max_col: int = 12) -> int:
    """Find the exact last row in columns A..L that contains any non-empty value."""
    for row_idx in range(ws.max_row, 0, -1):
        for col_idx in range(1, max_col + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None and str(val).strip() != "":
                return row_idx
    return 1


def build_seed_dataset(source_path: str = "", error_message: str = "") -> M6Dataset:
    """Build a fallback dataset using the curated M6 seed values."""
    all_families: list[str] = []
    for fam_list in SEED_FAMILIES_BY_PROJECT.values():
        all_families = _merge_unique(all_families, fam_list)

    return M6Dataset(
        loaded=False,
        source_path=source_path,
        last_data_row=1,
        total_rows=0,
        programmers=list(DEFAULT_PROGRAMMERS),
        projects=list(DEFAULT_PROJECTS),
        shifts=list(DEFAULT_SHIFTS),
        families_by_project={k: list(v) for k, v in SEED_FAMILIES_BY_PROJECT.items()},
        all_families=all_families,
        equipment_by_project={k: list(v) for k, v in SEED_EQUIPMENT_BY_PROJECT.items()},
        all_equipment=list(SEED_ALL_EQUIPMENT),
        time_distribution=list(DEFAULT_TIME_DISTRIBUTION),
        historical_records=[],
        error_message=error_message,
    )


def _build_dataset_from_rows(
    raw_rows: list[tuple[object, ...]],
    last_row: int,
    source_path: str,
) -> M6Dataset:
    """Parse raw 12-column M6 rows into a structured M6Dataset."""
    found_programmers: list[str] = []
    found_projects: list[str] = []
    found_shifts: list[str] = []
    found_families_by_project: dict[str, list[str]] = {}
    found_all_families: list[str] = []
    found_equip_by_project: dict[str, list[str]] = {}
    found_equip_by_project_family: dict[tuple[str, str], list[str]] = {}
    found_all_equipment: list[str] = []
    time_values: list[int] = []
    records: list[HistoricalRecord] = []
    non_empty_rows = 0

    for row_vals in raw_rows:
        padded = list(row_vals[:12]) + [None] * max(0, 12 - len(row_vals))
        if not any(v is not None and str(v).strip() != "" for v in padded):
            continue

        non_empty_rows += 1
        programmer = _clean_cell_str(padded[1])
        project = _clean_cell_str(padded[2])
        family = _clean_cell_str(padded[3])
        shift = _clean_cell_str(padded[4])
        equipment = _clean_cell_str(padded[5])
        issue = _clean_cell_str(padded[6])
        intervention = _clean_cell_str(padded[7])
        time_minutes = _parse_numeric_time(padded[8])
        maint = _clean_cell_str(padded[10]).upper() or None
        if maint not in ("Y", "N"):
            maint = None

        if programmer:
            found_programmers.append(programmer)
        if project:
            found_projects.append(project)
        if shift:
            found_shifts.append(shift)
        if family:
            found_all_families.append(family)
            if project:
                found_families_by_project.setdefault(project, []).append(family)
        if equipment:
            found_all_equipment.append(equipment)
            if project:
                found_equip_by_project.setdefault(project, []).append(equipment)
                if family:
                    key = (project.lower(), family.lower())
                    found_equip_by_project_family.setdefault(key, []).append(equipment)
        if time_minutes is not None:
            time_values.append(time_minutes)

        if issue and intervention:
            records.append(
                HistoricalRecord(
                    project=project,
                    family=family,
                    equipment=equipment,
                    issue=issue,
                    intervention=intervention,
                    time_minutes=time_minutes,
                    maintenance_resp=maint,
                )
            )

    projects = _merge_unique(found_projects, DEFAULT_PROJECTS)
    programmers = _merge_unique(DEFAULT_PROGRAMMERS, found_programmers)
    shifts = _merge_unique(DEFAULT_SHIFTS, found_shifts)

    # Trust exact M6 per-project mappings when present in workbook; fallback to seed only if absent
    families_by_project: dict[str, list[str]] = {}
    all_families: list[str] = []
    for proj in projects:
        if proj in found_families_by_project:
            proj_fams = _merge_unique(found_families_by_project[proj], [])
        else:
            proj_fams = list(SEED_FAMILIES_BY_PROJECT.get(proj, []))
        families_by_project[proj] = proj_fams
        all_families = _merge_unique(all_families, proj_fams)
    all_families = _merge_unique(all_families, found_all_families)

    equipment_by_project: dict[str, list[str]] = {}
    all_equipment: list[str] = []
    for proj in projects:
        if proj in found_equip_by_project:
            proj_eq = _merge_unique(found_equip_by_project[proj], [])
        else:
            proj_eq = list(SEED_EQUIPMENT_BY_PROJECT.get(proj, []))
        equipment_by_project[proj] = proj_eq
        all_equipment = _merge_unique(all_equipment, proj_eq)
    all_equipment = _merge_unique(all_equipment, found_all_equipment)
    if not all_equipment:
        all_equipment = list(SEED_ALL_EQUIPMENT)

    equipment_by_project_family: dict[tuple[str, str], list[str]] = {
        k: _merge_unique(v, []) for k, v in found_equip_by_project_family.items()
    }

    return M6Dataset(
        loaded=True,
        source_path=source_path,
        last_data_row=last_row,
        total_rows=non_empty_rows,
        programmers=programmers,
        projects=projects,
        shifts=shifts,
        families_by_project=families_by_project,
        all_families=all_families,
        equipment_by_project=equipment_by_project,
        equipment_by_project_family=equipment_by_project_family,
        all_equipment=all_equipment,
        time_distribution=time_values if time_values else list(DEFAULT_TIME_DISTRIBUTION),
        historical_records=records,
        error_message="",
    )


def load_m6_dataset(excel_path: str | Path) -> M6Dataset:
    """Load existing M6 data from either a SharePoint URL (via Excel COM) or a local .xlsx file."""
    path_str = str(excel_path).strip()
    if not path_str:
        return build_seed_dataset(source_path="", error_message="No Excel file path or SharePoint URL set.")

    if is_sharepoint_url(path_str):
        direct_url = normalize_sharepoint_url(path_str)
        try:
            raw_rows, last_row = read_m6_rows_from_sharepoint(direct_url)
            return _build_dataset_from_rows(raw_rows, last_row, direct_url)
        except Exception as exc:  # noqa: BLE001
            return build_seed_dataset(
                source_path=direct_url,
                error_message=f"Could not load SharePoint workbook: {exc}",
            )

    path = Path(path_str)
    if not path.exists():
        return build_seed_dataset(
            source_path=path_str,
            error_message=f"Excel file not found: {path_str}",
        )

    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    except Exception as exc:  # noqa: BLE001
        return build_seed_dataset(
            source_path=path_str,
            error_message=f"Could not open workbook: {exc}",
        )

    try:
        if TARGET_SHEET_NAME not in wb.sheetnames:
            return build_seed_dataset(
                source_path=path_str,
                error_message=f"Worksheet '{TARGET_SHEET_NAME}' not found in workbook.",
            )

        ws = wb[TARGET_SHEET_NAME]
        last_row = find_last_non_empty_row(ws, max_col=12)
        raw_rows = [
            tuple(ws.cell(row=r, column=c).value for c in range(1, 13))
            for r in range(2, last_row + 1)
        ]
        return _build_dataset_from_rows(raw_rows, last_row, path_str)
    finally:
        wb.close()


def _clone_cell_style(source_cell, target_cell, force_integer_format: bool = False) -> None:
    """Clone font, border, alignment, fill, and number_format from source to target."""
    if source_cell.has_style:
        target_cell.font = copy(source_cell.font)
        target_cell.border = copy(source_cell.border)
        target_cell.alignment = copy(source_cell.alignment)
        target_cell.fill = copy(source_cell.fill)
        if force_integer_format:
            target_cell.number_format = "0"
        else:
            target_cell.number_format = source_cell.number_format
    elif force_integer_format:
        target_cell.number_format = "0"


def append_rows_to_m6(
    excel_path: str | Path,
    rows: list[InterventionRow],
) -> list[int]:
    """Append validated InterventionRow objects to M6 (SharePoint URL or local .xlsx).

    Returns the list of 1-based Excel row numbers that were written.
    """
    if not rows:
        return []

    path_str = str(excel_path).strip()
    if is_sharepoint_url(path_str):
        return append_rows_to_sharepoint_m6(path_str, rows)

    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"Excel file not found: {path}")

    wb = openpyxl.load_workbook(path)
    try:
        if TARGET_SHEET_NAME not in wb.sheetnames:
            raise ValueError(f"Worksheet '{TARGET_SHEET_NAME}' not found in {path.name}")

        ws = wb[TARGET_SHEET_NAME]
        last_row = find_last_non_empty_row(ws, max_col=12)
        template_row = last_row if last_row >= 2 else None
        template_height = (
            ws.row_dimensions[template_row].height if template_row is not None else None
        )

        written_rows: list[int] = []
        next_row = last_row + 1

        for row in rows:
            values = row.to_excel_values()
            # Enforce Column J (index 9, Timing) strictly None
            values[9] = None

            for col_idx, val in enumerate(values, start=1):
                target_cell = ws.cell(row=next_row, column=col_idx, value=val)
                if template_row is not None:
                    source_cell = ws.cell(row=template_row, column=col_idx)
                    _clone_cell_style(
                        source_cell,
                        target_cell,
                        force_integer_format=(col_idx == 9),
                    )
                elif col_idx == 9:
                    target_cell.number_format = "0"

            if template_height is not None:
                ws.row_dimensions[next_row].height = template_height

            written_rows.append(next_row)
            next_row += 1

        wb.save(path)
        return written_rows
    finally:
        wb.close()


def format_rows_for_sharepoint(rows: list[InterventionRow]) -> str:
    """Format rows as tab-separated values matching M6 columns A:L for Excel Online paste."""
    return "\n".join(row.to_tsv_line() for row in rows)
