@echo off
title Catan review progress
mode con cols=100 lines=14
"%~dp0.venv\Scripts\python.exe" "%~dp0progress.py"
pause
