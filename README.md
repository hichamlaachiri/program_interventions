# M6 Shopfloor Intervention Generator & Tracker

Modern dark-mode Windows desktop application (`PySide6` + `openpyxl`) for generating, reviewing, editing, and appending shopfloor interventions to the **`M6`** worksheet of `Programmers shopfloor interventions Tracker.xlsx`.

## Features

- **Auto-Detected ISO Week Date (`WKxx-d`)**: Automatically formats today's date (Monday=`1` .. Sunday=`7`, e.g. `WK49-1`), synced with a calendar date picker and editable override.
- **Dynamic Editable Dropdowns**:
  - `Programmer`, `Project`, `Family`, `Shift` (keeps `Evning` spelling), and `Equipment`.
  - Auto-populates unique values from `M6` merged with curated seed values, dynamically filtered by `Project` with **All Families** and **All Equipment** toggles.
- **Smart Intervention Generator Engine**:
  - Generates `1–20` non-duplicate interventions grounded in `M6` historical patterns and shopfloor templates (ROB/Testing, PFT/Traceability/ALS, Printers/Labels, Cutting QCC/Digitalization).
  - **`Time`**: Samples integer durations from existing `M6` numeric values matched to intervention complexity (`2–5`, `10–20`, `30–60` min), ignoring `datetime.time` entries.
  - **`Timing`**: Always kept strictly blank (`""` in preview, `None` in Excel).
  - **`Maintenance Resp\nY/N`**: Weighted random (~80% `N` / ~20% `Y`), biased `Y` toward hardware/printer/rack/sensor issues.
- **Interactive Preview Table**: Check/uncheck rows, double-click any cell to edit, re-roll individual rows, or remove rows before saving.
- **Local Excel Append & SharePoint Sync**:
  - Defaults to `C:\Users\cnp9bo\Downloads\Programmers shopfloor interventions Tracker.xlsx` (remembers custom path via `settings.json`).
  - Appends directly after the exact last non-empty row in `M6`, cloning font, borders, alignment, and fill from the last row (while ensuring `Time` uses integer format `"0"` and `Timing` stays empty).
  - Includes **Open SharePoint Tracker** and **Copy Rows for SharePoint Web Paste** (tab-separated `A:L`).

## Quick Start (Windows)

Double-click **`run_app.bat`** (it automatically creates a lightweight virtual environment in `%LOCALAPPDATA%\m6_tracker_venv` — avoiding OneDrive sync and Windows long-path issues — installs `PySide6-Essentials` + `openpyxl`, and launches the app).

Or run manually in PowerShell:

```powershell
python -m venv "$env:LOCALAPPDATA\m6_tracker_venv"
& "$env:LOCALAPPDATA\m6_tracker_venv\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:LOCALAPPDATA\m6_tracker_venv\Scripts\python.exe" main.py
```
