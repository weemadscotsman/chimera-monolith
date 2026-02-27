#!/usr/bin/env python3
"""Test API keys for MoldySpot"""
import os
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

async def test_openrouter():
    """Test OpenRouter API key"""
    key = os.getenv('OPENROUTER_API_KEY')
    print(f"\n[KEY] OpenRouter API Key: {key[:20]}..." if key else "[KEY] NOT SET")
    
    if not key:
        return False
        
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://moldyspot.local',
        'X-Title': 'MoldySpot Test'
    }
    
    payload = {
        'model': 'deepseek/deepseek-r1-0528:free',
        'messages': [{'role': 'user', 'content': 'Say "OpenRouter is working!"'}],
        'max_tokens': 50
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                'https://openrouter.ai/api/v1/chat/completions',
                json=payload,
                headers=headers,
                timeout=30
            ) as resp:
                data = await resp.json()
                
                if resp.status == 200:
                    content = data['choices'][0]['message']['content']
                    print(f"[OK] OpenRouter WORKING!")
                    print(f"     Response: {content[:100]}...")
                    return True
                else:
                    print(f"[FAIL] OpenRouter FAILED: {resp.status}")
                    print(f"       Error: {data}")
                    return False
    except Exception as e:
        print(f"[ERROR] OpenRouter: {e}")
        return False

async def test_kimi():
    """Test Kimi API key"""
    key = os.getenv('KIMI_API_KEY')
    print(f"\n[KEY] Kimi API Key: {key[:20]}..." if key else "[KEY] NOT SET")
    
    if not key:
        return False
        
    try:
        import openai
        client = openai.AsyncOpenAI(
            api_key=key,
            base_url='https://api.moonshot.cn/v1'
        )
        
        response = await client.chat.completions.create(
            model='kimi-k1.5',
            messages=[{'role': 'user', 'content': 'Say "Kimi is working!"'}],
            max_tokens=50
        )
        
        content = response.choices[0].message.content
        print(f"[OK] Kimi WORKING!")
        print(f"     Response: {content[:100]}...")
        return True
        
    except Exception as e:
        print(f"[ERROR] Kimi: {e}")
        return False

async def main():
    print("="*60)
    print("Testing MoldySpot API Keys")
    print("="*60)
    
    or_working = await test_openrouter()
    kimi_working = await test_kimi()
    
    print("\n" + "="*60)
    print("RESULTS:")
    print(f"   OpenRouter: {'WORKING' if or_working else 'FAILED'}")
    print(f"   Kimi: {'WORKING' if kimi_working else 'FAILED'}")
    print("="*60)
    
    if or_working:
        print("\n[OK] You can use OpenRouter models!")
        print("     Recommended: openrouter/deepseek-r1")
    elif kimi_working:
        print("\n[OK] You can use Kimi models!")
        print("     Recommended: kimi/k25")
    else:
        print("\n[FAIL] NO WORKING API KEYS FOUND!")
        print("       Please check your .env file")

if __name__ == '__main__':
    asyncio.run(main())
