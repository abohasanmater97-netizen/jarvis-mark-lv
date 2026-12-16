@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch_jarvis.py --local %*
) else (
    py -3.13 launch_jarvis.py --local %*
)
if errorlevel 1 pause
