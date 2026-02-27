@echo off
REM ECOS Telegram Bot Launcher

echo ========================================
echo ECOS Telegram Bot
echo ========================================
echo.

set "TOKEN_FILE=.agent_bridge\telegram_token.txt"

REM Check for token
if not exist %TOKEN_FILE% (
    echo ERROR: Bot token not found
    echo.
    echo Setup:
    echo 1. Message @BotFather on Telegram
    echo 2. Create bot with /newbot
    echo 3. Copy token (like: 123456789:ABCdefGHIjklMNOpqrsTUVwxyz)
    echo 4. Paste into: %TOKEN_FILE%
    echo.
    pause
    exit /b 1
)

echo Token found: %TOKEN_FILE%
echo Starting bot...
echo.
echo Bot commands:
echo   /build   - Build kernel
echo   /status  - Check status
echo   /test    - Run QEMU
echo   /log     - View logs
echo   /rebuild - Clean rebuild
echo   /panic   - Emergency stop
echo.

REM Check if Python is available in WSL
wsl python3 --version > nul 2>&1
if errorlevel 1 (
    echo Installing Python...
    wsl apt-get update -qq && wsl apt-get install -y -qq python3 python3-pip
)

REM Run bot
echo 🤖 Starting bot...
wsl python3 /mnt/e/teddy-os-real/.agent_bridge/telegram_bot.py

pause
