@echo off
setlocal
cd /d "%~dp0"

set "VENV_DIR=%LOCALAPPDATA%\m6_tracker_venv"

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating Python virtual environment in %VENV_DIR% ...
    python -m venv "%VENV_DIR%"
)

echo Installing/checking dependencies...
"%VENV_DIR%\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo Failed to install dependencies. Press any key to exit...
    pause >nul
    exit /b 1
)

echo Launching M6 Shopfloor Intervention Generator ^& Tracker...
"%VENV_DIR%\Scripts\python.exe" main.py
endlocal
