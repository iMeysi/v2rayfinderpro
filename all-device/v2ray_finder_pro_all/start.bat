@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo   V2Ray Finder Pro v3.1 - Windows Auto-Installer ^& Launcher
echo ============================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3 is not installed or not in PATH.
    echo         Download Python 3.9+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [SETUP] Creating virtual environment...
    python -m venv .venv
)

set "PY_BIN=.venv\Scripts\python.exe"
if not exist "%PY_BIN%" set "PY_BIN=python"

if not exist ".deps_hash" (
    echo [SETUP] Installing Python dependencies...
    "%PY_BIN%" -m pip install --upgrade pip >nul 2>&1
    "%PY_BIN%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
    echo installed>.deps_hash
)

if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
        echo [OK] Created .env from .env.example
    )
)

set "V2RAY_NO_AUTO_INSTALL=1"

if "%~1"=="" (
    "%PY_BIN%" run.py --menu
) else (
    "%PY_BIN%" run.py %*
)

endlocal
