@echo off
cd /d "%~dp0"
title Campus Course Client
chcp 65001 >nul
python client.py
echo.
pause
