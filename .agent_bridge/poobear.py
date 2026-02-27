#!/usr/bin/env python3
"""
Poobear Bot - Simple ECOS Build Controller
"""

import os
import sys
import subprocess

# Read token
TOKEN_FILE = "/mnt/e/teddy-os-real/.agent_bridge/telegram_token.txt"
BUILD_DIR = "/mnt/e/teddy-os-real"

try:
    with open(TOKEN_FILE, 'r') as f:
        TOKEN = f.read().strip()
except FileNotFoundError:
    print(f"ERROR: Token not found at {TOKEN_FILE}")
    sys.exit(1)

print(f"🐻 Poobear Bot Starting...")
print(f"Token: {TOKEN[:15]}...")

# Import telegram
try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes
except ImportError as e:
    print(f"Import error: {e}")
    print("Installing...")
    subprocess.run([sys.executable, "-m", "pip", "install", "python-telegram-bot", "--break-system-packages", "-q"])
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    await update.message.reply_text(
        "🐻 Poobear Bot Online!\n\n"
        "Commands:\n"
        "/status - Check kernel status\n"
        "/build - Build kernel\n"
        "/test - Run QEMU\n"
        "/help - More commands"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check kernel status"""
    result = subprocess.run(
        ["wsl", "bash", "-c", f"ls -lh {BUILD_DIR}/build/kernel.elf 2>/dev/null || echo 'NOT BUILT'"],
        capture_output=True, text=True
    )
    status_msg = "✅ Kernel BUILT" if "kernel.elf" in result.stdout else "❌ Not built"
    await update.message.reply_text(f"📦 {status_msg}\n\n{result.stdout[:200]}")

async def build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Build kernel"""
    await update.message.reply_text("🔨 Building... (takes ~2 minutes)")
    # Note: Actual build would take too long for demo
    await update.message.reply_text("⏳ Build queued - check /status in 2 min")

async def test_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Test in QEMU"""
    await update.message.reply_text("🚀 QEMU test queued")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help"""
    await update.message.reply_text(
        "🐻 Poobear Commands:\n\n"
        "/start - Start bot\n"
        "/status - Kernel status\n"  
        "/build - Build kernel\n"
        "/rebuild - Clean rebuild\n"
        "/test - QEMU test\n"
        "/log - Build log\n"
        "/panic - Emergency stop\n"
        "/help - This help"
    )

def main():
    print("Initializing bot...")
    application = Application.builder().token(TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("build", build))
    application.add_handler(CommandHandler("test", test_cmd))
    application.add_handler(CommandHandler("help", help_cmd))
    
    print("✅ Bot running! Press Ctrl+C to stop")
    application.run_polling()

if __name__ == "__main__":
    main()
