#!/usr/bin/env python3
"""LLM Bridge - Simplified OpenRouter Interface for MoldySpot"""
import os
import httpx
from pathlib import Path

# Use OpenRouter by default with free model
MODEL = "deepseek/deepseek-r1-0528:free"
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()

SOUL_PATH = Path("memory/soul.md")
SOUL = SOUL_PATH.read_text(encoding="utf-8") if SOUL_PATH.exists() else "You are MoldySpot. Be direct."

async def handle_chat(payload: dict):
    """Handle chat request via OpenRouter"""
    msg = payload.get("message", "")
    if not msg:
        return {"response": ""}

    if not OPENROUTER_KEY:
        return {"response": "ERROR: No OpenRouter API key configured. Add OPENROUTER_API_KEY to .env"}

    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:7345",
        "X-Title": "MoldySpot"
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": SOUL},
                        {"role": "user", "content": msg}
                    ],
                    "max_tokens": 2000,
                    "temperature": 0.7
                }
            )
        
        if r.status_code != 200:
            return {"response": f"API Error {r.status_code}: {r.text[:200]}"}
            
        try:
            data = r.json()
        except Exception:
            return {"response": "Error: Invalid JSON response from API"}

        if "choices" in data and data["choices"]:
            return {"response": data["choices"][0]["message"]["content"]}
        if "error" in data:
            return {"response": f"API Error: {data['error']}"}
        return {"response": f"Unexpected response: {str(data)[:200]}"}

    except httpx.TimeoutException:
        return {"response": "Error: Request timed out. Model may be busy."}
    except Exception as e:
        return {"response": f"Error: {str(e)}"}


async def handle_chat_stream(payload: dict):
    """Stream chat response via OpenRouter"""
    msg = payload.get("message", "")
    if not msg:
        return

    if not OPENROUTER_KEY:
        yield "ERROR: No OpenRouter API key configured."
        return

    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:7345",
        "X-Title": "MoldySpot"
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream(
                "POST",
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": SOUL},
                        {"role": "user", "content": msg}
                    ],
                    "max_tokens": 2000,
                    "temperature": 0.7,
                    "stream": True
                }
            ) as r:
                if r.status_code != 200:
                    yield f"Error: API returned {r.status_code}"
                    return
                    
                async for line in r.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        try:
                            import json
                            chunk = json.loads(data)
                            if chunk.get("choices") and chunk["choices"][0].get("delta", {}).get("content"):
                                yield chunk["choices"][0]["delta"]["content"]
                        except:
                            pass
    except Exception as e:
        yield f"Error: {str(e)}"
