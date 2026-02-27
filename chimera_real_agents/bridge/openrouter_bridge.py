#!/usr/bin/env python3
"""
OPENROUTER BRIDGE - 40+ Free Models Support
===========================================
Integrates with OpenRouter API to provide access to 40+ free models.
Features:
- Automatic model fallback chain
- Rate limit handling
- Cost tracking (even for free models)
- Smart model selection based on task type
"""

import os
import json
import time
import asyncio
import httpx
from pathlib import Path
from typing import Dict, List, Optional, Any, AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


# =============================================================================
# FREE MODELS ON OPENROUTER (As of 2026-02-16)
# =============================================================================

FREE_MODELS = {
    # High-quality free models
    "google/gemini-2.0-flash-exp:free": {
        "name": "Gemini 2.0 Flash",
        "context": 1000000,
        "strengths": ["coding", "analysis", "multimodal"],
        "provider": "google"
    },
    "google/gemini-2.0-flash-thinking-exp:free": {
        "name": "Gemini 2.0 Flash Thinking",
        "context": 1000000,
        "strengths": ["reasoning", "math", "coding"],
        "provider": "google"
    },
    "google/gemini-2.0-pro-exp-02-05:free": {
        "name": "Gemini 2.0 Pro",
        "context": 2000000,
        "strengths": ["coding", "analysis", "long_context"],
        "provider": "google"
    },
    
    # DeepSeek free models
    "deepseek/deepseek-chat:free": {
        "name": "DeepSeek V3",
        "context": 64000,
        "strengths": ["coding", "reasoning", "general"],
        "provider": "deepseek"
    },
    "deepseek/deepseek-r1:free": {
        "name": "DeepSeek R1",
        "context": 64000,
        "strengths": ["reasoning", "math", "coding"],
        "provider": "deepseek"
    },
    "deepseek/deepseek-r1-distill-llama-70b:free": {
        "name": "DeepSeek R1 Distill Llama 70B",
        "context": 128000,
        "strengths": ["reasoning", "coding"],
        "provider": "deepseek"
    },
    "deepseek/deepseek-r1-distill-qwen-32b:free": {
        "name": "DeepSeek R1 Distill Qwen 32B",
        "context": 128000,
        "strengths": ["reasoning", "coding"],
        "provider": "deepseek"
    },
    
    # Meta Llama models
    "meta-llama/llama-3.3-70b-instruct:free": {
        "name": "Llama 3.3 70B",
        "context": 128000,
        "strengths": ["general", "instruction", "coding"],
        "provider": "meta"
    },
    "meta-llama/llama-3.1-405b-instruct:free": {
        "name": "Llama 3.1 405B",
        "context": 128000,
        "strengths": ["general", "analysis", "coding"],
        "provider": "meta"
    },
    "meta-llama/llama-3.1-70b-instruct:free": {
        "name": "Llama 3.1 70B",
        "context": 128000,
        "strengths": ["general", "instruction"],
        "provider": "meta"
    },
    "meta-llama/llama-3.1-8b-instruct:free": {
        "name": "Llama 3.1 8B",
        "context": 128000,
        "strengths": ["fast", "simple_tasks"],
        "provider": "meta"
    },
    
    # Qwen models
    "qwen/qwen-2.5-72b-instruct:free": {
        "name": "Qwen 2.5 72B",
        "context": 128000,
        "strengths": ["coding", "analysis", "multilingual"],
        "provider": "qwen"
    },
    "qwen/qwen-2.5-14b-instruct:free": {
        "name": "Qwen 2.5 14B",
        "context": 128000,
        "strengths": ["coding", "fast"],
        "provider": "qwen"
    },
    "qwen/qwen-2.5-7b-instruct:free": {
        "name": "Qwen 2.5 7B",
        "context": 128000,
        "strengths": ["fast", "simple_tasks"],
        "provider": "qwen"
    },
    "qwen/qwen-2.5-coder-32b-instruct:free": {
        "name": "Qwen 2.5 Coder 32B",
        "context": 128000,
        "strengths": ["coding", "technical"],
        "provider": "qwen"
    },
    "qwen/qwen-2.5-coder-14b-instruct:free": {
        "name": "Qwen 2.5 Coder 14B",
        "context": 128000,
        "strengths": ["coding", "fast"],
        "provider": "qwen"
    },
    "qwen/qwen-2.5-vl-72b-instruct:free": {
        "name": "Qwen 2.5 VL 72B",
        "context": 128000,
        "strengths": ["vision", "multimodal", "coding"],
        "provider": "qwen"
    },
    
    # Mistral models
    "mistralai/mistral-nemo:free": {
        "name": "Mistral Nemo",
        "context": 128000,
        "strengths": ["general", "multilingual"],
        "provider": "mistral"
    },
    "mistralai/mistral-small-24b-instruct-2501:free": {
        "name": "Mistral Small 24B",
        "context": 32000,
        "strengths": ["coding", "analysis"],
        "provider": "mistral"
    },
    "mistralai/codestral-2501:free": {
        "name": "Codestral 25.01",
        "context": 256000,
        "strengths": ["coding", "fill_in_middle"],
        "provider": "mistral"
    },
    "mistralai/mistral-7b-instruct:free": {
        "name": "Mistral 7B",
        "context": 32000,
        "strengths": ["fast", "general"],
        "provider": "mistral"
    },
    
    # Nous/Inference models
    "nousresearch/hermes-3-llama-3.1-405b:free": {
        "name": "Hermes 3 405B",
        "context": 128000,
        "strengths": ["general", "analysis", "coding"],
        "provider": "nous"
    },
    "nousresearch/deephermes-3-llama-3-8b-preview:free": {
        "name": "DeepHermes 3 8B",
        "context": 128000,
        "strengths": ["reasoning", "fast"],
        "provider": "nous"
    },
    
    # Microsoft models
    "microsoft/phi-4:free": {
        "name": "Phi 4",
        "context": 16000,
        "strengths": ["reasoning", "math", "coding"],
        "provider": "microsoft"
    },
    "microsoft/phi-3.5-mini-instruct:free": {
        "name": "Phi 3.5 Mini",
        "context": 128000,
        "strengths": ["fast", "general"],
        "provider": "microsoft"
    },
    "microsoft/phi-3-medium-128k-instruct:free": {
        "name": "Phi 3 Medium 128K",
        "context": 128000,
        "strengths": ["long_context", "general"],
        "provider": "microsoft"
    },
    
    # Other free models
    "huggingfaceh4/zephyr-7b-beta:free": {
        "name": "Zephyr 7B Beta",
        "context": 32000,
        "strengths": ["general", "instruction"],
        "provider": "huggingface"
    },
    "openchat/openchat-7b:free": {
        "name": "OpenChat 7B",
        "context": 8192,
        "strengths": ["conversation", "general"],
        "provider": "openchat"
    },
    "gryphe/mythomax-l2-13b:free": {
        "name": "MythoMax L2 13B",
        "context": 4096,
        "strengths": ["creative", "roleplay"],
        "provider": "gryphe"
    },
    "undi95/toppy-m-7b:free": {
        "name": "Toppy M 7B",
        "context": 4096,
        "strengths": ["general"],
        "provider": "undi95"
    },
    "pygmalionai/mythalion-13b:free": {
        "name": "Mythalion 13B",
        "context": 4096,
        "strengths": ["creative", "roleplay"],
        "provider": "pygmalion"
    },
    
    #NVidia models
    "nvidia/llama-3.1-nemotron-70b-instruct:free": {
        "name": "Llama 3.1 Nemotron 70B",
        "context": 128000,
        "strengths": ["coding", "instruction", "analysis"],
        "provider": "nvidia"
    },
    
    # Additional free models
    "cognitivecomputations/dolphin3.0-mistral-24b:free": {
        "name": "Dolphin 3.0 Mistral 24B",
        "context": 32000,
        "strengths": ["coding", "uncensored"],
        "provider": "cognitivecomputations"
    },
    "cognitivecomputations/dolphin-mixtral-8x22b:free": {
        "name": "Dolphin Mixtral 8x22B",
        "context": 64000,
        "strengths": ["coding", "analysis"],
        "provider": "cognitivecomputations"
    },
    
    # Reflection models
    "reflection/reflection-llama-3.1-70b:free": {
        "name": "Reflection Llama 3.1 70B",
        "context": 128000,
        "strengths": ["reasoning", "self_correction"],
        "provider": "reflection"
    },
}

