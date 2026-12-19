@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment not found.
  echo First run: py -3.11 -m venv .venv
  echo Then: .venv\Scripts\activate ^& pip install -r requirements.txt
  pause
  exit /b 1
)
start "FinSight AI - FastAPI Backend" cmd /k "cd /d "%~dp0" ^&^& .venv\Scripts\activate ^&^& uvicorn backend.main:app --reload"
timeout /t 3 /nobreak >nul
start "FinSight AI - Streamlit Website" cmd /k "cd /d "%~dp0" ^&^& .venv\Scripts\activate ^&^& streamlit run frontend\app.py"
