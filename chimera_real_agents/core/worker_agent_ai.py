#!/usr/bin/env python3
"""
AGENT WORKER WITH AI - OpenRouter-Enabled Agent
==============================================
Real agent worker with access to 40+ free models via OpenRouter.

Capabilities:
- AI-powered code generation
- AI code review
- AI analysis
- Shell execution
- File operations
"""

import os
import sys
import json
import time
import signal
import asyncio
import argparse
import traceback
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import OpenRouter bridge
try:
    from ..bridge.openrouter_bridge import AgentAIClient, OpenRouterBridge
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    print("[WARNING] OpenRouter bridge not available, AI features disabled")


class AgentState(Enum):
    INITIALIZING = auto()
    IDLE = auto()
    WORKING = auto()
    PAUSED = auto()
    ERROR = auto()
    SHUTDOWN = auto()


@dataclass
class TaskResult:
    task_id: str
    success: bool
    result: Any
    error: Optional[str] = None
    execution_time: float = 0.0
    logs: List[str] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)
    ai_model_used: Optional[str] = None


@dataclass
class AgentConfig:
    agent_id: str
    name: str
    capabilities: List[str]
    max_concurrent_tasks: int = 1
    heartbeat_interval: int = 10
    work_dir: str = "./work"
    openrouter_api_key: Optional[str] = None


