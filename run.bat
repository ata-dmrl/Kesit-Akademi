@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Sanal ortam bulunamadi: .venv\Scripts\python.exe
  echo Once gerekli paketleri kurduğundan emin ol.
  pause
  exit /b 1
)

if not exist "data\library.json" (
  echo data/library.json yok. Olusturmak icin once tools\build_source.py'yi calistirin.
  pause
  exit /b 1
)

start "" ".venv\Scripts\python.exe" -m uvicorn local_app:app --host 0.0.0.0 --port 8000
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8000/"
