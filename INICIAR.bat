@echo off
cd /d "%~dp0"
python cifrasdb.py init
if errorlevel 1 (
  pause
  exit /b 1
)
start "" http://127.0.0.1:8765
python cifrasdb.py serve
pause
