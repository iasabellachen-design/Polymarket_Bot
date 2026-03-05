@echo off
chcp 65001 >nul
cd /d "%~dp0"
python sports_detector.py
echo.
pause
