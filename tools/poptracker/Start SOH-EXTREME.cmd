@echo off
setlocal
cd /d "%~dp0"
python -I "%~dp0start_soh_tracker.py"
if errorlevel 1 pause
