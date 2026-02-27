@echo off
echo ========================================
echo 🐻 Poobear Bot - ECOS Kernel Builder
echo ========================================
echo.
echo Bot: t.me/Poobear_bot
echo.
echo Starting bot in WSL...
echo.
echo Commands:
echo   /start - Initialize
echo   /status - Check kernel
echo   /build - Build kernel
echo   /test - Run QEMU
echo   /help - All commands
echo.
echo Press Ctrl+C to stop
echo.

wsl bash -c "cd /mnt/e/teddy-os-real/.agent_bridge && python3 poobear.py"

pause
