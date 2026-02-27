"""
Model Router - FREE ONLY VERSION
NO PAID APIs - Only Ollama (local) models
HARD BLOCK on any paid provider request
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from safety_spending import SpendingBlocker
import os
import json
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any, AsyncGenerator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

class Provider(Enum):
    OLLAMA = "ollama"
    # NO OTHER PROVIDERS - FREE ONLY

@dataclass
class ModelConfig:
    provider: Provider
    model_id: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    rpm: int = 1000
    rpd: int = 100000
    cost_input: float = 0.0
    cost_output: float = 0.0
    is_free: bool = True
    priority: int = 1
    supports_streaming: bool = True
    context_window: int = 4096
    description: str = ""

@dataclass
class UsageStats:
    calls_today: int = 0
    calls_minute: int = 0
    tokens_input: int = 0
    tokens_output: int = 0
    errors: int = 0
    last_call: Optional[datetime] = None
    last_reset: datetime = field(default_factory=datetime.now)

class MultiModelRouter:
    """FREE ONLY - Local Ollama models only. NO PAID APIs."""
    
    def __init__(self):
        self.models: Dict[str, ModelConfig] = {}
        self.usage: Dict[str, UsageStats] = {}
        self.health: Dict[str, bool] = {}
        self._init_models()
    
    def _init_models(self):
        """Initialize ONLY free local models"""
        
        # ===================================================================
        # OLLAMA - FREE LOCAL MODELS ONLY
        # ===================================================================
        ollama_url = os.getenv('OLLAMA_URL', 'http://localhost:11434')
        
        # Try to detect what models are available
        self._add_model("ollama/llama3.2", ModelConfig(
            provider=Provider.OLLAMA,
            model_id="llama3.2",
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free=True, priority=1, supports_streaming=True,
            context_window=128000,
            description="Llama 3.2 - Free local model"
        ))
        
        self._add_model("ollama/llama3.1", ModelConfig(
            provider=Provider.OLLAMA,
            model_id="llama3.1",
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free=True, priority=2, supports_streaming=True,
            context_window=128000,
            description="Llama 3.1 - Free local model"
        ))
        
        self._add_model("ollama/phi3", ModelConfig(
            provider=Provider.OLLAMA,
            model_id="phi3",
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free=True, priority=3, supports_streaming=True,
            context_window=128000,
            description="Phi-3 - Free local model"
        ))
        
        self._add_model("ollama/mistral", ModelConfig(
            provider=Provider.OLLAMA,
            model_id="mistral",
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free=True, priority=4, supports_streaming=True,
            context_window=32000,
            description="Mistral - Free local model"
        ))
        
        self._add_model("ollama/gemma2", ModelConfig(
            provider=Provider.OLLAMA,
            model_id="gemma2",
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free=True, priority=5, supports_streaming=True,
            context_window=8000,
            description="Gemma 2 - Free local model"
        ))
        
        # PAID PROVIDERS DISABLED
        print("[MODEL ROUTER] FREE ONLY MODE - Ollama local models only")
        print(f"[MODEL ROUTER] Loaded {len(self.models)} free local models")
    
    def _add_model(self, name: str, config: ModelConfig):
        """Add a model to the router"""
        self.models[name] = config
        self.usage[name] = UsageStats()
        self.health[name] = True
    
    def _check_available(self, model_name: str) -> bool:
        """Check if model is available"""
        if model_name not in self.models:
            return False
        
        config = self.models[model_name]
        stats = self.usage[model_name]
        now = datetime.now()
        
        # Reset minute counter if needed
        if now - stats.last_reset > timedelta(minutes=1):
            stats.calls_minute = 0
            stats.last_reset = now
        
        # Check limits
        if stats.calls_today >= config.rpd:
            return False
        if stats.calls_minute >= config.rpm:
            return False
        
        return self.health.get(model_name, True)
    
    def _get_candidates(self, preferred: Optional[str] = None, budget: bool = False) -> List[str]:
        """Get sorted list of candidate models"""
        candidates = []
        
        if preferred and preferred in self.models:
            candidates.append(preferred)
        
        # Sort by priority
        model_items = sorted(self.models.items(), key=lambda x: x[1].priority)
        
        for name, _ in model_items:
            if name not in candidates and self._check_available(name):
                candidates.append(name)
        
        return candidates
    
    def _record_usage(self, model_name: str, input_tokens: int = 0, output_tokens: int = 0, error: bool = False):
        """Record usage statistics"""
        stats = self.usage[model_name]
        stats.calls_today += 1
        stats.calls_minute += 1
        stats.last_call = datetime.now()
        stats.tokens_input += input_tokens
        stats.tokens_output += output_tokens
        if error:
            stats.errors += 1
    
    async def route_request(self, messages: List[Dict], preferred_model: Optional[str] = None,
                           temperature: float = 0.7, max_tokens: int = 2000,
                           budget_priority: bool = False) -> Dict:
        """Route request to best available model - FREE ONLY"""
        # SPENDING PROTECTION - Check preferred model first
        if preferred_model and not preferred_model.startswith('ollama/'):
            print(f"[SPENDING BLOCK] BLOCKED request for paid model: {preferred_model}")
            return {
                'success': False,
                'error': f'SPENDING BLOCKED: {preferred_model} is not free! Use ollama/* models only.',
                'attempted': []
            }
        
        candidates = self._get_candidates(preferred_model, budget_priority)
        
        if not candidates:
            return {
                'success': False,
                'error': 'No Ollama models available. Please install Ollama and pull a model: ollama pull llama3.2',
                'attempted': []
            }
        
        last_error = None
        for model_name in candidates:
            try:
                config = self.models[model_name]
                
                if config.provider == Provider.OLLAMA:
                    result = await self._call_ollama(config, messages, temperature, max_tokens)
                else:
                    # This should never happen in FREE ONLY mode
                    return {
                        'success': False,
                        'error': f'PAID PROVIDER BLOCKED: {config.provider}',
                        'attempted': candidates
                    }
                
                self._record_usage(model_name, 
                    result.get('usage', {}).get('input_tokens', 0),
                    result.get('usage', {}).get('output_tokens', 0)
                )
                
                return {
                    'success': True,
                    'model': model_name,
                    'response': result,
                    'fallback_used': model_name != preferred_model
                }
                
            except Exception as e:
                last_error = e
                self._record_usage(model_name, error=True)
                continue
        
        return {
            'success': False,
            'error': f'All models failed. Last error: {last_error}',
            'attempted': candidates
        }
    
    async def stream_request(self, messages: List[Dict], preferred_model: Optional[str] = None,
                            temperature: float = 0.7, max_tokens: int = 2000) -> AsyncGenerator[Dict, None]:
        """Stream response from model - FREE ONLY"""
        candidates = self._get_candidates(preferred_model)
        
        for model_name in candidates:
            config = self.models[model_name]
            if not config.supports_streaming:
                continue
            
            try:
                if config.provider == Provider.OLLAMA:
                    async for chunk in self._stream_ollama(config, messages, temperature, max_tokens):
                        yield chunk
                    return
            except Exception as e:
                continue
        
        yield {'error': 'No Ollama models available. Install Ollama: https://ollama.com'}
    
    async def _call_ollama(self, config: ModelConfig, messages: List[Dict],
                         temperature: float, max_tokens: int) -> Dict:
        """Call local Ollama - FREE"""
        formatted = []
        for m in messages:
            role = m['role'] if m['role'] in ['system', 'user', 'assistant'] else 'user'
            formatted.append({'role': role, 'content': m['content']})
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{config.base_url}/api/chat',
                json={
                    'model': config.model_id,
                    'messages': formatted,
                    'stream': False,
                    'options': {'temperature': temperature, 'num_predict': max_tokens}
                },
                timeout=aiohttp.ClientTimeout(total=120)
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise Exception(f'Ollama error {resp.status}: {text[:200]}')
                
                data = await resp.json()
                return {
                    'content': data['message']['content'],
                    'usage': {'input_tokens': 0, 'output_tokens': 0}
                }
    
    async def _stream_ollama(self, config: ModelConfig, messages: List[Dict],
                            temperature: float, max_tokens: int) -> AsyncGenerator[Dict, None]:
        """Stream from Ollama - FREE"""
        formatted = [{'role': m['role'], 'content': m['content']} 
                     for m in messages if m['role'] in ['system', 'user', 'assistant']]
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{config.base_url}/api/chat',
                json={
                    'model': config.model_id,
                    'messages': formatted,
                    'stream': True,
                    'options': {'temperature': temperature, 'num_predict': max_tokens}
                },
                timeout=aiohttp.ClientTimeout(total=120)
            ) as resp:
                async for line in resp.content:
                    if line:
                        try:
                            data = json.loads(line)
                            if 'message' in data and 'content' in data['message']:
                                yield {'chunk': data['message']['content']}
                        except:
                            pass
    
    async def _reenable_after(self, model_name: str, seconds: int):
        """Re-enable a model after cooldown"""
        await asyncio.sleep(seconds)
        self.health[model_name] = True
        self.usage[model_name].errors = 0
    
    def get_usage_report(self) -> Dict:
        """Get usage statistics"""
        return {
            'models': {
                name: {
                    'calls_today': stats.calls_today,
                    'tokens_input': stats.tokens_input,
                    'tokens_output': stats.tokens_output,
                    'errors': stats.errors,
                    'healthy': self.health.get(name, True)
                }
                for name, stats in self.usage.items()
            },
            'total_calls': sum(s.calls_today for s in self.usage.values()),
            'total_tokens': sum(s.tokens_input + s.tokens_output for s in self.usage.values()),
            'available_models': [m for m, h in self.health.items() if h]
        }