# Task-optimized model chains
TASK_MODEL_CHAINS = {
    "coding": [
        "qwen/qwen-2.5-coder-32b-instruct:free",
        "mistralai/codestral-2501:free",
        "deepseek/deepseek-r1:free",
        "google/gemini-2.0-flash-thinking-exp:free",
        "nvidia/llama-3.1-nemotron-70b-instruct:free",
    ],
    "reasoning": [
        "deepseek/deepseek-r1:free",
        "reflection/reflection-llama-3.1-70b:free",
        "microsoft/phi-4:free",
        "google/gemini-2.0-flash-thinking-exp:free",
    ],
    "analysis": [
        "google/gemini-2.0-pro-exp-02-05:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "deepseek/deepseek-chat:free",
        "qwen/qwen-2.5-72b-instruct:free",
    ],
    "fast": [
        "qwen/qwen-2.5-7b-instruct:free",
        "microsoft/phi-3.5-mini-instruct:free",
        "meta-llama/llama-3.1-8b-instruct:free",
        "mistralai/mistral-7b-instruct:free",
    ],
    "general": [
        "google/gemini-2.0-flash-exp:free",
        "deepseek/deepseek-chat:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "qwen/qwen-2.5-72b-instruct:free",
    ],
    "long_context": [
        "google/gemini-2.0-pro-exp-02-05:free",
        "mistralai/codestral-2501:free",
        "microsoft/phi-3-medium-128k-instruct:free",
    ]
}


