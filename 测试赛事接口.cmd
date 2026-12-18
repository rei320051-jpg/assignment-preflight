@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B platform_check.py --launch
) else (
  python -B platform_check.py --launch
)
pause
