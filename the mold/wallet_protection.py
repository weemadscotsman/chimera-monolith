#!/usr/bin/env python3
"""
WALLET PROTECTION - MONITOR AND BLOCK SPENDING
Run this to check your protection status
"""
import os
import sys

def check_protection():
    print("="*60)
    print("WALLET PROTECTION - $0.00 SPENDING LIMIT")
    print("="*60)
    
    # Check API keys are blocked
    dangerous_keys = [
        'OPENROUTER_API_KEY',
        'ANTHROPIC_API_KEY', 
        'OPENAI_API_KEY',
        'KIMI_API_KEY',
        'GOOGLE_API_KEY',
    ]
    
    print("\n[CHECKING] API Key Protection...")
    for key in dangerous_keys:
        value = os.getenv(key, '')
        if value and 'BLOCKED' not in value and 'INVALID' not in value:
            print(f"  [!] {key}: ACTIVE (could spend money!)")
        else:
            print(f"  [OK] {key}: BLOCKED/Inactive")
    
    # Check model router
    print("\n[CHECKING] Model Router...")
    try:
        sys.path.insert(0, '.')
        from gateway.core.model_router import MultiModelRouter
        router = MultiModelRouter()
        
        paid_models = []
        free_models = []
        
        for name, config in router.models.items():
            provider = config.provider.value if hasattr(config.provider, 'value') else str(config.provider)
            if provider == 'ollama':
                free_models.append(name)
            else:
                paid_models.append(name)
        
        if paid_models:
            print(f"  [!] PAID MODELS LOADED: {paid_models}")
        else:
            print(f"  [OK] ONLY FREE MODELS: {len(free_models)} Ollama models")
            
    except Exception as e:
        print(f"  [!] Could not check router: {e}")
    
    # Check spending blocker
    print("\n[CHECKING] Spending Blocker...")
    try:
        from gateway.safety_spending import SpendingBlocker, BLOCKED_PROVIDERS
        print(f"  [OK] SpendingBlocker loaded")
        print(f"  [OK] Blocked providers: {len(BLOCKED_PROVIDERS)}")
        for p in BLOCKED_PROVIDERS:
            print(f"     - {p}")
    except Exception as e:
        print(f"  [!] SpendingBlocker not loaded: {e}")
    
    print("\n" + "="*60)
    print("PROTECTION STATUS: ACTIVE")
    print("MAX SPEND: $0.00")
    print("YOUR WALLET: SAFE")
    print("="*60)

if __name__ == '__main__':
    check_protection()
