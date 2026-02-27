"""
Orchestrator - Agent-in-the-Loop Architecture
FREE ONLY VERSION - Ollama local models only
"""
import os
import json
import asyncio
import random
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import hashlib

import aiofiles

class TaskState(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    STALLED = "stalled"
    BLOCKED = "blocked"
    AUTO_ADVANCING = "auto_advancing"
    COMPLETED = "completed"

@dataclass
class Task:
    id: str
    title: str
    description: str
    state: TaskState
    created_at: datetime
    last_activity: datetime
    context: Dict[str, Any] = field(default_factory=dict)
    auto_approve: bool = False
    stall_threshold: int = 300
    retry_count: int = 0
    max_retries: int = 3
    assigned_model: str = "ollama/llama3.2"

class AgentOrchestrator:
    """
    FREE ONLY - Ollama local models only. NO PAID APIs.
    """

    def __init__(self, config: Dict, llm_router, memory_manager, tool_registry, safety_layer):
        self.config = config
        self.llm_router = llm_router
        self.memory = memory_manager
        self.tools = tool_registry
        self.safety = safety_layer

        self.tasks: Dict[str, Task] = {}
        self.active = False
        self.heartbeat_interval = config.get('orchestrator', {}).get('heartbeat_interval', 30)
        self.stall_check_interval = config.get('orchestrator', {}).get('stall_detection_interval', 60)

        # Rate limiting - OLLAMA ONLY (FREE)
        self.rate_limiters = {
            "ollama": {"last_call": None, "min_interval": 0.0, "daily_count": 0, "daily_limit": 999999},
        }

        # Model priority - OLLAMA ONLY (FREE)
        self.model_chain = config.get('llm', {}).get('priority_chain', [
            "ollama/llama3.2",
            "ollama/llama3.1",
            "ollama/phi3",
            "ollama/mistral",
        ])

        self.working_directory = os.getcwd()

    async def start(self):
        """Start the orchestrator loops"""
        self.active = True
        asyncio.create_task(self._heartbeat_loop())
        asyncio.create_task(self._stall_detection_loop())
        asyncio.create_task(self._autonomy_loop())
        print("[ORCHESTRATOR] FREE ONLY MODE - Ollama local models only")

    async def stop(self):
        """Graceful shutdown"""
        self.active = False
        print("[ORCHESTRATOR] Stopped")

    async def _heartbeat_loop(self):
        """Keep systems alive, check health every 30s"""
        while self.active:
            try:
                await self._update_heartbeat()
                await self._checkpoint_tasks()
            except Exception as e:
                print(f"Heartbeat error: {e}")
            await asyncio.sleep(self.heartbeat_interval)

    async def _stall_detection_loop(self):
        """Monitor tasks for stagnation every 60s"""
        while self.active:
            try:
                now = datetime.now()
                for task_id, task in self.tasks.items():
                    if task.state in [TaskState.COMPLETED, TaskState.BLOCKED]:
                        continue
                    idle_time = (now - task.last_activity).total_seconds()
                    if idle_time > task.stall_threshold and task.state != TaskState.STALLED:
                        task.state = TaskState.STALLED
                        print(f"Task stalled: {task.title}")
                        if task.auto_approve:
                            asyncio.create_task(self._autonomous_recovery(task_id))
            except Exception as e:
                print(f"Stall detection error: {e}")
            await asyncio.sleep(self.stall_check_interval)

    async def _autonomy_loop(self):
        """Background autonomous execution for approved tasks"""
        while self.active:
            try:
                auto_tasks = [t for t in self.tasks.values() 
                             if t.state == TaskState.AUTO_ADVANCING]
                for task in auto_tasks:
                    await self._execute_autonomous_step(task)
            except Exception as e:
                print(f"Autonomy error: {e}")
            await asyncio.sleep(5)

    async def create_task(self, title: str, description: str, 
                         context: Dict = None, auto_approve: bool = False) -> str:
        """Create new tracked task"""
        task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(2).hex()}"
        now = datetime.now()
        task = Task(
            id=task_id,
            title=title,
            description=description,
            state=TaskState.ACTIVE,
            created_at=now,
            last_activity=now,
            context=context or {},
            auto_approve=auto_approve,
            stall_threshold=self.config.get('orchestrator', {}).get('default_stall_threshold', 300)
        )
        self.tasks[task_id] = task
        return task_id

    async def update_task_progress(self, task_id: str, progress_data: Dict):
        """Update task activity timestamp and progress"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.last_activity = datetime.now()
            task.context.update(progress_data)
            if task.state == TaskState.STALLED:
                task.state = TaskState.ACTIVE

    async def _autonomous_recovery(self, task_id: str):
        """Agent intervenes to unblock stalled task"""
        task = self.tasks.get(task_id)
        if not task:
            return
        print(f"Autonomous recovery started for: {task.title}")
        task.state = TaskState.AUTO_ADVANCING
        prompt = f"Task stalled: {task.title}\nDescription: {task.description}\nSuggest 3 actions to move forward."
        response = await self._call_model_with_fallback(prompt, task.assigned_model)
        task.context['recovery_analysis'] = response
        task.state = TaskState.ACTIVE
        task.last_activity = datetime.now()

    async def _call_model_with_fallback(self, prompt: str, preferred_model: str = None, 
                                       fast: bool = False) -> str:
        """Smart model selection - OLLAMA ONLY"""
        models_to_try = []
        if preferred_model and preferred_model != "default":
            models_to_try.append(preferred_model)
        models_to_try.extend(self.model_chain)

        for model_id in models_to_try:
            provider = model_id.split('/')[0]
            if provider != "ollama":
                # SKIP NON-FREE PROVIDERS
                continue
            if not self._check_rate_limit(provider):
                continue
            try:
                self._record_call(provider)
                response = await self.llm_router.quick_call(prompt, model=model_id, fast=fast)
                return response
            except Exception as e:
                print(f"Model {model_id} failed: {e}")
                continue

        return "All Ollama models failed. Please install Ollama: https://ollama.com"

    def _check_rate_limit(self, provider: str) -> bool:
        """Check if provider is rate limited"""
        if provider not in self.rate_limiters:
            return True
        limiter = self.rate_limiters[provider]
        now = datetime.now()
        if limiter['daily_count'] >= limiter['daily_limit']:
            return False
        if limiter['last_call']:
            elapsed = (now - limiter['last_call']).total_seconds()
            if elapsed < limiter['min_interval']:
                return False
        return True

    def _record_call(self, provider: str):
        """Record API call for rate limiting"""
        if provider in self.rate_limiters:
            self.rate_limiters[provider]['last_call'] = datetime.now()
            self.rate_limiters[provider]['daily_count'] += 1

    async def _update_heartbeat(self):
        """Update heartbeat"""
        heartbeat_file = Path('./memory/heartbeat.json')
        data = {
            'timestamp': datetime.now().isoformat(),
            'active_tasks': len([t for t in self.tasks.values() if t.state == TaskState.ACTIVE]),
            'stalled_tasks': len([t for t in self.tasks.values() if t.state == TaskState.STALLED]),
            'mode': 'FREE_ONLY'
        }
        async with aiofiles.open(heartbeat_file, 'w') as f:
            await f.write(json.dumps(data, indent=2))

    async def _checkpoint_tasks(self):
        """Persist task states"""
        checkpoint_file = Path('./memory/tasks_checkpoint.json')
        data = {
            task_id: {
                'title': task.title,
                'state': task.state.value,
                'last_activity': task.last_activity.isoformat(),
                'retry_count': task.retry_count
            }
            for task_id, task in self.tasks.items()
        }
        async with aiofiles.open(checkpoint_file, 'w') as f:
            await f.write(json.dumps(data, indent=2))

    async def _execute_autonomous_step(self, task: Task):
        """Execute single autonomous action"""
        if (datetime.now() - task.last_activity).seconds < 10:
            return
        if task.retry_count >= task.max_retries:
            task.state = TaskState.BLOCKED
            return
        task.retry_count += 1
        task.last_activity = datetime.now()

    async def request_full_pc_access(self, path: str) -> bool:
        """Request access to any PC folder"""
        abs_path = Path(path).resolve()
        check = await self.safety.check_file_operation('access', str(abs_path))
        if check.requires_approval:
            if self.config.get('full_pc_access', False):
                self.working_directory = str(abs_path)
                return True
            return False
        self.working_directory = str(abs_path)
        return True
