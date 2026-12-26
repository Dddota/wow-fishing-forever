@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [错误] 找不到 .venv，先在项目根跑一次 uv sync --no-dev --offline
  pause
  exit /b 1
)

".venv\Scripts\python.exe" "packaging\make_exe.py"
echo.
pause
