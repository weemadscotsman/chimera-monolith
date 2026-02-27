import os
import httpx
from pathlib import Path
from dotenv import load_dotenv
from memory.models import DEFAULT_FREE_MODEL

# Load local env file
load_dotenv(Path(__file__).parent.parent / ".env.local")

MODEL = DEFAULT_FREE_MODEL
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()

# Moonshot AI / Kimi Configuration
MOONSHOT_KEY = os.getenv("MOONSHOT_API_KEY", "").strip()
MOONSHOT_URL = os.getenv("KIMI_BASE_URL", "https://api.kimi.com/coding/v1")
MOONSHOT_MODEL = "kimi-k2-5"

SOUL_PATH = Path("memory/soul.md")
SOUL = SOUL_PATH.read_text(encoding="utf-8") if SOUL_PATH.exists() else "You are MoltBot. Be direct."

async def handle_chat(payload: dict):
    msg = payload.get("message", "")
    if not msg:
        return {"response": ""}
    
    # Priority: Ollama (local) > OpenRouter (if key available)
    # Note: Kimi API key is CLI-only (kimi cli), not for direct API use
    return await _call_ollama(msg)

async def _call_moonshot(msg: str) -> dict:
    """Call Moonshot AI (Kimi) API"""
    headers = {
        "Authorization": f"Bearer {MOONSHOT_KEY}",
        "Content-Type": "application/json"
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                f"{MOONSHOT_URL}/chat/completions",
                headers=headers,
                json={
                    "model": MOONSHOT_MODEL,
                    "messages": [
                        {"role": "system", "content": SOUL},
                        {"role": "user", "content": msg}
                    ],
                    "max_tokens": 800,
                    "temperature": 0.7
                }
            )
        
        data = r.json()
        
        if "choices" in data and data["choices"]:
            return {"response": data["choices"][0]["message"]["content"], "model": MOONSHOT_MODEL}
        if "error" in data:
            return {"response": f"Moonshot error: {data['error']}", "model": "error"}
        return {"response": "Unknown model response from Moonshot.", "model": "unknown"}
        
    except Exception as e:
        return {"response": f"Moonshot error: {str(e)}", "model": "error"}

async def _call_ollama(msg: str) -> dict:
    """Call local Ollama instance (primary)"""
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": "qwen2.5-coder:7b",  # Good coding model
                    "messages": [
                        {"role": "system", "content": SOUL},
                        {"role": "user", "content": msg}
                    ],
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "num_predict": 800
                    }
                }
            )
        
        data = r.json()
        
        if "message" in data:
            return {"response": data["message"]["content"], "model": "qwen2.5-coder:7b"}
        return {"response": "No response from Ollama", "model": "error"}
        
    except Exception as e:
        return {"response": f"Ollama error: {str(e)}", "model": "error"}

async def _call_openrouter(msg: str) -> dict:
    """Call OpenRouter API (fallback)"""
    headers = {
        "HTTP-Referer": "http://localhost:7345",
        "X-Title": "MoltBot"
    }
    if OPENROUTER_KEY and OPENROUTER_KEY != "YOUR_KEY_HERE":
        headers["Authorization"] = f"Bearer {OPENROUTER_KEY}"
    else:
        return {"response": "No OpenRouter API key configured", "model": "error"}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": SOUL},
                        {"role": "user", "content": msg}
                    ],
                    "max_tokens": 800
                }
            )
        try:
            data = r.json()
        except Exception:
            return {"response": "Model returned non-JSON error."}

        if "choices" in data:
            return {"response": data["choices"][0]["message"]["content"]}
        if "error" in data:
            return {"response": f"Model error: {data['error']}"}
        return {"response": "Unknown model response."}

    except Exception as e:
        return {"response": f"Runtime error: {str(e)}"}
