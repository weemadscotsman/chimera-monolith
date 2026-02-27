#!/usr/bin/env python3
"""
KIMI BRIDGE - Full K.24 Feature Integration
===========================================
Bridges to Kimi K.24 API with:
- Long context window utilization (2M tokens)
- Multi-modal capabilities (code, files, images)
- Advanced tool use
- Streaming responses
- Context compression for extended sessions
"""

import os
import json
import asyncio
import httpx
from pathlib import Path
from typing import Dict, List, Optional, Any, AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import datetime
import base64
import mimetypes

@dataclass
class ContextWindow:
    """Manages token budget for long context"""
    max_tokens: int = 2_000_000  # K.24 context window
    system_tokens: int = 0
    history_tokens: int = 0
    working_tokens: int = 0
    reserved_tokens: int = 10000  # Buffer for response
    
    def available(self) -> int:
        return (self.max_tokens - self.system_tokens - self.history_tokens 
                - self.working_tokens - self.reserved_tokens)
    
    def allocate_working(self, tokens: int) -> bool:
        if tokens <= self.available():
            self.working_tokens += tokens
            return True
        return False

@dataclass
class KimiMessage:
    """A message in the conversation"""
    role: str  # system, user, assistant
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None
    timestamp: float = field(default_factory=lambda: datetime.now().timestamp())
    tokens: int = 0  # Estimated token count
    
    def estimate_tokens(self) -> int:
        """Rough token estimation"""
        if not self.tokens:
            self.tokens = len(self.content) // 4 + 10  # ~4 chars per token + overhead
        return self.tokens

@dataclass
class ToolDefinition:
    """Definition of a tool the model can use"""
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Optional[Callable] = None  # Local handler function

class ContextCompressor:
    """
    Compresses long contexts to fit within token limits
    while preserving semantic meaning
    """
    
    def __init__(self):
        self.summaries: Dict[int, str] = {}  # Message index -> summary
    
    def compress(self, messages: List[KimiMessage], target_tokens: int) -> List[KimiMessage]:
        """
        Compress message history to fit target token count
        Strategy: Keep recent messages, summarize older ones
        """
        # Calculate current tokens
        total = sum(m.estimate_tokens() for m in messages)
        
        if total <= target_tokens:
            return messages
        
        # Keep system message
        compressed = [m for m in messages if m.role == 'system']
        kept_tokens = sum(m.estimate_tokens() for m in compressed)
        
        # Keep most recent messages
        remaining_budget = target_tokens - kept_tokens
        recent = []
        for m in reversed(messages):
            if m.role == 'system':
                continue
            if m.estimate_tokens() <= remaining_budget:
                recent.insert(0, m)
                remaining_budget -= m.estimate_tokens()
            else:
                break
        
        # Summarize older messages if any remain
        older = messages[len(compressed):-len(recent)] if recent else messages[len(compressed):]
        if older:
            summary = self._summarize_messages(older)
            compressed.append(KimiMessage(
                role='system',
                content=f"[Earlier conversation summary: {summary}]"
            ))
        
        compressed.extend(recent)
        return compressed
    
    def _summarize_messages(self, messages: List[KimiMessage]) -> str:
        """Create summary of old messages"""
        # Simple extraction - in production use LLM to summarize
        topics = set()
        for m in messages:
            # Extract key terms (simple approach)
            words = m.content.lower().split()
            topics.update(w for w in words if len(w) > 6 and w.isalpha())
        
        return f"Topics discussed: {', '.join(list(topics)[:10])}"

