@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
)

echo Installing/checking dependencies...
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt

echo Launching M6 Shopfloor Intervention Generator ^& Tracker...
".venv\Scripts\python.exe" main.py
endlocal
