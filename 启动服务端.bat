@echo off
cd /d "%~dp0"
title Campus Course Server (http://127.0.0.1:8000/docs)
echo Starting FastAPI server...
echo API docs: http://127.0.0.1:8000/docs
echo Press Ctrl+C to stop.
python server.py
echo.
echo Server stopped.
pause
