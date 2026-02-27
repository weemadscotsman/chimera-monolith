"""
Model Router - Multi-Provider LLM with Smart Fallbacks
Supports: Anthropic, OpenAI, Google (Gemini), OpenRouter, Ollama (local)
Optimized for free tiers and rate limit avoidance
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
    rpm: int = 60  # Requests per minute
    rpd: int = 1000  # Requests per day
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    is_free_tier: bool = False
    priority: int = 1  # Lower = higher priority

class MultiModelRouter:
    """
    Intelligent routing across multiple LLM providers.
    Falls back automatically on rate limits, outages, or quota exhaustion.
    """

    def __init__(self):
        self.models: Dict[str, ModelConfig] = {}
        self.usage_stats: Dict[str, Dict] = {}
        self.health_status: Dict[str, bool] = {}
        self._init_models()

    def _init_models(self):
        """Initialize all available models from environment/config"""

        # Moonshot AI / Kimi (Primary - if configured)
        if os.getenv('MOONSHOT_API_KEY'):
            self.models['moonshot/kimi-k2-5'] = ModelConfig(
                provider='moonshot',
                model_id='kimi-k2-5',
                api_key=os.getenv('MOONSHOT_API_KEY'),
                base_url=os.getenv('KIMI_BASE_URL', 'https://api.kimi.com/coding/v1'),
                rpm=60,
                rpd=5000,
                cost_per_1k_input=0.002,
                cost_per_1k_output=0.008,
                priority=1  # Highest priority
            )

            # Kimi for coding (optimized)
            self.models['moonshot/kimi-for-coding'] = ModelConfig(
                provider='moonshot',
                model_id='kimi-for-coding',
                api_key=os.getenv('MOONSHOT_API_KEY'),
                base_url=os.getenv('KIMI_BASE_URL', 'https://api.kimi.com/coding/v1'),
                rpm=60,
                rpd=5000,
                cost_per_1k_input=0.002,
                cost_per_1k_output=0.008,
                priority=2
            )

        # Anthropic Claude (Primary)
        if os.getenv('ANTHROPIC_API_KEY'):
            self.models['anthropic/claude-3-5-sonnet'] = ModelConfig(
                provider='anthropic',
                model_id='claude-3-5-sonnet-20241022',
                api_key=os.getenv('ANTHROPIC_API_KEY'),
                rpm=50,  # Tier 1 rate limits
                rpd=2000,
                cost_per_1k_input=0.003,
                cost_per_1k_output=0.015,
                priority=1
            )

        # Google Gemini (Free tier friendly)
        if os.getenv('GOOGLE_API_KEY'):
            # Gemini 1.5 Flash (Free: 15 RPM, 1500 RPD)
            self.models['google/gemini-1.5-flash'] = ModelConfig(
                provider='google',
                model_id='gemini-1.5-flash',
                api_key=os.getenv('GOOGLE_API_KEY'),
                base_url='https://generativelanguage.googleapis.com/v1beta',
                rpm=15,
                rpd=1500,
                is_free_tier=True,
                priority=2
            )

            # Gemini 1.5 Pro (Free: 2 RPM, 50 RPD - use sparingly)
            self.models['google/gemini-1.5-pro'] = ModelConfig(
                provider='google',
                model_id='gemini-1.5-pro',
                api_key=os.getenv('GOOGLE_API_KEY'),
                base_url='https://generativelanguage.googleapis.com/v1beta',
                rpm=2,
                rpd=50,
                is_free_tier=True,
                priority=5  # Lower priority due to strict limits
            )

        # OpenAI
        if os.getenv('OPENAI_API_KEY'):
            self.models['openai/gpt-4o'] = ModelConfig(
                provider='openai',
                model_id='gpt-4o',
                api_key=os.getenv('OPENAI_API_KEY'),
                rpm=500,
                rpd=10000,
                cost_per_1k_input=0.005,
                cost_per_1k_output=0.015,
                priority=3
            )

            self.models['openai/gpt-4o-mini'] = ModelConfig(
                provider='openai',
                model_id='gpt-4o-mini',
                api_key=os.getenv('OPENAI_API_KEY'),
                rpm=500,
                rpd=10000,
                cost_per_1k_input=0.00015,
                cost_per_1k_output=0.0006,
                priority=4  # Cheap fallback
            )

        # OpenRouter (Aggregates many models, has free tiers)
        if os.getenv('OPENROUTER_API_KEY'):
            # Free model via OpenRouter
            self.models['openrouter/hermes-3-free'] = ModelConfig(
                provider='openrouter',
                model_id='nousresearch/hermes-3-llama-3.1-405b:free',
                api_key=os.getenv('OPENROUTER_API_KEY'),
                base_url='https://openrouter.ai/api/v1',
                rpm=20,
                rpd=200,
                is_free_tier=True,
                priority=3
            )

            # Cheap OpenRouter models
            self.models['openrouter/claude-3.5-haiku'] = ModelConfig(
                provider='openrouter',
                model_id='anthropic/claude-3.5-haiku',
                api_key=os.getenv('OPENROUTER_API_KEY'),
                base_url='https://openrouter.ai/api/v1',
                rpm=100,
                rpd=1000,
                priority=4
            )

        # Ollama (Local - always available if running)
        self.models['ollama/llama3.2'] = ModelConfig(
            provider='ollama',
            model_id='llama3.2',
            base_url='http://localhost:11434',
            rpm=1000,  # Unlimited locally
            rpd=100000,
            is_free_tier=True,
            priority=10  # Last resort (slower but always available)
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

    async def route_request(self, messages: List[Dict], preferred_model: str = None,
                           budget_priority: bool = False, **kwargs) -> Dict:
        """
        Route request to best available model.

        Args:
            messages: Chat messages
            preferred_model: Specific model requested
            budget_priority: Prefer cheaper/free models
        """
        candidates = []

        # Build candidate list
        if preferred_model and preferred_model in self.models:
            candidates.append(preferred_model)

        # Sort by priority (and cost if budget_priority)
        model_list = list(self.models.items())
        if budget_priority:
            model_list.sort(key=lambda x: (x[1].is_free_tier, x[1].cost_per_1k_input, x[1].priority))
        else:
            model_list.sort(key=lambda x: x[1].priority)

        candidates.extend([m[0] for m in model_list])

        # Try each until success
        last_error = None
        for model_id in candidates:
            if not self._check_available(model_id):
                continue

            try:
                self._record_attempt(model_id)
                response = await self._call_model(model_id, messages, **kwargs)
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

                # Specific handling for rate limits
                if 'rate limit' in str(e).lower() or '429' in str(e):
                    self._handle_rate_limit(model_id)
                continue

        return {
            'success': False,
            'error': f"All models exhausted. Last error: {last_error}",
            'attempted': candidates
        }

    async def _call_model(self, model_id: str, messages: List[Dict], 
                         temperature: float = 0.7, max_tokens: int = 2000) -> Dict:
        """Execute call to specific model"""
        config = self.models[model_id]

        if config.provider == 'anthropic':
            return await self._call_anthropic(config, messages, temperature, max_tokens)
        elif config.provider == 'google':
            return await self._call_google(config, messages, temperature, max_tokens)
        elif config.provider == 'openai':
            return await self._call_openai(config, messages, temperature, max_tokens)
        elif config.provider == 'openrouter':
            return await self._call_openrouter(config, messages, temperature, max_tokens)
        elif config.provider == 'ollama':
            return await self._call_ollama(config, messages, temperature, max_tokens)
        elif config.provider == 'moonshot':
            return await self._call_moonshot(config, messages, temperature, max_tokens)
        else:
            raise ValueError(f"Unknown provider: {config.provider}")

    async def _call_anthropic(self, config: ModelConfig, messages: List[Dict],
                             temperature: float, max_tokens: int) -> Dict:
        import anthropic

        client = anthropic.AsyncAnthropic(api_key=config.api_key)

        # Separate system message
        system_msg = ""
        chat_msgs = []
        for m in messages:
            if m['role'] == 'system':
                system_msg = m['content']
            else:
                chat_msgs.append({
                    'role': m['role'] if m['role'] in ['user', 'assistant'] else 'user',
                    'content': m['content']
                })

        kwargs = {
            'model': config.model_id,
            'max_tokens': max_tokens,
            'temperature': temperature,
            'messages': chat_msgs
        }
        if system_msg:
            kwargs['system'] = system_msg

        response = await client.messages.create(**kwargs)

        content = ""
        for block in response.content:
            if block.type == 'text':
                content += block.text

        return {
            'content': content,
            'usage': {
                'input_tokens': response.usage.input_tokens,
                'output_tokens': response.usage.output_tokens
            }
        }

    async def _call_google(self, config: ModelConfig, messages: List[Dict],
                          temperature: float, max_tokens: int) -> Dict:
        """Call Google Gemini API"""

        # Convert to Gemini format
        chat_history = []
        system_parts = []

        for m in messages:
            if m['role'] == 'system':
                system_parts.append({'text': m['content']})
            else:
                role = 'user' if m['role'] == 'user' else 'model'
                chat_history.append({
                    'role': role,
                    'parts': [{'text': m['content']}]
                })

        # Build request
        url = f"{config.base_url}/models/{config.model_id}:generateContent"

        payload = {
            'contents': chat_history,
            'generationConfig': {
                'temperature': temperature,
                'maxOutputTokens': max_tokens
            }
        }

        if system_parts:
            payload['systemInstruction'] = {'parts': system_parts}

        headers = {
            'Content-Type': 'application/json',
            'x-goog-api-key': config.api_key
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                if resp.status == 429:
                    raise Exception("429: Rate limit exceeded")

                data = await resp.json()

                if 'candidates' in data and len(data['candidates']) > 0:
                    content = data['candidates'][0]['content']['parts'][0]['text']

                    # Usage not always returned by Gemini
                    usage = data.get('usageMetadata', {
                        'promptTokenCount': 0,
                        'candidatesTokenCount': 0
                    })

                    return {
                        'content': content,
                        'usage': {
                            'input_tokens': usage.get('promptTokenCount', 0),
                            'output_tokens': usage.get('candidatesTokenCount', 0)
                        }
                    }
                else:
                    raise Exception(f"No response from Gemini: {data}")

    async def _call_openai(self, config: ModelConfig, messages: List[Dict],
                          temperature: float, max_tokens: int) -> Dict:
        import openai

        client = openai.AsyncOpenAI(api_key=config.api_key)

        response = await client.chat.completions.create(
            model=config.model_id,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return {
            'content': response.choices[0].message.content,
            'usage': {
                'input_tokens': response.usage.prompt_tokens,
                'output_tokens': response.usage.completion_tokens
            }
        }

    async def _call_openrouter(self, config: ModelConfig, messages: List[Dict],
                              temperature: float, max_tokens: int) -> Dict:
        headers = {
            'Authorization': f'Bearer {config.api_key}',
            'Content-Type': 'application/json',
            'HTTP-Referer': 'https://moltbot.local',
            'X-Title': 'MoltBot Agent'
        }

        payload = {
            'model': config.model_id,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{config.base_url}/chat/completions',
                json=payload,
                headers=headers
            ) as resp:
                if resp.status == 429:
                    raise Exception("429: OpenRouter rate limit")

                data = await resp.json()

                return {
                    'content': data['choices'][0]['message']['content'],
                    'usage': data.get('usage', {'prompt_tokens': 0, 'completion_tokens': 0})
                }

    async def _call_ollama(self, config: ModelConfig, messages: List[Dict],
                          temperature: float, max_tokens: int) -> Dict:
        """Local Ollama instance"""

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
                }
            ) as resp:
                data = await resp.json()

                return {
                    'content': data['message']['content'],
                    'usage': {'input_tokens': 0, 'output_tokens': 0}  # Ollama doesn't return these
                }

    async def _call_moonshot(self, config: ModelConfig, messages: List[Dict],
                            temperature: float, max_tokens: int) -> Dict:
        """Call Moonshot AI (Kimi) API - OpenAI compatible"""
        
        headers = {
            'Authorization': f'Bearer {config.api_key}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'model': config.model_id,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{config.base_url}/chat/completions',
                json=payload,
                headers=headers
            ) as resp:
                if resp.status == 429:
                    raise Exception("429: Moonshot rate limit")
                
                data = await resp.json()
                
                if 'choices' not in data or not data['choices']:
                    raise Exception(f"No response from Moonshot: {data}")
                
                return {
                    'content': data['choices'][0]['message']['content'],
                    'usage': data.get('usage', {'prompt_tokens': 0, 'completion_tokens': 0})
                }

    def _check_available(self, model_id: str) -> bool:
        """Check if model is available (not rate limited)"""
        if model_id not in self.models:
            return False

        config = self.models[model_id]
        stats = self.usage_stats[model_id]
        now = datetime.now()

        # Check daily limit
        if stats['calls_today'] >= config.rpd:
            return False

        # Check rate per minute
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

        # Reset daily counter if new day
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

        # Mark unhealthy if too many errors
        if self.usage_stats[model_id]['errors'] > 5:
            self.health_status[model_id] = False

    def _handle_rate_limit(self, model_id: str):
        """Handle rate limit by temporarily disabling model"""
        print(f"⏳ Rate limit hit for {model_id}, cooling down...")
        self.health_status[model_id] = False

        # Re-enable after cooldown
        async def reenable():
            await asyncio.sleep(60)  # 1 minute cooldown
            self.health_status[model_id] = True
            self.usage_stats[model_id]['errors'] = 0

        asyncio.create_task(reenable())

    async def health_check(self, model_id: str) -> bool:
        """Health check specific model"""
        if model_id not in self.models:
            return False

        try:
            # Quick test call
            result = await self._call_model(
                model_id,
                [{'role': 'user', 'content': 'Hi'}],
                max_tokens=10
            )
            self.health_status[model_id] = True
            return True
        except Exception as e:
            self.health_status[model_id] = False
            return False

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
        """Get usage statistics for all models"""
        return {
            'by_model': self.usage_stats,
            'total_calls': sum(s['calls_today'] for s in self.usage_stats.values()),
            'total_tokens': sum(s['tokens_input'] + s['tokens_output'] for s in self.usage_stats.values()),
            'healthy_models': [m for m, h in self.health_status.items() if h]
        }
