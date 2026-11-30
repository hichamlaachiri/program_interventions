"""Data models and WKxx-d date utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any


WK_DATE_RE = re.compile(r"^WK(\d{1,2})-([1-7])$", re.IGNORECASE)


def format_wk_date(target_date: date | None = None) -> str:
    """Format a date as WK<ISO_WEEK>-<DAY_OF_WEEK> (Monday=1 .. Sunday=7)."""
    d = target_date or date.today()
    iso_year, iso_week, iso_weekday = d.isocalendar()
    _ = iso_year
    return f"WK{iso_week:02d}-{iso_weekday}"


def parse_wk_date(value: str, reference_year: int | None = None) -> date | None:
    """Parse WK<week>-<day> back to a Python date using ISO calendar."""
    match = WK_DATE_RE.match(value.strip())
    if not match:
        return None
    week = int(match.group(1))
    weekday = int(match.group(2))
    year = reference_year or date.today().isocalendar().year
    try:
        return date.fromisocalendar(year, week, weekday)
    except ValueError:
        return None


@dataclass
class InterventionRow:
    """Represents a single intervention row matching M6 columns A through L."""

    date_code: str
    programmer: str
    project: str
    family: str
    shift: str
    equipment: str
    issue_description: str
    intervention_description: str
    time_minutes: int
    timing: str = ""  # Strictly empty by default
    maintenance_resp: str = "N"  # "N" (80%) or "Y" (20%)
    comment: str = ""  # Empty by default
    selected: bool = True

    def to_excel_values(self) -> list[Any]:
        """Return 12 cell values aligned to M6 columns A..L.

        Column J (Timing) is strictly None when blank, and Column L (Comment)
        is None when blank.
        """
        timing_val = self.timing.strip() if self.timing else ""
        comment_val = self.comment.strip() if self.comment else ""
        maint_val = self.maintenance_resp.strip().upper()
        if maint_val not in ("Y", "N"):
            maint_val = "N"
        return [
            self.date_code.strip(),
            self.programmer.strip(),
            self.project.strip(),
            self.family.strip(),
            self.shift.strip(),
            self.equipment.strip(),
            self.issue_description.strip(),
            self.intervention_description.strip(),
            int(self.time_minutes),
            None if not timing_val else timing_val,
            maint_val,
            None if not comment_val else comment_val,
        ]

    def to_tsv_line(self) -> str:
        """Format row as a 12-column TSV line (A:L) ready for SharePoint Web Paste."""
        def _clean(val: Any) -> str:
            if val is None:
                return ""
            return str(val).replace("\t", " ").replace("\r\n", " ").replace("\n", " ").strip()

        vals = self.to_excel_values()
        # Keep Timing strictly empty in TSV output as well
        vals[9] = ""
        return "\t".join(_clean(v) for v in vals)


@dataclass
class HistoricalRecord:
    """A historical intervention row parsed from the M6 sheet."""

    project: str
    family: str
    equipment: str
    issue: str
    intervention: str
    time_minutes: int | None
    maintenance_resp: str | None


@dataclass
class M6Dataset:
    """Aggregated data and metadata loaded from the M6 worksheet."""

    loaded: bool = False
    source_path: str = ""
    last_data_row: int = 1
    total_rows: int = 0
    programmers: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)
    shifts: list[str] = field(default_factory=list)
    families_by_project: dict[str, list[str]] = field(default_factory=dict)
    all_families: list[str] = field(default_factory=list)
    equipment_by_project: dict[str, list[str]] = field(default_factory=dict)
    equipment_by_project_family: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    all_equipment: list[str] = field(default_factory=list)
    time_distribution: list[int] = field(default_factory=list)
    historical_records: list[HistoricalRecord] = field(default_factory=list)
    error_message: str = ""
