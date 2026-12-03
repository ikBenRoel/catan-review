@echo off
cd /d "%~dp0review"
set PYTHONUTF8=1
start "" http://127.0.0.1:8766
..\.venv\Scripts\python.exe server.py --port 8766
pause
