@echo off
setlocal
cd /d "%~dp0"

set "VENV_DIR=%LOCALAPPDATA%\m6_tracker_venv"

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating Python virtual environment in %VENV_DIR% ...
    python -m venv "%VENV_DIR%"
    "%VENV_DIR%\Scripts\python.exe" -m pip install -q -r requirements.txt
)

echo Starting M6 Telegram Voice Bot (press Ctrl+C to stop)...
"%VENV_DIR%\Scripts\python.exe" telegram_bot.py
pause
endlocal
