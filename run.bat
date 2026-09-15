@echo off
setlocal
cd /d "%~dp0"

echo ========================================
echo       CareerLens AI - Starting...
echo ========================================

echo [1/2] Starting FastAPI backend...
start "CareerLens API" cmd /k "cd /d "%~dp0" && python -m uvicorn api.main:app --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul

echo [2/2] Starting Streamlit frontend...
python -m streamlit run frontend\app.py --server.address 127.0.0.1 --server.port 8501

endlocal
