#!/usr/bin/env python3
"""Test the chat API endpoint"""
import os
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv('MOLDYSPOT_API_KEY', 'moldy-local-dev-key-12345')
BASE_URL = 'http://localhost:7345'

async def test_chat():
    """Test chat endpoint"""
    print("Testing chat endpoint...")
    
    headers = {
        'Authorization': f'Bearer {API_KEY}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'messages': [
            {'role': 'user', 'content': 'Say "MoldySpot is working!"'}
        ],
        'model': 'openrouter/deepseek-r1',
        'temperature': 0.7,
        'max_tokens': 100
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{BASE_URL}/api/chat',
                json=payload,
                headers=headers,
                timeout=120
            ) as resp:
                data = await resp.json()
                
                if resp.status == 200:
                    print(f"[OK] Chat working!")
                    print(f"     Model: {data.get('model', 'unknown')}")
                    print(f"     Response: {data.get('response', 'no response')[:150]}...")
                    return True
                else:
                    print(f"[FAIL] Status {resp.status}")
                    print(f"       Response: {data}")
                    return False
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

async def test_health():
    """Test health endpoint"""
    print("\nTesting health endpoint...")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'{BASE_URL}/health', timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"[OK] Gateway healthy")
                    print(f"     Models: {len(data.get('models', []))}")
                    print(f"     Version: {data.get('version')}")
                    return True
                else:
                    print(f"[FAIL] Status {resp.status}")
                    return False
    except Exception as e:
        print(f"[ERROR] {e}")
        print("     Is the server running? Start it with: python start.py")
        return False

async def main():
    print("="*60)
    print("Testing MoldySpot Chat API")
    print("="*60)
    
    health_ok = await test_health()
    if not health_ok:
        print("\n[FAIL] Gateway not running!")
        print("       Start the server first:")
        print("       python start.py")
        return
    
    chat_ok = await test_chat()
    
    print("\n" + "="*60)
    if chat_ok:
        print("[SUCCESS] Chat API is working!")
        print("          You can now use the web UI.")
    else:
        print("[FAIL] Chat API failed!")
        print("       Check logs: logs/gateway.log")
    print("="*60)

if __name__ == '__main__':
    asyncio.run(main())