class KimiBridge:
    """
    Full-featured bridge to Kimi K.24 API
    
    Features:
    - Long context window management (2M tokens)
    - Multi-turn conversation with history
    - Tool use capabilities
    - File/code upload and analysis
    - Streaming responses
    - Context compression for extended sessions
    """
    
    API_BASE = "https://api.kimi.com/coding/v1"
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("MOONSHOT_API_KEY") or os.getenv("KIMI_API_KEY")
        if not self.api_key:
            raise ValueError("Kimi API key required. Set MOONSHOT_API_KEY or KIMI_API_KEY.")
        
        self.client = httpx.AsyncClient(
            base_url=self.API_BASE,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=300.0  # 5 min timeout for long context
        )
        
        # Conversation state
        self.messages: List[KimiMessage] = []
        self.context_window = ContextWindow()
        self.compressor = ContextCompressor()
        
        # Tools
        self.tools: Dict[str, ToolDefinition] = {}
        self._register_default_tools()
        
        # Session info
        self.session_id = f"kimi_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.total_tokens_used = 0
    
    def _register_default_tools(self):
        """Register built-in tools"""
        self.register_tool(ToolDefinition(
            name="read_file",
            description="Read content of a file",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"}
                },
                "required": ["path"]
            }
        ))
        
        self.register_tool(ToolDefinition(
            name="write_file",
            description="Write content to a file",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"}
                },
                "required": ["path", "content"]
            }
        ))
        
        self.register_tool(ToolDefinition(
            name="list_directory",
            description="List files in a directory",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "recursive": {"type": "boolean"}
                },
                "required": ["path"]
            }
        ))
        
        self.register_tool(ToolDefinition(
            name="execute_shell",
            description="Execute a shell command",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "working_dir": {"type": "string"}
                },
                "required": ["command"]
            }
        ))
        
        self.register_tool(ToolDefinition(
            name="search_code",
            description="Search for patterns in codebase",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "path": {"type": "string"},
                    "file_pattern": {"type": "string"}
                },
                "required": ["pattern"]
            }
        ))
    
    def register_tool(self, tool: ToolDefinition):
        """Register a tool for the model to use"""
        self.tools[tool.name] = tool
    
    def set_system_prompt(self, prompt: str):
        """Set the system prompt for the conversation"""
        # Remove existing system message
        self.messages = [m for m in self.messages if m.role != 'system']
        
        # Add new system message
        system_msg = KimiMessage(role='system', content=prompt)
        self.context_window.system_tokens = system_msg.estimate_tokens()
        self.messages.insert(0, system_msg)
    
    # =========================================================================
    # CORE API METHODS
    # =========================================================================
    
    async def chat(self, message: str, 
                   use_tools: bool = True,
                   stream: bool = False) -> Dict[str, Any]:
        """
        Send a message and get response
        """
        # Add user message
        user_msg = KimiMessage(role='user', content=message)
        self.messages.append(user_msg)
        self.context_window.history_tokens += user_msg.estimate_tokens()
        
        # Prepare messages for API (with compression if needed)
        available_tokens = self.context_window.available()
        api_messages = self.compressor.compress(self.messages, available_tokens)
        
        # Build request
        payload = {
            "model": "kimi-k2.5-coding",  # Use latest coding model
            "messages": [
                {"role": m.role, "content": m.content, **({'name': m.name} if m.name else {})}
                for m in api_messages
            ],
            "stream": stream,
            "temperature": 0.3,  # Lower for code
        }
        
        # Add tools if enabled
        if use_tools and self.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters
                    }
                }
                for t in self.tools.values()
            ]
        
        if stream:
            return await self._stream_chat(payload)
        else:
            return await self._complete_chat(payload)
    
    async def _complete_chat(self, payload: Dict) -> Dict[str, Any]:
        """Non-streaming chat completion"""
        try:
            response = await self.client.post(
                "/chat/completions",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            # Track token usage
            usage = result.get('usage', {})
            self.total_tokens_used += usage.get('total_tokens', 0)
            
            # Extract assistant message
            choice = result['choices'][0]
            message = choice['message']
            
            # Handle tool calls
            if message.get('tool_calls'):
                tool_results = await self._execute_tool_calls(message['tool_calls'])
                
                # Add assistant message with tool calls
                assistant_msg = KimiMessage(
                    role='assistant',
                    content=message.get('content', ''),
                    tool_calls=message['tool_calls']
                )
                self.messages.append(assistant_msg)
                
                # Add tool results
                for result in tool_results:
                    self.messages.append(KimiMessage(
                        role='tool',
                        content=result['content'],
                        tool_call_id=result['tool_call_id']
                    ))
                
                # Get final response
                return await self.chat("Continue based on tool results.", use_tools=False)
            
            # Normal response
            content = message.get('content', '')
            assistant_msg = KimiMessage(role='assistant', content=content)
            self.messages.append(assistant_msg)
            self.context_window.history_tokens += assistant_msg.estimate_tokens()
            
            return {
                'content': content,
                'usage': usage,
                'finish_reason': choice.get('finish_reason'),
                'tool_calls_executed': []
            }
            
        except httpx.HTTPError as e:
            return {'error': f'API error: {e}'}
        except Exception as e:
            return {'error': f'Unexpected error: {e}'}
    
    async def _stream_chat(self, payload: Dict) -> AsyncIterator[Dict]:
        """Streaming chat completion"""
        try:
            async with self.client.stream(
                "POST",
                "/chat/completions",
                json=payload
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.startswith('data: '):
                        data = line[6:]
                        if data == '[DONE]':
                            break
                        
                        try:
                            chunk = json.loads(data)
                            delta = chunk['choices'][0].get('delta', {})
                            
                            if delta.get('content'):
                                yield {
                                    'type': 'content',
                                    'content': delta['content']
                                }
                            
                            if delta.get('tool_calls'):
                                yield {
                                    'type': 'tool_calls',
                                    'calls': delta['tool_calls']
                                }
                                
                        except json.JSONDecodeError:
                            continue
        
        except Exception as e:
            yield {'type': 'error', 'error': str(e)}
    
    async def _execute_tool_calls(self, tool_calls: List[Dict]) -> List[Dict]:
        """Execute tool calls and return results"""
        results = []
        
        for call in tool_calls:
            function = call['function']
            name = function['name']
            arguments = json.loads(function['arguments'])
            
            result = await self._execute_tool(name, arguments)
            results.append({
                'tool_call_id': call['id'],
                'content': json.dumps(result)
            })
        
        return results
    
    async def _execute_tool(self, name: str, arguments: Dict) -> Dict:
        """Execute a single tool"""
        tool = self.tools.get(name)
        if not tool:
            return {'error': f'Tool {name} not found'}
        
        # If there's a registered handler, use it
        if tool.handler:
            try:
                return await tool.handler(**arguments)
            except Exception as e:
                return {'error': str(e)}
        
        # Default implementations
        if name == 'read_file':
            return await self._tool_read_file(**arguments)
        elif name == 'write_file':
            return await self._tool_write_file(**arguments)
        elif name == 'list_directory':
            return await self._tool_list_directory(**arguments)
        elif name == 'execute_shell':
            return await self._tool_execute_shell(**arguments)
        elif name == 'search_code':
            return await self._tool_search_code(**arguments)
        
        return {'error': f'No implementation for tool {name}'}
    
    # =========================================================================
    # TOOL IMPLEMENTATIONS
    # =========================================================================
    
    async def _tool_read_file(self, path: str) -> Dict:
        """Read file contents"""
        try:
            file_path = Path(path)
            if not file_path.exists():
                return {'error': f'File not found: {path}'}
            
            content = file_path.read_text(encoding='utf-8', errors='replace')
            return {
                'path': str(file_path.absolute()),
                'size': len(content),
                'content': content[:100000]  # Limit size
            }
        except Exception as e:
            return {'error': str(e)}
    
    async def _tool_write_file(self, path: str, content: str) -> Dict:
        """Write file contents"""
        try:
            file_path = Path(path)
            file_path.write_text(content, encoding='utf-8')
            return {
                'path': str(file_path.absolute()),
                'bytes_written': len(content),
                'success': True
            }
        except Exception as e:
            return {'error': str(e)}
    
    async def _tool_list_directory(self, path: str, recursive: bool = False) -> Dict:
        """List directory contents"""
        try:
            dir_path = Path(path)
            if not dir_path.exists():
                return {'error': f'Directory not found: {path}'}
            
            files = []
            pattern = '**/*' if recursive else '*'
            for item in dir_path.glob(pattern):
                files.append({
                    'path': str(item.relative_to(dir_path)),
                    'type': 'directory' if item.is_dir() else 'file',
                    'size': item.stat().st_size if item.is_file() else None
                })
            
            return {'path': str(dir_path.absolute()), 'files': files[:1000]}
        except Exception as e:
            return {'error': str(e)}
    
    async def _tool_execute_shell(self, command: str, working_dir: Optional[str] = None) -> Dict:
        """Execute shell command"""
        try:
            import subprocess
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=working_dir,
                timeout=60
            )
            return {
                'command': command,
                'returncode': result.returncode,
                'stdout': result.stdout[:50000],
                'stderr': result.stderr[:10000]
            }
        except subprocess.TimeoutExpired:
            return {'error': 'Command timed out'}
        except Exception as e:
            return {'error': str(e)}
    
    async def _tool_search_code(self, pattern: str, path: str = ".", 
                                file_pattern: str = "*") -> Dict:
        """Search code for pattern"""
        try:
            import subprocess
            result = subprocess.run(
                ['grep', '-r', '-n', '--include', file_pattern, pattern, path],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            matches = []
            for line in result.stdout.split('\n')[:100]:
                if ':' in line:
                    matches.append(line)
            
            return {
                'pattern': pattern,
                'matches': matches,
                'match_count': len(matches)
            }
        except Exception as e:
            return {'error': str(e)}
    
    # =========================================================================
    # UTILITY METHODS
    # =========================================================================
    
    def get_conversation_stats(self) -> Dict:
        """Get conversation statistics"""
        return {
            'message_count': len(self.messages),
            'estimated_tokens': sum(m.estimate_tokens() for m in self.messages),
            'total_tokens_used': self.total_tokens_used,
            'context_available': self.context_window.available(),
            'session_id': self.session_id
        }
    
    def clear_history(self, keep_system: bool = True):
        """Clear conversation history"""
        if keep_system:
            system = [m for m in self.messages if m.role == 'system']
            self.messages = system
        else:
            self.messages = []
        self.context_window.history_tokens = 0
    
    def save_session(self, path: Optional[str] = None):
        """Save conversation to file"""
        path = path or f"kimi_session_{self.session_id}.json"
        data = {
            'session_id': self.session_id,
            'messages': [
                {
                    'role': m.role,
                    'content': m.content,
                    'timestamp': m.timestamp
                }
                for m in self.messages
            ],
            'stats': self.get_conversation_stats()
        }
        Path(path).write_text(json.dumps(data, indent=2))
    
    async def close(self):
        """Clean up resources"""
        await self.client.aclose()
