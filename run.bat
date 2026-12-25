
@echo off
setlocal

cd /d "%~dp0"

set "PYTHON=M:\Python312\python.exe"

if not exist "%PYTHON%" (
    echo [ERROR] Python not found at %PYTHON%
    pause
    exit /b 1
)

echo ============================================================
echo                  CareerLens AI Launcher
echo ============================================================
echo.
echo Starting CareerLens...
echo.

"%PYTHON%" run.py

if errorlevel 1 (
    echo.
    echo [ERROR] CareerLens stopped unexpectedly.
    pause
)

endlocal
