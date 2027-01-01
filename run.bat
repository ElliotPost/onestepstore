@echo off
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo Setup failed. Check that Python is installed and you are online the first time.
  pause
  exit /b 1
)
start "" .venv\Scripts\pythonw main.py
