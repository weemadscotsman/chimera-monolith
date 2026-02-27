#!/usr/bin/env python3
"""Start MoldySpot Gateway - Fixed Version"""
import os
import sys
import uvicorn
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Verify OpenRouter key is set
or_key = os.getenv('OPENROUTER_API_KEY', '')
if not or_key or 'INVALID' in or_key:
    print("[ERROR] OPENROUTER_API_KEY not set or invalid!")
    print("        Please check your .env file")
    sys.exit(1)

print("[OK] OpenRouter API key found")

# Start server
print("\n[STARTING] MoldySpot Gateway v2.0...")
print("   URL: http://localhost:7345")
print("   API Key:", os.getenv('MOLDYSPOT_API_KEY', 'moldy-local-dev-key-12345')[:20] + "...")
print("   Models: OpenRouter (40+ free models)")
print("   Press Ctrl+C to stop\n")

sys.path.insert(0, str(Path(__file__).parent))

uvicorn.run(
    "gateway.main:app",
    host="0.0.0.0",
    port=7345,
    reload=False,
    log_level="info"
)
