#!/usr/bin/env python3
"""
ECOS Telegram Bot - Build Controller
Monitors build status and sends updates via Telegram
"""

import os
import sys
import time
import subprocess
import json
from datetime import datetime

# Try to import telegram, install if missing
try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes
except ImportError:
    print("Installing python-telegram-bot...")
    subprocess.run([sys.executable, "-m", "pip", "install", "python-telegram-bot", "-q"])
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes

# Configuration
BOT_TOKEN_FILE = "/mnt/e/teddy-os-real/.agent_bridge/telegram_token.txt"
BUILD_DIR = "/mnt/e/teddy-os-real"
CHAT_ID_FILE = "/mnt/e/teddy-os-real/.agent_bridge/telegram_chat_id.txt"

def get_token():
    """Read bot token from file"""
    try:
        with open(BOT_TOKEN_FILE, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return None

def get_chat_id():
    """Read authorized chat ID"""
    try:
        with open(CHAT_ID_FILE, 'r') as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return None

def save_chat_id(chat_id):
    """Save authorized chat ID"""
    with open(CHAT_ID_FILE, 'w') as f:
        f.write(str(chat_id))

# Command handlers
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    chat_id = update.effective_chat.id
    save_chat_id(chat_id)
    
    await update.message.reply_text(
        "🔧 ECOS Kernel Bot Online\n\n"
        "Commands:\n"
        "/build - Build kernel\n"
        "/status - Check status\n"
        "/test - Run QEMU test\n"
        "/log - View build log\n"
        "/rebuild - Clean rebuild\n\n"
        "Your chat is now authorized."
    )

async def build(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Build kernel"""
    await update.message.reply_text("🔨 Starting kernel build...")
    
    # Run build in WSL
    result = subprocess.run(
        ["wsl", "bash", "-c", 
         f"cd {BUILD_DIR} && export PATH=/usr/local/bin:/usr/bin:$PATH && make clean && make"],
        capture_output=True,
        text=True,
        timeout=300
    )
    
    if result.returncode == 0:
        # Check if kernel.elf was created
        check = subprocess.run(
            ["wsl", "bash", "-c", f"ls -lh {BUILD_DIR}/build/kernel.elf"],
            capture_output=True,
            text=True
        )
        if check.returncode == 0:
            await update.message.reply_text(f"✅ Build SUCCESS\n\n{check.stdout[:500]}")
        else:
            await update.message.reply_text("⚠️ Build finished but kernel.elf not found")
    else:
        # Send last 1000 chars of error
        error = result.stderr[-1000:] if result.stderr else result.stdout[-1000:]
        await update.message.reply_text(f"❌ Build FAILED\n\n```\n{error}\n```", parse_mode='Markdown')

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check build status"""
    # Check kernel.elf
    check = subprocess.run(
        ["wsl", "bash", "-c", f"ls -lh {BUILD_DIR}/build/kernel.elf 2>/dev/null || echo 'NOT BUILT'"],
        capture_output=True,
        text=True
    )
    
    if "NOT BUILT" in check.stdout:
        await update.message.reply_text("📦 Kernel: NOT BUILT\n\nRun /build to compile")
    else:
        # Get git status
        git = subprocess.run(
            ["wsl", "bash", "-c", f"cd {BUILD_DIR} && git log --oneline -1 2>/dev/null || echo 'No git'"],
            capture_output=True,
            text=True
        )
        await update.message.reply_text(f"📦 Kernel Status:\n\n{check.stdout}\nCommit: {git.stdout[:100]}")

async def test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Run QEMU test"""
    await update.message.reply_text("🚀 Starting QEMU test (10 sec)...")
    
    # Run QEMU test
    result = subprocess.run(
        ["wsl", "bash", "-c",
         f"cd {BUILD_DIR} && timeout 10 qemu-system-x86_64 -kernel build/kernel.elf -serial stdio -m 256M -no-reboot -display none 2>&1 || true"],
        capture_output=True,
        text=True,
        timeout=15
    )
    
    output = result.stdout[-2000:] if result.stdout else "No output"
    await update.message.reply_text(f"🖥️ QEMU Output:\n\n```\n{output}\n```", parse_mode='Markdown')

async def log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """View build log"""
    try:
        with open(f"{BUILD_DIR}/build/build_log.txt", 'r') as f:
            log_content = f.read()[-3000:]  # Last 3000 chars
        await update.message.reply_text(f"📋 Build Log:\n\n```\n{log_content}\n```", parse_mode='Markdown')
    except FileNotFoundError:
        await update.message.reply_text("📋 No build log found. Run /build first.")

async def rebuild(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Clean rebuild"""
    await update.message.reply_text("🧹 Clean rebuilding...")
    await build(update, context)

async def panic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Emergency stop"""
    await update.message.reply_text("🛑 EMERGENCY STOP\n\nKilling all QEMU and build processes...")
    subprocess.run(["wsl", "bash", "-c", "pkill -9 qemu; pkill -9 make; pkill -9 clang"])
    await update.message.reply_text("✅ All processes killed")

def main():
    token = get_token()
    if not token:
        print(f"ERROR: Bot token not found!")
        print(f"Create file: {BOT_TOKEN_FILE}")
        print(f"Paste your BotFather token inside")
        sys.exit(1)
    
    print(f"🤖 ECOS Telegram Bot starting...")
    print(f"Token loaded: {token[:10]}...")
    
    # Create application
    application = Application.builder().token(token).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("build", build))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("test", test))
    application.add_handler(CommandHandler("log", log))
    application.add_handler(CommandHandler("rebuild", rebuild))
    application.add_handler(CommandHandler("panic", panic))
    
    # Start bot
    print("✅ Bot is running. Press Ctrl+C to stop.")
    application.run_polling()

if __name__ == "__main__":
    main()
