@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem The game runs elevated (started from Battle.net as admin). Windows drops the
rem keystrokes of a non-elevated process aimed at an elevated one, silently. So ask
rem for admin rights here; UAC will prompt once.
net session >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

if not exist ".venv\Scripts\pythonw.exe" (
  echo [ERROR] .venv not found. Run:  uv sync
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m wowfish gui
