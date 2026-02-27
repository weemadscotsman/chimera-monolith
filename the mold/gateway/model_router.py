"""
Model Router - Multi-Provider LLM with Smart Fallbacks
FREE ONLY VERSION - Ollama only, no paid APIs
"""
import os
import json
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any, AsyncGenerator
from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass
class ModelConfig:
    provider: str
    model_id: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    rpm: int = 1000
    rpd: int = 100000
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    is_free_tier: bool = True
    priority: int = 1
    description: str = ""

class MultiModelRouter:
    """FREE ONLY - Ollama local models only."""

    def __init__(self):
        self.models: Dict[str, ModelConfig] = {}
        self.usage_stats: Dict[str, Dict] = {}
        self.health_status: Dict[str, bool] = {}
        self._init_models()

    def _init_models(self):
        """Initialize ONLY free local models"""
        
        # OLLAMA ONLY - FREE LOCAL MODELS
        ollama_url = os.getenv('OLLAMA_URL', 'http://localhost:11434')
        
        self.models['ollama/llama3.2'] = ModelConfig(
            provider='ollama',
            model_id='llama3.2',
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free_tier=True, priority=1,
            description="Llama 3.2 - Free local model"
        )
        
        self.models['ollama/llama3.1'] = ModelConfig(
            provider='ollama',
            model_id='llama3.1',
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free_tier=True, priority=2,
            description="Llama 3.1 - Free local model"
        )
        
        self.models['ollama/phi3'] = ModelConfig(
            provider='ollama',
            model_id='phi3',
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free_tier=True, priority=3,
            description="Phi-3 - Free local model"
        )
        
        self.models['ollama/mistral'] = ModelConfig(
            provider='ollama',
            model_id='mistral',
            base_url=ollama_url,
            rpm=1000, rpd=100000,
            is_free_tier=True, priority=4,
            description="Mistral - Free local model"
        )

        # Initialize usage tracking
        for model_id in self.models:
            self.usage_stats[model_id] = {
                'calls_today': 0,
                'calls_this_minute': 0,
                'last_call': None,
                'tokens_input': 0,
                'tokens_output': 0,
                'errors': 0
            }
            self.health_status[model_id] = True
        
        print(f"[MODEL ROUTER] FREE ONLY MODE - {len(self.models)} Ollama models loaded")

    async def route_request(self, messages: List[Dict], preferred_model: str = None,
                           budget_priority: bool = False, **kwargs) -> Dict:
        """Route request to Ollama only - FREE"""
        candidates = []

        if preferred_model and preferred_model in self.models:
            candidates.append(preferred_model)

        # Sort by priority
        model_list = sorted(self.models.items(), key=lambda x: x[1].priority)
        candidates.extend([m[0] for m in model_list if m[0] not in candidates])

        if not candidates:
            return {
                'success': False,
                'error': 'No Ollama models available. Install Ollama: https://ollama.com',
                'attempted': []
            }

        last_error = None
        for model_id in candidates:
            if not self._check_available(model_id):
                continue

            try:
                self._record_attempt(model_id)
                response = await self._call_ollama(model_id, messages, **kwargs)
                self._record_success(model_id, response.get('usage', {}))
                return {
                    'success': True,
                    'model': model_id,
                    'response': response,
                    'fallback_used': model_id != preferred_model
                }
            except Exception as e:
                self._record_error(model_id, str(e))
                last_error = e
                continue

        return {
            'success': False,
            'error': f"All models failed. Last error: {last_error}",
            'attempted': candidates
        }

    async def _call_ollama(self, model_id: str, messages: List[Dict], 
                          temperature: float = 0.7, max_tokens: int = 2000) -> Dict:
        """Call local Ollama - FREE"""
        config = self.models[model_id]

        formatted_msgs = []
        for m in messages:
            role = m['role']
            if role not in ['system', 'user', 'assistant']:
                role = 'user'
            formatted_msgs.append({
                'role': role,
                'content': m['content']
            })

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{config.base_url}/api/chat',
                json={
                    'model': config.model_id,
                    'messages': formatted_msgs,
                    'stream': False,
                    'options': {
                        'temperature': temperature,
                        'num_predict': max_tokens
                    }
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

    def _check_available(self, model_id: str) -> bool:
        """Check if model is available"""
        if model_id not in self.models:
            return False

        config = self.models[model_id]
        stats = self.usage_stats[model_id]
        now = datetime.now()

        if stats['calls_today'] >= config.rpd:
            return False

        if stats['last_call']:
            elapsed = (now - stats['last_call']).total_seconds()
            min_interval = 60.0 / config.rpm
            if elapsed < min_interval:
                return False

        return self.health_status.get(model_id, True)

    def _record_attempt(self, model_id: str):
        """Record attempt to use model"""
        now = datetime.now()
        stats = self.usage_stats[model_id]
        stats['last_call'] = now
        stats['calls_this_minute'] += 1

        if 'last_day' not in stats:
            stats['last_day'] = now.date()
        elif now.date() != stats['last_day']:
            stats['calls_today'] = 0
            stats['last_day'] = now.date()

        stats['calls_today'] += 1

    def _record_success(self, model_id: str, usage: Dict):
        """Record successful call"""
        stats = self.usage_stats[model_id]
        stats['tokens_input'] += usage.get('input_tokens', 0)
        stats['tokens_output'] += usage.get('output_tokens', 0)

    def _record_error(self, model_id: str, error: str):
        """Record error"""
        self.usage_stats[model_id]['errors'] += 1
        if self.usage_stats[model_id]['errors'] > 5:
            self.health_status[model_id] = False

    async def quick_call(self, prompt: str, model: str = None, fast: bool = False) -> str:
        """Simplified interface for quick calls"""
        messages = [{'role': 'user', 'content': prompt}]

        result = await self.route_request(
            messages,
            preferred_model=model,
            max_tokens=500 if fast else 2000
        )

        if result['success']:
            return result['response']['content']
        else:
            return f"Error: {result['error']}"

    def get_usage_report(self) -> Dict:
        """Get usage statistics"""
        return {
            'by_model': self.usage_stats,
            'total_calls': sum(s['calls_today'] for s in self.usage_stats.values()),
            'total_tokens': sum(s['tokens_input'] + s['tokens_output'] for s in self.usage_stats.values()),
            'healthy_models': [m for m, h in self.health_status.items() if h]
        }

    def list_models(self) -> List[Dict]:
        """List all available models"""
        result = []
        for model_id, config in self.models.items():
            result.append({
                'id': model_id,
                'provider': config.provider,
                'model_id': config.model_id,
                'free': config.is_free_tier,
                'priority': config.priority,
                'description': config.description
            })
        return sorted(result, key=lambda x: (x['priority'], x['id']))

    def reload_models(self):
        """Reload models"""
        self.models.clear()
        self.usage_stats.clear()
        self.health_status.clear()
        self._init_models()
        return {'models_loaded': len(self.models), 'available': list(self.models.keys())}
