@echo off
cd /d "%~dp0"
title Campus Course API Tests
chcp 65001 >nul
echo Make sure the server is running first (start_server.bat).
echo.
python test_api.py
echo.
pause
