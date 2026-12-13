@echo off
cd /d "%~dp0"
title Campus Course Server (http://127.0.0.1:8000/docs)
chcp 65001 >nul
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Starting FastAPI server...
echo API docs: http://127.0.0.1:8000/docs
echo Press Ctrl+C to stop.
"%PY%" server.py
echo.
echo Server stopped.
pause
