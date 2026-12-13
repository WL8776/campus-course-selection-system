@echo off
cd /d "%~dp0"
title Campus Course API Tests
chcp 65001 >nul
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Make sure the server is running first (double-click the server bat file).
echo.
"%PY%" test_api.py
echo.
pause
