@echo off
chcp 65001 >nul
title MoldySpot v2.0 - Bleeding Edge AI Agent Platform

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

:: Check for virtual environment
if not exist "venv\Scripts\python.exe" (
    echo 📦 Creating virtual environment...
    python -m venv venv
)

:: Activate virtual environment
call venv\Scripts\activate.bat

:: Check if dependencies are installed
python -c "import fastapi" >nul 2>&1
if errorlevel 1 (
    echo 📦 Installing dependencies...
    pip install -r requirements.txt
)

:: Create .env if it doesn't exist
if not exist ".env" (
    if exist ".env.example" (
        echo 📝 Creating .env file...
        copy .env.example .env
        echo ⚠️  Please edit .env and add your API keys before continuing
        pause
    )
)

:: Launch MoldySpot
echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                    MOLDYSPOT v2.0                               ║
echo ║          Bleeding Edge AI Agent Platform                     ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.
echo 🚀 Starting Gateway and Web UI...
echo 🌐 Open http://localhost:7345 in your browser
echo ⏹️  Press Ctrl+C to stop
echo.

python start.py %*

:: Deactivate on exit
call venv\Scripts\deactivate.bat