class AIEnabledAgentWorker:
    """
    Real agent worker with AI capabilities via OpenRouter.
    
    This agent:
    1. Connects to the Agent Mesh
    2. Receives tasks matching its capabilities
    3. Uses AI (40+ free models) for complex tasks
    4. Executes tasks autonomously
    5. Reports results
    """
    
    def __init__(self, config: AgentConfig):
        self.config = config
        self.state = AgentState.INITIALIZING
        self.current_task: Optional[Dict] = None
        self.task_history: List[TaskResult] = []
        self.started_at = time.time()
        self.work_dir = Path(config.work_dir) / config.agent_id
        self.work_dir.mkdir(parents=True, exist_ok=True)
        
        # Local memory
        self.memory_dir = self.work_dir / "memory"
        self.memory_dir.mkdir(exist_ok=True)
        
        # AI Client
        self.ai_client: Optional[AgentAIClient] = None
        if AI_AVAILABLE and config.openrouter_api_key:
            try:
                self.ai_client = AgentAIClient(api_key=config.openrouter_api_key)
                print(f"[AGENT {config.agent_id}] AI client initialized")
            except Exception as e:
                print(f"[AGENT {config.agent_id}] AI init failed: {e}")
        
        # Task handlers
        self.handlers: Dict[str, Callable] = {}
        self._register_default_handlers()
        
        # Shutdown handling
        self._shutdown_event = asyncio.Event()
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
        
        # Statistics
        self.stats = {
            'tasks_completed': 0,
            'tasks_failed': 0,
            'total_execution_time': 0.0,
            'ai_calls': 0
        }
    
    def _register_default_handlers(self):
        """Register default task handlers"""
        self.handlers['echo'] = self._handle_echo
        self.handlers['shell'] = self._handle_shell
        self.handlers['code_review'] = self._handle_code_review
        self.handlers['ai_review'] = self._handle_ai_review
        self.handlers['analyze'] = self._handle_analyze
        self.handlers['write_file'] = self._handle_write_file
        self.handlers['read_file'] = self._handle_read_file
        self.handlers['ai_code'] = self._handle_ai_code
        self.handlers['ai_think'] = self._handle_ai_think
    
    def _signal_handler(self, signum, frame):
        print(f"\n[AGENT {self.config.agent_id}] Received signal {signum}, shutting down...")
        self.state = AgentState.SHUTDOWN
        self._shutdown_event.set()
    
    async def start(self):
        print(f"[AGENT {self.config.agent_id}] Starting...")
        print(f"[AGENT {self.config.agent_id}] Capabilities: {self.config.capabilities}")
        print(f"[AGENT {self.config.agent_id}] AI Enabled: {self.ai_client is not None}")
        
        self.state = AgentState.IDLE
        await self._register_with_mesh()
        asyncio.create_task(self._heartbeat_loop())
        
        print(f"[AGENT {self.config.agent_id}] Ready and waiting for tasks...")
        
        try:
            while not self._shutdown_event.is_set():
                await self._check_for_tasks()
                await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            pass
        finally:
            await self.shutdown()
    
    async def _register_with_mesh(self):
        registration = {
            'agent_id': self.config.agent_id,
            'name': self.config.name,
            'capabilities': self.config.capabilities,
            'status': 'active',
            'started_at': self.started_at,
            'ai_enabled': self.ai_client is not None
        }
        reg_file = self.memory_dir / "registration.json"
        reg_file.write_text(json.dumps(registration, indent=2))
    
    async def _heartbeat_loop(self):
        while not self._shutdown_event.is_set():
            await asyncio.sleep(self.config.heartbeat_interval)
            heartbeat = {
                'agent_id': self.config.agent_id,
                'timestamp': time.time(),
                'state': self.state.name,
                'stats': self.stats
            }
            hb_file = self.memory_dir / "heartbeat.json"
            hb_file.write_text(json.dumps(heartbeat))
    
    async def _check_for_tasks(self):
        tasks_dir = self.work_dir / "tasks"
        if not tasks_dir.exists():
            return
        
        for task_file in tasks_dir.glob("*.json"):
            if self.state != AgentState.IDLE:
                break
            
            try:
                task = json.loads(task_file.read_text())
                processing_file = tasks_dir / "processing" / task_file.name
                processing_file.parent.mkdir(exist_ok=True)
                task_file.rename(processing_file)
                
                result = await self.execute_task(task)
                
                result_file = self.work_dir / "results" / task_file.name
                result_file.parent.mkdir(exist_ok=True)
                result_file.write_text(json.dumps(asdict(result), indent=2, default=str))
                
                processing_file.unlink()
                
            except Exception as e:
                print(f"[AGENT {self.config.agent_id}] Task error: {e}")
    
    async def execute_task(self, task: Dict[str, Any]) -> TaskResult:
        task_id = task.get('task_id', f"task_{int(time.time()*1000)}")
        task_type = task.get('type', 'unknown')
        
        print(f"[AGENT {self.config.agent_id}] Executing: {task_type}")
        
        self.current_task = task
        self.state = AgentState.WORKING
        
        start_time = time.time()
        logs = []
        ai_model = None
        
        try:
            handler = self.handlers.get(task_type)
            if not handler:
                raise ValueError(f"Unknown task type: {task_type}")
            
            result_data = await handler(task.get('payload', {}), logs)
            
            # Check if AI was used
            if isinstance(result_data, dict) and 'ai_model_used' in result_data:
                ai_model = result_data.pop('ai_model_used')
            
            execution_time = time.time() - start_time
            
            result = TaskResult(
                task_id=task_id,
                success=True,
                result=result_data,
                execution_time=execution_time,
                logs=logs,
                ai_model_used=ai_model
            )
            self.stats['tasks_completed'] += 1
            
        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"{type(e).__name__}: {str(e)}"
            
            result = TaskResult(
                task_id=task_id,
                success=False,
                result=None,
                error=error_msg,
                execution_time=execution_time,
                logs=logs
            )
            self.stats['tasks_failed'] += 1
        
        self.stats['total_execution_time'] += result.execution_time
        self.task_history.append(result)
        self.current_task = None
        self.state = AgentState.IDLE
        
        return result
    
    # =======================================================================
    # BASIC HANDLERS
    # =======================================================================
    
    async def _handle_echo(self, payload: Dict, logs: List[str]) -> Dict:
        message = payload.get('message', 'Hello')
        return {'echo': message, 'agent': self.config.agent_id}
    
    async def _handle_shell(self, payload: Dict, logs: List[str]) -> Dict:
        import subprocess
        
        command = payload.get('command', '')
        cwd = payload.get('cwd', str(self.work_dir))
        timeout = payload.get('timeout', 60)
        
        logs.append(f"Executing: {command}")
        
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            cwd=cwd, timeout=timeout
        )
        
        return {
            'returncode': result.returncode,
            'stdout': result.stdout[:50000],
            'stderr': result.stderr[:10000]
        }
    
    async def _handle_analyze(self, payload: Dict, logs: List[str]) -> Dict:
        target_path = payload.get('path', '.')
        pattern = payload.get('pattern', '*')
        
        import subprocess
        result = subprocess.run(
            ['find', target_path, '-name', pattern, '-type', 'f'],
            capture_output=True, text=True, timeout=30
        )
        
        files = [f.strip() for f in result.stdout.split('\n') if f.strip()]
        
        return {
            'files_found': len(files),
            'files': files[:50]
        }
    
    async def _handle_write_file(self, payload: Dict, logs: List[str]) -> Dict:
        path = payload.get('path')
        content = payload.get('content', '')
        
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content)
        
        return {'path': str(file_path), 'bytes_written': len(content)}
    
    async def _handle_read_file(self, payload: Dict, logs: List[str]) -> Dict:
        path = payload.get('path')
        
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        
        content = file_path.read_text()
        return {'path': str(file_path), 'size': len(content), 'content': content[:100000]}
    
    async def _handle_code_review(self, payload: Dict, logs: List[str]) -> Dict:
        """Basic code review without AI"""
        file_path = payload.get('file_path')
        code = payload.get('code')
        
        if file_path and not code:
            path = Path(file_path)
            if path.exists():
                code = path.read_text()
        
        if not code:
            raise ValueError("No code provided")
        
        issues = []
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            if len(line) > 100:
                issues.append({'line': i, 'type': 'style', 'msg': 'Line too long'})
            if 'TODO' in line or 'FIXME' in line:
                issues.append({'line': i, 'type': 'todo', 'msg': line.strip()})
        
        return {
            'lines_reviewed': len(lines),
            'issues_found': len(issues),
            'issues': issues[:20]
        }
    
    # =======================================================================
    # AI-POWERED HANDLERS
    # =======================================================================
    
    async def _handle_ai_review(self, payload: Dict, logs: List[str]) -> Dict:
        """AI-powered code review"""
        if not self.ai_client:
            # Fallback to basic review
            return await self._handle_code_review(payload, logs)
        
        file_path = payload.get('file_path')
        code = payload.get('code')
        language = payload.get('language', 'python')
        
        if file_path and not code:
            path = Path(file_path)
            if path.exists():
                code = path.read_text()
        
        if not code:
            raise ValueError("No code provided")
        
        logs.append("Using AI for code review...")
        self.stats['ai_calls'] += 1
        
        review = await self.ai_client.review_code(code, language)
        
        return {
            'review': review,
            'lines_reviewed': len(code.split('\n')),
            'ai_model_used': 'openrouter',
            'ai_enabled': True
        }
    
    async def _handle_ai_code(self, payload: Dict, logs: List[str]) -> Dict:
        """Generate code using AI"""
        if not self.ai_client:
            raise ValueError("AI not available")
        
        instruction = payload.get('instruction', '')
        language = payload.get('language', 'python')
        
        logs.append(f"Generating {language} code with AI...")
        self.stats['ai_calls'] += 1
        
        code = await self.ai_client.code(instruction, language)
        
        # Save to file if path provided
        output_path = payload.get('output_path')
        if output_path:
            path = self.work_dir / output_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(code)
            logs.append(f"Code saved to {path}")
        
        return {
            'code': code,
            'language': language,
            'saved_to': str(output_path) if output_path else None,
            'ai_model_used': 'openrouter'
        }
    
    async def _handle_ai_think(self, payload: Dict, logs: List[str]) -> Dict:
        """AI thinking/analysis"""
        if not self.ai_client:
            raise ValueError("AI not available")
        
        prompt = payload.get('prompt', '')
        context = payload.get('context')
        task_type = payload.get('task_type', 'general')
        
        logs.append("AI thinking...")
        self.stats['ai_calls'] += 1
        
        response = await self.ai_client.think(prompt, context, task_type)
        
        return {
            'response': response,
            'task_type': task_type,
            'ai_model_used': 'openrouter'
        }
    
    async def shutdown(self):
        print(f"[AGENT {self.config.agent_id}] Shutting down...")
        self.state = AgentState.SHUTDOWN
        
        if self.ai_client:
            await self.ai_client.close()
        
        state = {
            'agent_id': self.config.agent_id,
            'shutdown_at': time.time(),
            'stats': self.stats,
            'task_count': len(self.task_history)
        }
        state_file = self.memory_dir / "final_state.json"
        state_file.write_text(json.dumps(state, indent=2))


def main():
    parser = argparse.ArgumentParser(description='AI-Enabled Agent Worker')
    parser.add_argument('--agent-id', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--capabilities', required=True, help='Comma-separated list')
    parser.add_argument('--work-dir', default='./work')
    parser.add_argument('--openrouter-key', help='OpenRouter API key')
    
    args = parser.parse_args()
    
    # Get API key from args or env
    api_key = args.openrouter_key or os.getenv('OPENROUTER_API_KEY')
    
    config = AgentConfig(
        agent_id=args.agent_id,
        name=args.name,
        capabilities=args.capabilities.split(','),
        work_dir=args.work_dir,
        openrouter_api_key=api_key
    )
    
    agent = AIEnabledAgentWorker(config)
    
    try:
        asyncio.run(agent.start())
    except KeyboardInterrupt:
        print(f"\n[AGENT {config.agent_id}] Interrupted")


if __name__ == "__main__":
    main()
