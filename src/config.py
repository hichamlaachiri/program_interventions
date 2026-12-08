"""Application constants, seed data, and persistent user settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

APP_TITLE = "M6 Shopfloor Intervention Generator & Tracker"
TARGET_SHEET_NAME = "M6"

SHAREPOINT_DIRECT_URL = (
    "https://versigent-my.sharepoint.com/personal/younes_aanaba_versigent_com/"
    "Documents/Programmers%20shopfloor%20interventions%20Tracker.xlsx"
)
SHAREPOINT_URL = f"{SHAREPOINT_DIRECT_URL}?web=1"
LOCAL_FALLBACK_EXCEL_PATH = (
    r"C:\Users\cnp9bo\Downloads\Programmers shopfloor interventions Tracker.xlsx"
)
DEFAULT_EXCEL_PATH = SHAREPOINT_DIRECT_URL

# Exact Column Headers in M6 (Columns A to L, 1-indexed)
M6_HEADERS: list[str] = [
    "Date",
    "Programmer",
    "Project ",
    "Family",
    "Shift",
    "Equipment",
    "Issue Description ",
    "Intervention / Root Cause Description ",
    "Time",
    "Timing",
    "Maintenance Resp\nY/N",
    "Comment",
]

DEFAULT_PROGRAMMERS: list[str] = [
    "HICHAM LACHIRI",
    "Merouane Oussama",
    "Ossama Akarkoub",
]

DEFAULT_PROJECTS: list[str] = [
    "JLR",
    "Cordset",
    "Cutting (QCC)",
    "MFA II",
]

DEFAULT_SHIFTS: list[str] = [
    "Morning",
    "Evning",
    "Admin",
]

SEED_FAMILIES_BY_PROJECT: dict[str, list[str]] = {
    "JLR": [
        "MEGA 551",
        "MEGA 550",
        "Mega L551",
        "Mega L550",
        "Mega SUB 551",
        "Mega SUB 550",
        "Bumpers 550",
        "Front Doors 550",
        "FRONT DOORS L551",
        "FRT-DR-L550",
        "IP 551",
        "IP-L551",
        "IP-L550",
        "L551-550",
        "MTA BOX",
        "ROOF-L551",
        "ROOF-L550",
        "Rear Axle-X540 Spare Parts",
        "T.Power L551",
        "Tailgate-Ice-L551",
        "Tailgate-Ice-L550",
        "Urea link-L550",
        "12V PRE FUSE 14N170AC-L551",
    ],
    "Cordset": [
        "AMS",
        "AMS 1",
        "AMS 2",
        "AMS 3",
        "AMS line 2",
        "C-MARking",
        "REVOTECH",
    ],
    "Cutting (QCC)": [
        "Heavy Gauge Area",
    ],
    "MFA II": [
        "610",
        "620",
        "645",
        "650",
        "650/655",
        "660",
        "690",
        "690-670-630",
        "All ROBs",
        "All",
    ],
}

SEED_ALL_EQUIPMENT: list[str] = [
    "ROB",
    "ROB 1",
    "ROB 2",
    "ROBs",
    "ROB + ALS",
    "ROB-WK260",
    "ROB-WK140",
    "ROB-IVIS5",
    "ROB-LED-WK140",
    "ALS",
    "PC ALS",
    "BCC",
    "KIT",
    "KIT Cell 08",
    "ALL Kits + BCC",
    "WS01",
    "WS06",
    "WS70",
    "Tork",
    "TORK",
    "VM Station",
    "LED System",
    "Dackar LED System",
    "C-Marking",
    "Cell 2 main",
    "Cell 4 main",
    "Cell 7 main",
    "Cell 8 main",
    "Cell Sub 2",
    "Press 02",
    "Press 06",
    "Press 08",
    "System Release",
    "ALL",
]

SEED_EQUIPMENT_BY_PROJECT: dict[str, list[str]] = {
    "JLR": [
        "ROB",
        "ROB 1",
        "ROB 2",
        "ROBs",
        "ROB + ALS",
        "ROB-WK260",
        "ROB-WK140",
        "ROB-IVIS5",
        "ROB-LED-WK140",
        "ALS",
        "PC ALS",
        "BCC",
        "KIT",
        "KIT Cell 08",
        "ALL Kits + BCC",
        "LED System",
        "Dackar LED System",
        "Cell 2 main",
        "Cell 4 main",
        "Cell 7 main",
        "Cell 8 main",
        "Cell Sub 2",
        "System Release",
        "ALL",
    ],
    "Cordset": [
        "C-Marking",
        "VM Station",
        "Tork",
        "TORK",
        "WS01",
        "WS06",
        "WS70",
        "ROB",
        "ALS",
        "ALL",
    ],
    "Cutting (QCC)": [
        "Press 02",
        "Press 06",
        "Press 08",
        "WS01",
        "WS06",
        "WS70",
        "System Release",
        "ALL",
    ],
    "MFA II": [
        "ROB",
        "ROB 1",
        "ROB 2",
        "ROBs",
        "ROB + ALS",
        "ROB-WK260",
        "ROB-WK140",
        "ROB-IVIS5",
        "ALS",
        "PC ALS",
        "LED System",
        "Dackar LED System",
        "ALL",
    ],
}

# Fallback numeric Time distribution derived from the 95 int values in M6
DEFAULT_TIME_DISTRIBUTION: list[int] = [
    1, 1, 1, 1, 1, 1, 1, 1,
    2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2,
    3, 3, 3, 3, 3,
    4,
    5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
    8,
    10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10,
    15, 15, 15, 15, 15,
    20, 20, 20, 20, 20, 20,
    30, 30,
    40,
    45, 45, 45,
    60, 60, 60, 60, 60,
]

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "settings.json"


def load_settings(settings_path: Path = SETTINGS_FILE) -> dict[str, Any]:
    """Load persisted settings, falling back to defaults."""
    defaults: dict[str, Any] = {
        "excel_path": DEFAULT_EXCEL_PATH,
        "last_programmer": DEFAULT_PROGRAMMERS[0],
        "last_project": DEFAULT_PROJECTS[0],
        "last_shift": DEFAULT_SHIFTS[0],
        "row_count": 3,
    }
    if not settings_path.exists():
        return defaults
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            defaults.update(data)
    except (OSError, json.JSONDecodeError):
        pass
    return defaults


def save_settings(settings: dict[str, Any], settings_path: Path = SETTINGS_FILE) -> None:
    """Persist user settings to disk."""
    try:
        settings_path.write_text(
            json.dumps(settings, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass
