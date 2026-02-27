"""
SPENDING PROTECTION - HARD STOPS
Never lose money to buggy code again!
"""
import os
import sys
from datetime import datetime

# HARD LIMITS - ZERO TOLERANCE
MAX_DAILY_SPEND = 0.00  # $0.00 - NO SPENDING ALLOWED
BLOCKED_PROVIDERS = [
    'anthropic',
    'openai', 
    'openrouter',
    'kimi',
    'moonshot',
    'google',
    'gemini',
    'claude',
    'gpt',
]

class SpendingBlocker:
    """Blocks all spending - ZERO tolerance"""
    
    _instance = None
    _blocked = True  # Default to BLOCKED
    _call_count = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def block_all(cls):
        """Emergency block all spending"""
        cls._blocked = True
        print("[SPENDING BLOCKER] ALL API CALLS BLOCKED")
        
    @classmethod  
    def allow_only_free(cls):
        """Allow only free local models"""
        cls._blocked = False
        print("[SPENDING BLOCKER] Only free local models allowed")
    
    @classmethod
    def check_request(cls, provider: str, model: str = None) -> bool:
        """
        Check if request is allowed
        Returns False if blocked, True if allowed
        """
        provider_lower = provider.lower()
        
        # Check against blocked list
        for blocked in BLOCKED_PROVIDERS:
            if blocked in provider_lower:
                print(f"[SPENDING BLOCKER] BLOCKED: {provider} is a paid provider!")
                print(f"[SPENDING BLOCKER] Your money is safe - call rejected")
                return False
        
        # Only allow ollama
        if 'ollama' not in provider_lower:
            print(f"[SPENDING BLOCKER] BLOCKED: Unknown provider {provider}")
            return False
            
        return True
    
    @classmethod
    def get_stats(cls) -> dict:
        """Get blocking stats"""
        return {
            'blocked_providers': BLOCKED_PROVIDERS,
            'total_blocked': sum(cls._call_count.get(p, 0) for p in BLOCKED_PROVIDERS),
            'mode': 'BLOCK_ALL' if cls._blocked else 'FREE_ONLY'
        }

# Auto-block on import
SpendingBlocker.block_all()

# Monkey-patch to block at the lowest level
_original_import = __builtins__.__import__ if hasattr(__builtins__, '__import__') else __builtins__['__import__']

def _blocking_import(name, *args, **kwargs):
    """Block imports of paid API clients"""
    blocked_modules = [
        'anthropic',
        'openai', 
        'google.generativeai',
        'openrouter',
    ]
    for blocked in blocked_modules:
        if blocked in name.lower():
            print(f"[SPENDING BLOCKER] BLOCKED import: {name}")
            print(f"[SPENDING BLOCKER] This would cost you money!")
            raise ImportError(f"Module {name} blocked - would cost money!")
    return _original_import(name, *args, **kwargs)

# Install the blocker
if hasattr(__builtins__, '__import__'):
    __builtins__.__import__ = _blocking_import
else:
    __builtins__['__import__'] = _blocking_import

print("[SPENDING BLOCKER] Loaded - Your wallet is protected!")
