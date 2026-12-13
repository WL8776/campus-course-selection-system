@echo off
cd /d "%~dp0"
title Campus Course Client
chcp 65001 >nul
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" client.py
echo.
pause
