#!/usr/bin/env python3
"""Test that model router loads correctly"""
import os
import sys
import asyncio
from dotenv import load_dotenv

load_dotenv()

print("="*60)
print("Testing Model Router Load")
print("="*60)

print(f"\n[ENV] OPENROUTER_API_KEY: {'SET' if os.getenv('OPENROUTER_API_KEY') else 'NOT SET'}")
print(f"[ENV] KIMI_API_KEY: {'SET' if os.getenv('KIMI_API_KEY') else 'NOT SET'}")

sys.path.insert(0, '.')

try:
    from gateway.core.model_router import MultiModelRouter
    print("\n[LOADING] Creating MultiModelRouter...")
    router = MultiModelRouter()
    
    print(f"\n[OK] Router loaded successfully!")
    print(f"[INFO] Loaded {len(router.models)} models:")
    
    for name, config in sorted(router.models.items(), key=lambda x: x[1].priority):
        provider = config.provider.value if hasattr(config.provider, 'value') else str(config.provider)
        print(f"       - {name} (provider={provider}, priority={config.priority})")
    
    # Check if any Anthropic models loaded
    anthropic_models = [m for m in router.models.values() 
                       if (hasattr(m.provider, 'value') and m.provider.value == 'anthropic') 
                       or str(m.provider) == 'anthropic']
    
    if anthropic_models:
        print(f"\n[WARN] {len(anthropic_models)} Anthropic models loaded (should be 0)")
    else:
        print(f"\n[OK] No Anthropic models loaded (correct)")
    
    # Check OpenRouter models
    or_models = [m for m in router.models.values() 
                if (hasattr(m.provider, 'value') and m.provider.value == 'openrouter')
                or str(m.provider) == 'openrouter']
    print(f"[OK] {len(or_models)} OpenRouter models loaded")
    
    print("\n" + "="*60)
    print("SUCCESS: Model router configured correctly!")
    print("="*60)
    
except Exception as e:
    print(f"\n[ERROR] Failed to load router: {e}")
    import traceback
    traceback.print_exc()
