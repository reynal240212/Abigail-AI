@echo off
echo ==========================================
echo           ABIGAIL AI - PREMIUM
echo ==========================================
echo.
echo [1/2] Iniciando Backend (FastAPI)...
start cmd /k "cd backend && ..\venv\Scripts\python.exe main.py"
echo.
echo [2/2] Iniciando Frontend (React)...
start cmd /k "cd frontend && npm run dev"
echo.
echo ==========================================
echo   App lista en: http://localhost:5173
echo   API lista en: http://localhost:8000
echo ==========================================
pause
