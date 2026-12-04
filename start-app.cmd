@echo off
title Catan review desk
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -c "import fastapi, uvicorn" 2>nul || .venv\Scripts\python.exe -m pip install -r app\requirements.txt
rem Rebuild the Rust engine every start: cargo only recompiles what changed (a
rem second when nothing did), so review\catan_rs.pyd never lags behind rust\src.
where cargo >nul 2>nul && set HAVE_CARGO=1
if exist "%USERPROFILE%\.cargo\bin\cargo.exe" set HAVE_CARGO=1
if defined HAVE_CARGO (.venv\Scripts\python.exe rust\build.py || echo Rust build failed: using the engine that was built before.)
rem Same for the page: install what package.json lists and always build, so
rem app\ui\dist matches app\ui\src.
pushd app\ui && call npm install --no-audit --no-fund && call npm run build && popd
.venv\Scripts\python.exe -m app.server --open
pause