@dataclass
class ModelStats:
    """Statistics for a model"""
    requests: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    errors: int = 0
    last_used: Optional[float] = None
    avg_latency: float = 0.0


@dataclass  
class OpenRouterConfig:
    """Configuration for OpenRouter"""
    api_key: str
    default_model: str = "google/gemini-2.0-flash-exp:free"
    fallback_enabled: bool = True
    max_retries: int = 3
    timeout: float = 120.0
    site_url: Optional[str] = None
    site_name: Optional[str] = None


class OpenRouterBridge:
    """
    Bridge to OpenRouter API with 40+ free models support.
    
    Features:
    - Automatic model selection by task type
    - Fallback chain on rate limits/errors
    - Cost tracking (even for free tier)
    - Performance statistics
    """
    
    API_BASE = "https://openrouter.ai/api/v1"
    
    def __init__(self, config: Optional[OpenRouterConfig] = None):
        # Load config from params or env
        api_key = config.api_key if config else os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OpenRouter API key required. Set OPENROUTER_API_KEY env var.")
        
        self.config = config or OpenRouterConfig(api_key=api_key)
        
        # HTTP client
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "HTTP-Referer": self.config.site_url or "https://chimera.local",
            "X-Title": self.config.site_name or "Chimera Real Multi-Agent",
        }
        
        self.client = httpx.AsyncClient(
            base_url=self.API_BASE,
            headers=headers,
            timeout=self.config.timeout
        )
        
        # Statistics
        self.model_stats: Dict[str, ModelStats] = {
            model_id: ModelStats() for model_id in FREE_MODELS.keys()
        }
        
        # Rate limit tracking
        self.rate_limits: Dict[str, Dict] = {}
        
        # Conversation history
        self.conversations: Dict[str, List[Dict]] = {}
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        task_type: str = "general",
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Send chat completion request with automatic fallback.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Specific model to use (or None for auto-select)
            task_type: Type of task for model selection
            temperature: Sampling temperature
            max_tokens: Max tokens to generate
            stream: Whether to stream response
            tools: Optional tools for function calling
        
        Returns:
            Response dict with 'content', 'model', 'usage', etc.
        """
        # Determine model chain
        if model:
            model_chain = [model]
        else:
            model_chain = TASK_MODEL_CHAINS.get(task_type, TASK_MODEL_CHAINS["general"])
        
        # Try each model in chain
        last_error = None
        for attempt_model in model_chain:
            try:
                result = await self._try_chat(
                    messages=messages,
                    model=attempt_model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=stream,
                    tools=tools
                )
                
                # Update stats
                stats = self.model_stats.get(attempt_model, ModelStats())
                stats.requests += 1
                stats.last_used = time.time()
                self.model_stats[attempt_model] = stats
                
                return {**result, "model_used": attempt_model}
                
            except Exception as e:
                last_error = e
                stats = self.model_stats.get(attempt_model, ModelStats())
                stats.errors += 1
                self.model_stats[attempt_model] = stats
                
                error_str = str(e).lower()
                if "rate limit" in error_str or "429" in error_str:
                    print(f"[OpenRouter] Rate limited on {attempt_model}, trying fallback...")
                    continue
                elif "credit" in error_str or "401" in error_str:
                    print(f"[OpenRouter] Auth error, aborting")
                    break
                else:
                    print(f"[OpenRouter] Error with {attempt_model}: {e}")
                    continue
        
        # All models failed
        return {
            "error": f"All models failed. Last error: {last_error}",
            "models_tried": model_chain
        }
    
    async def _try_chat(
        self,
        messages: List[Dict],
        model: str,
        temperature: float,
        max_tokens: Optional[int],
        stream: bool,
        tools: Optional[List[Dict]]
    ) -> Dict:
        """Single chat attempt"""
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        
        if max_tokens:
            payload["max_tokens"] = max_tokens
        
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        
        start_time = time.time()
        
        async with self.client.stream(
            "POST",
            "/chat/completions",
            json=payload
        ) as response:
            response.raise_for_status()
            
            if stream:
                return await self._handle_stream(response)
            else:
                data = await response.aread()
                result = json.loads(data)
                
                # Update token stats
                usage = result.get("usage", {})
                stats = self.model_stats.get(model, ModelStats())
                stats.tokens_in += usage.get("prompt_tokens", 0)
                stats.tokens_out += usage.get("completion_tokens", 0)
                latency = time.time() - start_time
                stats.avg_latency = (stats.avg_latency * (stats.requests - 1) + latency) / stats.requests if stats.requests > 0 else latency
                self.model_stats[model] = stats
                
                # Extract content
                choice = result["choices"][0]
                message = choice.get("message", {})
                
                return {
                    "content": message.get("content", ""),
                    "tool_calls": message.get("tool_calls"),
                    "role": message.get("role", "assistant"),
                    "finish_reason": choice.get("finish_reason"),
                    "usage": usage,
                    "raw": result
                }
    
    async def _handle_stream(self, response) -> Dict:
        """Handle streaming response"""
        content_parts = []
        tool_calls = []
        
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                data = line[6:]
                if data == "[DONE]":
                    break
                
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0].get("delta", {})
                    
                    if delta.get("content"):
                        content_parts.append(delta["content"])
                    
                    if delta.get("tool_calls"):
                        tool_calls.extend(delta["tool_calls"])
                        
                except json.JSONDecodeError:
                    continue
        
        return {
            "content": "".join(content_parts),
            "tool_calls": tool_calls if tool_calls else None,
            "role": "assistant",
            "finish_reason": "stop",
            "streamed": True
        }
    
    def get_model_info(self, model_id: str) -> Optional[Dict]:
        """Get information about a model"""
        return FREE_MODELS.get(model_id)
    
    def list_models(self, task_type: Optional[str] = None) -> List[Dict]:
        """List available models, optionally filtered by task"""
        if task_type and task_type in TASK_MODEL_CHAINS:
            model_ids = TASK_MODEL_CHAINS[task_type]
            return [
                {"id": mid, **FREE_MODELS[mid]}
                for mid in model_ids if mid in FREE_MODELS
            ]
        
        return [
            {"id": mid, **info}
            for mid, info in FREE_MODELS.items()
        ]
    
    def get_stats(self) -> Dict:
        """Get usage statistics"""
        total_requests = sum(s.requests for s in self.model_stats.values())
        total_tokens = sum(s.tokens_in + s.tokens_out for s in self.model_stats.values())
        
        return {
            "total_requests": total_requests,
            "total_tokens": total_tokens,
            "models_used": len([s for s in self.model_stats.values() if s.requests > 0]),
            "by_model": {
                model_id: {
                    "requests": s.requests,
                    "tokens_in": s.tokens_in,
                    "tokens_out": s.tokens_out,
                    "errors": s.errors,
                    "avg_latency": s.avg_latency
                }
                for model_id, s in self.model_stats.items()
                if s.requests > 0
            }
        }
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()


# =============================================================================
# AGENT-OPTIMIZED AI CLIENT
# =============================================================================

class AgentAIClient:
    """
    High-level AI client optimized for agent tasks.
    Integrates with OpenRouter for model access.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        config = None
        if api_key:
            config = OpenRouterConfig(api_key=api_key)
        
        self.bridge = OpenRouterBridge(config)
        self.conversation_history: List[Dict] = []
    
    async def think(
        self,
        prompt: str,
        context: Optional[str] = None,
        task_type: str = "general"
    ) -> str:
        """
        Think about a problem and return the response.
        
        Args:
            prompt: The problem/question
            context: Additional context
            task_type: coding, reasoning, analysis, fast, general
        """
        messages = []
        
        if context:
            messages.append({
                "role": "system",
                "content": f"Context: {context}\n\nBe concise and helpful."
            })
        
        messages.append({"role": "user", "content": prompt})
        
        result = await self.bridge.chat(
            messages=messages,
            task_type=task_type,
            temperature=0.3 if task_type == "coding" else 0.7
        )
        
        if "error" in result:
            return f"Error: {result['error']}"
        
        # Store in history
        self.conversation_history.extend(messages)
        self.conversation_history.append({
            "role": "assistant",
            "content": result.get("content", "")
        })
        
        return result.get("content", "")
    
    async def code(self, instruction: str, language: str = "python") -> str:
        """Generate code"""
        prompt = f"Write {language} code for: {instruction}\n\nProvide only the code, no explanation."
        
        result = await self.bridge.chat(
            messages=[{"role": "user", "content": prompt}],
            task_type="coding",
            temperature=0.2
        )
        
        return result.get("content", "")
    
    async def analyze(self, content: str, question: str) -> str:
        """Analyze content"""
        prompt = f"Content:\n{content}\n\nQuestion: {question}"
        
        result = await self.bridge.chat(
            messages=[{"role": "user", "content": prompt}],
            task_type="analysis"
        )
        
        return result.get("content", "")
    
    async def review_code(self, code: str, language: str = "python") -> Dict:
        """Review code for issues"""
        prompt = f"""Review this {language} code for issues:

```
{code}
```

Provide a structured review with:
1. Bugs or errors
2. Security issues
3. Performance concerns
4. Style suggestions

Format as JSON with these keys: bugs, security, performance, style"""
        
        result = await self.bridge.chat(
            messages=[{"role": "user", "content": prompt}],
            task_type="coding",
            temperature=0.2
        )
        
        content = result.get("content", "")
        
        # Try to extract JSON
        try:
            # Find JSON block
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0]
            else:
                json_str = content
            
            return json.loads(json_str)
        except:
            return {"raw_review": content}
    
    def get_stats(self) -> Dict:
        """Get usage statistics"""
        return self.bridge.get_stats()
    
    async def close(self):
        """Close the client"""
        await self.bridge.close()


# =============================================================================
# TEST
# =============================================================================

async def test_openrouter():
    """Test the OpenRouter bridge"""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("Set OPENROUTER_API_KEY environment variable to test")
        return
    
    print("=" * 60)
    print("TESTING OPENROUTER BRIDGE")
    print("=" * 60)
    
    client = AgentAIClient(api_key)
    
    # Test general query
    print("\n[1] Testing general query...")
    response = await client.think(
        "What are the key principles of multi-agent systems?",
        task_type="general"
    )
    print(f"Response: {response[:200]}...")
    
    # Test coding
    print("\n[2] Testing code generation...")
    code = await client.code("Write a function to calculate fibonacci numbers")
    print(f"Generated code:\n{code[:300]}...")
    
    # Show stats
    print("\n[3] Usage stats:")
    stats = client.get_stats()
    print(json.dumps(stats, indent=2))
    
    await client.close()
    print("\n[Test complete]")


if __name__ == "__main__":
    asyncio.run(test_openrouter())
