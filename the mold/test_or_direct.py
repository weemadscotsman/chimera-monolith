#!/usr/bin/env python3
"""Test OpenRouter directly through the router"""
import asyncio
import sys
import os
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, '.')

async def test():
    from gateway.core.model_router import MultiModelRouter
    
    print("Creating router...")
    router = MultiModelRouter()
    
    print(f"\nModels available: {len(router.models)}")
    
    # Test with specific OpenRouter model
    messages = [{'role': 'user', 'content': 'Say "OpenRouter works!"'}]
    
    print("\nTesting route_request with openrouter/deepseek-r1...")
    try:
        result = await router.route_request(
            messages=messages,
            preferred_model='openrouter/deepseek-r1',
            temperature=0.7,
            max_tokens=100
        )
        
        if result['success']:
            print(f"[SUCCESS] Model: {result['model']}")
            print(f"Response: {result['response']['content'][:200]}")
        else:
            print(f"[FAILED] {result['error']}")
            print(f"Attempted: {result.get('attempted', [])}")
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    asyncio.run(test())
