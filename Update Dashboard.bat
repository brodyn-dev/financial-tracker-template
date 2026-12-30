@echo off
title Financial Tracker - Update
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python, then try again.
  pause
  exit /b 1
)
python -X utf8 "scripts\update.py"
set "RC=%ERRORLEVEL%"
echo.
if not defined FT_NO_PAUSE pause
exit /b %RC%
