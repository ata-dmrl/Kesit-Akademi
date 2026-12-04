@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Sanal ortam bulunamadi: .venv\Scripts\python.exe
  pause
  exit /b 1
)

.venv\Scripts\python.exe tools\build_source.py
pause
