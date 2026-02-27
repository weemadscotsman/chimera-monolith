#!/usr/bin/env python3
"""Debug OpenRouter call"""
import asyncio
import aiohttp
import os
from dotenv import load_dotenv

load_dotenv()

async def test():
    key = os.getenv('OPENROUTER_API_KEY')
    print(f"Key: {key[:30]}...")
    
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://moldyspot.local',
        'X-Title': 'MoldySpot'
    }
    
    payload = {
        'model': 'deepseek/deepseek-r1-0528:free',
        'messages': [{'role': 'user', 'content': 'Say hi'}],
        'temperature': 0.7,
        'max_tokens': 50
    }
    
    print("\nCalling OpenRouter...")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                'https://openrouter.ai/api/v1/chat/completions',
                json=payload,
                headers=headers,
                timeout=30
            ) as resp:
                print(f"Status: {resp.status}")
                data = await resp.json()
                print(f"Response: {data}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

asyncio.run(test())
