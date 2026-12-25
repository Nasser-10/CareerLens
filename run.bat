@echo off
setlocal EnableExtensions

cd /d "%~dp0"

set "PYTHON="

REM 1. Prefer project-local virtual environment if present
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PYTHON=%~dp0.venv\Scripts\python.exe"
) else if exist "%~dp0venv\Scripts\python.exe" (
    set "PYTHON=%~dp0venv\Scripts\python.exe"
) else if defined CAREERLENS_PYTHON (
    if exist "%CAREERLENS_PYTHON%" set "PYTHON=%CAREERLENS_PYTHON%"
)

REM 2. Fall back to Python on PATH (verifying it actually executes and is not a Windows Store stub)
if not defined PYTHON (
    for /f "delims=" %%I in ('python -c "import sys; print(sys.executable)" 2^>nul') do (
        if exist "%%I" set "PYTHON=%%I"
    )
)

REM 3. Fall back to Windows Python Launcher (py -3)
if not defined PYTHON (
    for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        if exist "%%I" set "PYTHON=%%I"
    )
)

if not defined PYTHON (
    echo [ERROR] Python 3.10+ was not found on this machine.
    echo         Install Python from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

echo ============================================================
echo                  CareerLens AI Launcher
echo ============================================================
echo Using Python: %PYTHON%
echo.

REM Verify core runtime dependencies and auto-install if missing
"%PYTHON%" -c "import fastapi, uvicorn, flask, dotenv, requests" >nul 2>&1
if errorlevel 1 (
    echo Installing missing dependencies from requirements.txt...
    "%PYTHON%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo Starting CareerLens...
echo.

"%PYTHON%" "%~dp0run.py"

if errorlevel 1 (
    echo.
    echo [ERROR] CareerLens stopped unexpectedly.
    pause
    exit /b 1
)

endlocal
