#!/usr/bin/env python3
"""
MoldySpot v2.0 - FREE ONLY MODE
No paid APIs! Ollama local models only.
"""
import sys
import os
import uvicorn
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

print("""
============================================================
                    FREE ONLY MODE
       No API costs! Running on local Ollama models.
============================================================
""")

# Check Ollama is available
import requests
try:
    resp = requests.get('http://localhost:11434/api/tags', timeout=5)
    if resp.status_code == 200:
        models = resp.json().get('models', [])
        print(f"[OK] Ollama running with {len(models)} models")
        for m in models[:5]:
            print(f"     - {m.get('name', 'unknown')}")
    else:
        print("[ERROR] Ollama not responding correctly")
        print("        Run: python setup_ollama.py")
        sys.exit(1)
except Exception as e:
    print(f"[ERROR] Cannot connect to Ollama: {e}")
    print("""
    Ollama is required for FREE mode!
    
    To install:
    1. Download from https://ollama.com
    2. Run installer
    3. Or run: python setup_ollama.py
    
    To start Ollama:
    ollama serve
    """)
    sys.exit(1)

# Block any paid API keys from being used
print("\n[SAFETY] Blocking all paid API providers...")
os.environ['OPENROUTER_API_KEY'] = 'BLOCKED-FREE-MODE'
os.environ['ANTHROPIC_API_KEY'] = 'BLOCKED-FREE-MODE'
os.environ['OPENAI_API_KEY'] = 'BLOCKED-FREE-MODE'
os.environ['KIMI_API_KEY'] = 'BLOCKED-FREE-MODE'
os.environ['GOOGLE_API_KEY'] = 'BLOCKED-FREE-MODE'

print("[OK] Paid providers blocked")
print("[OK] Only Ollama (local) models will be used")

print("""
============================================================
[STARTING] MoldySpot Gateway v2.0 (FREE ONLY)
   URL: http://localhost:7345
   Models: Ollama local only (FREE)
   Press Ctrl+C to stop
============================================================
""")

sys.path.insert(0, str(Path(__file__).parent))

uvicorn.run(
    "gateway.main:app",
    host="0.0.0.0",
    port=7345,
    reload=False,
    log_level="info"
)
