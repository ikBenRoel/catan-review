@echo off
title Catan review desk
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -c "import fastapi, uvicorn" 2>nul || .venv\Scripts\python.exe -m pip install -r app\requirements.txt
if not exist app\ui\node_modules (pushd app\ui && call npm install && popd)
if not exist app\ui\dist (pushd app\ui && call npm run build && popd)
.venv\Scripts\python.exe -m app.server --open
pause
