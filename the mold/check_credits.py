#!/usr/bin/env python3
"""Check OpenRouter credits and usage"""
import os
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

async def check():
    key = os.getenv('OPENROUTER_API_KEY')
    if not key:
        print("No API key found!")
        return
    
    headers = {'Authorization': f'Bearer {key}'}
    
    async with aiohttp.ClientSession() as session:
        # Check credits
        async with session.get('https://openrouter.ai/api/v1/credits', headers=headers) as resp:
            print(f"Credits endpoint status: {resp.status}")
            if resp.status == 200:
                data = await resp.json()
                print(f"Credits data: {data}")
            else:
                text = await resp.text()
                print(f"Response: {text[:500]}")
        
        # Check usage/keys
        print("\n--- Checking API Key Info ---")
        async with session.get('https://openrouter.ai/api/v1/keys', headers=headers) as resp:
            print(f"Keys endpoint status: {resp.status}")
            if resp.status == 200:
                data = await resp.json()
                print(f"Keys data: {data}")
            else:
                text = await resp.text()
                print(f"Response: {text[:500]}")

asyncio.run(check())
