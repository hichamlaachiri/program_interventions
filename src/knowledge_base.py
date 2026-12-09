"""Expanded shopfloor knowledge base derived from real plant intervention logs.

Each entry carries an equipment group tag ("rob", "bcc", "kit", "cell", "cc", "ce", "bfh", "sub")
so the generator matches authentic issues/interventions to the exact equipment type.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ShopfloorKBEntry:
    equip_group: str  # "rob", "bcc", "kit", "cell", "cc", "ce", "bfh", "sub"
    category: str  # "rob", "pft_als", "printer", "qcc"
    issue: str
    intervention: str
    complexity: str  # "quick" (2-5), "medium" (10-20), "heavy" (30-60)
    is_hardware: bool = False


SHOPFLOOR_KB_ENTRIES: list[ShopfloorKBEntry] = [
    # --- ROB / SUB_ROB / WK140 ---
    ShopfloorKBEntry("rob", "rob", "Security popup blocking program launch", "Forced execution of test program", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Security popup for OPER app", "Skipped verification and started the app", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Security update popup on ROB", "Closed the popup message and reported it", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Windows update popup interrupting station", "Postponed Windows update", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Operator deleted shortcuts from Start Menu", "Restored shortcuts from Recycle Bin to Windows Menu", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Shortcut deleted from Start Menu (DUMMY+MATRICULE)", "Restored shortcut from Recycle Bin", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Shortcut deleted from Start Menu (MATRICULE)", "Restored shortcut from Recycle Bin", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Program shortcut deleted from Start Menu", "Dragged new program shortcut to Start Menu", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Security popup when launching Matricule app", "Refreshed the app shortcut on Start Menu", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Problem with IVIS shortcut cursor", "Created new IVIS shortcut", "quick", False),
    ShopfloorKBEntry("rob", "rob", "Missing OpenShell Menu on ROB", "Killed and restarted explorer.exe", "quick", False),
    ShopfloorKBEntry("rob", "rob", "No test program found on WK140", "Loaded missing test program", "medium", False),
    ShopfloorKBEntry("rob", "rob", "Missing program on ROB station", "Loaded test program", "medium", False),
    ShopfloorKBEntry("rob", "rob", "Matrix calibration problem on ROB", "Closed test program and ran iVision Matrix Calibration", "medium", False),
    ShopfloorKBEntry("rob", "rob", "No Matrix and label printing issue", "Replaced IVIS5 folder and .ivis files", "medium", False),
    ShopfloorKBEntry("rob", "rob", "No Matrix displayed on ROB", "Replaced IVIS5 folder from backup", "medium", False),
    ShopfloorKBEntry("rob", "printer", "Label printing issue on ROB", "Replaced IVIS5 folder and .ivis files", "medium", False),
    ShopfloorKBEntry("rob", "printer", "Label printing issue after accidental PC restart", "Restored clean IVIS5 folder", "medium", False),
    ShopfloorKBEntry("rob", "printer", "Printing issue on ROB station", "Set new printer name in station settings", "medium", True),
    ShopfloorKBEntry("rob", "printer", "Blockage IVIS5 and label printing problem", "Restarted PC and verified IVIS5 printing", "quick", False),
    ShopfloorKBEntry("rob", "rob", "IVIS5 program NOK / blocked", "Replaced IVIS5 folder with OK backup", "medium", False),
    ShopfloorKBEntry("rob", "rob", "PC shutdown and printer issue on ROB", "Replaced IVIS5 folder and relaunched station", "medium", False),
    ShopfloorKBEntry("rob", "pft_als", "PFT slowness on ROB station", "Reduced and cleaned old PFT files", "medium", False),
    ShopfloorKBEntry("rob", "pft_als", "PFT error on ROB station", "Mapped PFT network share drive", "quick", False),
    ShopfloorKBEntry("rob", "pft_als", "Test not performed / PS input stuck", "Cleared local BACKUP file", "quick", False),
    ShopfloorKBEntry("rob", "pft_als", "CRC from previous station input stuck", "Cleared local BACKUP file", "quick", False),
    ShopfloorKBEntry("sub", "rob", "MCA shortcut deleted from station", "Restored shortcut from Recycle Bin", "quick", False),

    # --- BCC / BCC MAIN / BCC SE / BCC REWORK ---
    ShopfloorKBEntry("bcc", "rob", "Operator not in WinKHM database", "Added new operator to WinKHM database", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "New MLE operator missing in WinKHM", "Added new MLE operator in WinKHM database", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "New team startup (MLE & test program check)", "Added new MLE, launched and tested program", "medium", False),
    ShopfloorKBEntry("bcc", "rob", "No communication to board / Licence error", "Changed PC and verified board communication", "heavy", True),
    ShopfloorKBEntry("bcc", "rob", "No communication to board on BCC", "Changed and configured new COM port", "medium", True),
    ShopfloorKBEntry("bcc", "rob", "Communication problem on BCC", "Restarted PC and launched WinKHM", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Communication problem on BCC station", "Restarted PC and fixed communication COM port", "medium", True),
    ShopfloorKBEntry("bcc", "rob", "Patches update & communication issue", "Changed COM port in station config", "medium", False),
    ShopfloorKBEntry("bcc", "rob", "Licence carrier warning on BCC", "Relaunched WinKHM application", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Problem launching WinKHM application", "Launched WinKHM application", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "PC frozen on BCC station", "Restarted PC and launched WinKHM", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "PC freeze on BCC", "Logged off PC and launched WinKHM", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "WinKHM application not responding", "Restarted PC and relaunched WinKHM", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "PC shutdown / restarted unexpectedly", "Launched WinKHM and resumed production", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Board ID problem on BCC", "Added new board ID to the correct project", "medium", False),
    ShopfloorKBEntry("bcc", "rob", "SCK Board ID not declared", "Added missing SCK board ID", "medium", False),
    ShopfloorKBEntry("bcc", "rob", "Missing test program on BCC MAIN", "Loaded test program", "medium", False),
    ShopfloorKBEntry("bcc", "rob", "Program exited unexpectedly on BCC", "Relaunched WinKHM", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Error messages popup in WINTSTEM", "Restarted WINTSTEM application", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Cursor stuck / window focus issue on BCC", "Pressed ALT+TAB to restore active window focus", "quick", False),
    ShopfloorKBEntry("bcc", "rob", "Dell / Windows update popup on BCC", "Closed popup message", "quick", False),
    ShopfloorKBEntry("bcc", "pft_als", "CRC error from previous station", "Mapped PFT share drive", "quick", False),
    ShopfloorKBEntry("bcc", "pft_als", "PFT files not stored on share drive", "Moved new PFT files manually to share drive", "medium", False),
    ShopfloorKBEntry("bcc", "pft_als", "Unknown PFT status on BCC", "Deleted local .ini file", "quick", False),
    ShopfloorKBEntry("bcc", "printer", "Printing problem on BCC MAIN", "Changed printer, installed driver and loaded program", "heavy", True),
    ShopfloorKBEntry("bcc", "printer", "Printing issue on BCC (missing printing file)", "Restored missing printing file", "medium", False),

    # --- KIT / KIT1..KIT30 ---
    ShopfloorKBEntry("kit", "rob", "WinKHM blocked on KIT station", "Restarted WinKHM application", "quick", False),
    ShopfloorKBEntry("kit", "rob", "Problem launching WinKHM on KIT", "Launched WinKHM application", "quick", False),
    ShopfloorKBEntry("kit", "rob", "PC shutdown on KIT station", "Launched WinKHM application", "quick", False),
    ShopfloorKBEntry("kit", "rob", "Operator not existing on KIT station", "Added new operator MLE to KIT database", "quick", False),
    ShopfloorKBEntry("kit", "rob", "Windows update popup on KIT", "Postponed Windows update", "quick", False),
    ShopfloorKBEntry("kit", "rob", "WinKHM licence carrier problem on KIT", "Changed tester and COM cable", "heavy", True),
    ShopfloorKBEntry("kit", "rob", "Delay waiting communication on KIT", "Restarted PC and launched WinKHM", "quick", False),
    ShopfloorKBEntry("kit", "rob", "Waiting communication delay on KIT", "Changed interface card, tester and PC", "heavy", True),
    ShopfloorKBEntry("kit", "rob", "Communication problem on KIT station", "Restarted PC and launched WinKHM", "quick", False),
    ShopfloorKBEntry("kit", "rob", "Error messages blocking KIT station", "Relaunched WinKHM", "quick", False),
    ShopfloorKBEntry("kit", "printer", "Label printing problem on KIT", "Restarted PC, changed LPT cable and replaced printer", "heavy", True),
    ShopfloorKBEntry("kit", "printer", "Problem printing label on KIT", "Changed printer and LPT cable", "medium", True),
    ShopfloorKBEntry("kit", "pft_als", "Local PFT folder error on KIT", "Backed up old PFT folder and created a new one", "medium", False),
    ShopfloorKBEntry("kit", "pft_als", "PFT CRC message not found in local folder", "Created new Ini folder in RDC2", "medium", False),

    # --- CELL / CELL6..CELL21 ---
    ShopfloorKBEntry("cell", "pft_als", "PFT error on CELL station", "Deleted local .ini file", "quick", False),
    ShopfloorKBEntry("cell", "pft_als", "PFT unknown status on CELL", "Deleted local PFT file", "quick", False),
    ShopfloorKBEntry("cell", "pft_als", "Incorrect share drive map letter on CELL", "Remapped network share drive with correct letter", "quick", False),
    ShopfloorKBEntry("cell", "rob", "Project Layout not found issue", "Checked bridge config and fixed project ID", "medium", False),
    ShopfloorKBEntry("cell", "rob", "Board communication problem on CELL", "Changed and configured new COM port", "medium", True),
    ShopfloorKBEntry("cell", "rob", "WinKHM application not responding on CELL", "Logged off PC and relaunched WinKHM", "quick", False),
    ShopfloorKBEntry("cell", "rob", "Problem executing WinKHM app on CELL", "Loaded WinKHM backup", "medium", False),
    ShopfloorKBEntry("cell", "rob", "PC shutdown / restarted on CELL", "Launched WinKHM application", "quick", False),
    ShopfloorKBEntry("cell", "rob", "PC frozen and failed to communicate with tester", "Restarted PC and verified tester link", "medium", True),

    # --- CC / CE / BFH3 ---
    ShopfloorKBEntry("cc", "rob", "Shortcut deleted from Start Menu on CC", "Restored shortcut from Recycle Bin", "quick", False),
    ShopfloorKBEntry("cc", "rob", "Program shortcut deleted from Start Menu", "Dragged new program shortcut to Start Menu", "quick", False),
    ShopfloorKBEntry("cc", "rob", "No OPER app in startup on CC", "Restored app shortcut from Recycle Bin", "quick", False),
    ShopfloorKBEntry("cc", "rob", "Problem with IVIS shortcut cursor on CC", "Created new IVIS shortcut", "quick", False),
    ShopfloorKBEntry("cc", "rob", "Security update popup on CC", "Closed popup message and reported it", "quick", False),
    ShopfloorKBEntry("cc", "rob", "Position problem in BFRMA & BFT", "Performed Teach Positioning (GuidedTest)", "heavy", False),
    ShopfloorKBEntry("ce", "printer", "Label printing problem on ROB WK260", "Configured new printer in settings file", "medium", True),
    ShopfloorKBEntry("ce", "printer", "Problem printing labels on CE", "Replaced IVIS5 folder", "medium", False),
    ShopfloorKBEntry("ce", "pft_als", "PFT error on CE station", "Mapped PFT share drive", "quick", False),
    ShopfloorKBEntry("bfh", "printer", "Label not printed on BFH3", "Replaced IVIS5 folder and .ivis files", "medium", False),
    ShopfloorKBEntry("bfh", "printer", "Printing issue on BFH3", "Replaced IVIS5 folder", "medium", False),
]


def infer_equipment_group(equipment: str) -> str:
    """Map an equipment name (e.g. 'BCC MAIN', 'KIT Cell 08', 'ROB-WK140', 'Cell 8 main') to its KB group."""
    eq = equipment.strip().lower()
    if not eq:
        return ""
    if "bcc" in eq:
        return "bcc"
    if "kit" in eq:
        return "kit"
    if "cell" in eq:
        return "cell"
    if "bfh" in eq:
        return "bfh"
    if eq.startswith("sub") or "sub_rob" in eq:
        return "sub"
    if "rob" in eq or "wk140" in eq or "wk260" in eq or "ivis" in eq:
        return "rob"
    if eq == "cc" or eq.startswith("cc1") or eq.startswith("cc2") or eq.startswith("cc_"):
        return "cc"
    if eq == "ce":
        return "ce"
    return ""
