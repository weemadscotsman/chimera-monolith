"""
Orchestrator - Agent-in-the-Loop Architecture
Proactively monitors tasks, prevents stagnation, autonomously advances projects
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
from pathlib import Path

import aiofiles

class TaskState(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    STALLED = "stalled"  # No progress for X time
    BLOCKED = "blocked"  # Waiting for user input
    AUTO_ADVANCING = "auto_advancing"  # Agent working autonomously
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
    auto_approve: bool = False  # Can agent act without asking?
    stall_threshold: int = 300  # Seconds before considered stalled
    retry_count: int = 0
    max_retries: int = 3
    assigned_model: str = "default"  # Which model brain to use

class AgentOrchestrator:
    """
    Agent-in-the-Loop: Watches all activity, intervenes when stagnation detected,
    autonomously executes sub-tasks, swaps models to avoid rate limits
    """

    def __init__(self, config: Dict, llm_router, memory_manager, tool_registry, safety_layer):
        self.config = config
        self.llm_router = llm_router  # Multi-model router
        self.memory = memory_manager
        self.tools = tool_registry
        self.safety = safety_layer

        self.tasks: Dict[str, Task] = {}
        self.active = False
        self.heartbeat_interval = config.get('orchestrator', {}).get('heartbeat_interval', 30)
        self.stall_check_interval = config.get('orchestrator', {}).get('stall_detection_interval', 60)

        # Rate limiting state
        self.rate_limiters = {
            "anthropic": {"last_call": None, "min_interval": 1.0, "daily_count": 0, "daily_limit": 2000},
            "openai": {"last_call": None, "min_interval": 0.5, "daily_count": 0, "daily_limit": 10000},
            "google": {"last_call": None, "min_interval": 0.2, "daily_count": 0, "daily_limit": 1500},
            "openrouter": {"last_call": None, "min_interval": 0.1, "daily_count": 0, "daily_limit": 50000},
        }

        # Model priority from config
        self.model_chain = config.get('llm', {}).get('priority_chain', [
            "anthropic/claude-3-5-sonnet",
            "google/gemini-1.5-flash",
            "openai/gpt-4o-mini",
            "openrouter/nousresearch/hermes-3-llama-3.1-405b:free",
            "ollama/llama3.2",
        ])

        self.working_directory = os.getcwd()

    async def start(self):
        """Start the orchestrator loops"""
        self.active = True
        asyncio.create_task(self._heartbeat_loop())
        asyncio.create_task(self._stall_detection_loop())
        asyncio.create_task(self._autonomy_loop())
        print("🧠 Orchestrator started - Agent-in-the-Loop active")

    async def stop(self):
        """Graceful shutdown"""
        self.active = False
        print("🛑 Orchestrator stopped")

    async def _heartbeat_loop(self):
        """Keep systems alive, check health every 30s"""
        while self.active:
            try:
                await self._update_heartbeat()

                # Check model health
                for model_id in self.model_chain:
                    try:
                        healthy = await self.llm_router.health_check(model_id)
                        if not healthy:
                            print(f"⚠️  Model {model_id} unhealthy")
                    except:
                        pass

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
                        print(f"🚨 Task stalled: {task.title}")

                        if task.auto_approve:
                            asyncio.create_task(self._autonomous_recovery(task_id))
                        else:
                            await self._suggest_recovery_action(task)

                    elif idle_time > (task.stall_threshold * 0.5) and task.state == TaskState.ACTIVE:
                        await self._gentle_nudge(task)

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
                print(f"✅ Task recovered: {task.title}")

    async def _autonomous_recovery(self, task_id: str):
        """Agent intervenes to unblock stalled task"""
        task = self.tasks.get(task_id)
        if not task:
            return

        print(f"🤖 Autonomous recovery started for: {task.title}")
        task.state = TaskState.AUTO_ADVANCING

        prompt = f"""Task stalled: {task.title}
Description: {task.description}
Context: {json.dumps(task.context, indent=2)}
Last activity: {task.last_activity.isoformat()}

Analyze why this might be stalled and suggest 3 specific actions to move forward.
Be concise. Actionable only."""

        response = await self._call_model_with_fallback(prompt, task.assigned_model)
        task.context['recovery_analysis'] = response

        task.state = TaskState.ACTIVE
        task.last_activity = datetime.now()

    async def _suggest_recovery_action(self, task: Task):
        """Suggest action to user without auto-executing"""
        prompt = f"Task '{task.title}' appears stalled. Quick suggestion to unblock? (1 sentence)"
        suggestion = await self._call_model_with_fallback(prompt, fast=True)

        await self.memory.add_message(
            session_id=task.context.get('session_id', 'system'),
            role='system',
            content=f"💡 Suggestion for '{task.title}': {suggestion}",
            metadata={'type': 'stall_suggestion', 'task_id': task.id}
        )

    async def _gentle_nudge(self, task: Task):
        """Subtle reminder before stall threshold"""
        if not task.context.get('nudged'):
            await self.memory.add_message(
                session_id=task.context.get('session_id', 'system'),
                role='system',
                content=f"⏳ Still working on '{task.title}'?",
                metadata={'type': 'gentle_nudge', 'task_id': task.id}
            )
            task.context['nudged'] = True

    async def _call_model_with_fallback(self, prompt: str, preferred_model: str = None, 
                                       fast: bool = False) -> str:
        """Smart model selection with rate limit avoidance"""

        models_to_try = []

        if preferred_model and preferred_model != "default":
            models_to_try.append(preferred_model)

        models_to_try.extend(self.model_chain)

        for model_id in models_to_try:
            provider = model_id.split('/')[0]
            if not self._check_rate_limit(provider):
                continue

            try:
                self._record_call(provider)
                response = await self.llm_router.quick_call(prompt, model=model_id, fast=fast)
                return response
            except Exception as e:
                print(f"Model {model_id} failed: {e}")
                continue

        return "All models exhausted. Please check API keys or try later."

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
        """Update heartbeat in soul.md"""
        heartbeat_file = Path('./memory/heartbeat.json')
        data = {
            'timestamp': datetime.now().isoformat(),
            'active_tasks': len([t for t in self.tasks.values() if t.state == TaskState.ACTIVE]),
            'stalled_tasks': len([t for t in self.tasks.values() if t.state == TaskState.STALLED]),
            'models_available': len([m for m in self.model_chain 
                                   if self._check_rate_limit(m.split('/')[0])])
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
        """Execute single autonomous action for auto-advancing task"""
        if (datetime.now() - task.last_activity).seconds < 10:
            return

        if task.retry_count >= task.max_retries:
            task.state = TaskState.BLOCKED
            await self.memory.add_message(
                session_id=task.context.get('session_id', 'system'),
                role='system',
                content=f"⚠️ Max retries reached for '{task.title}'. Needs user input.",
                metadata={'type': 'max_retries', 'task_id': task.id}
            )
            return

        task.retry_count += 1
        task.last_activity = datetime.now()

    async def request_full_pc_access(self, path: str) -> bool:
        """Request access to any PC folder (escape sandbox)"""
        abs_path = Path(path).resolve()

        check = await self.safety.check_file_operation('access', str(abs_path))

        if check.requires_approval:
            print(f"🔓 Requesting access to: {abs_path}")
            if self.config.get('full_pc_access', False):
                self.working_directory = str(abs_path)
                return True
            return False

        self.working_directory = str(abs_path)
        return True

    async def _save_checkpoint(self, task: Task, checkpoint_file: Path):
        """Save task checkpoint"""
        data = {
            'task_id': task.id,
            'title': task.title,
            'state': task.state.value,
            'timestamp': datetime.now().isoformat()
        }

        async with aiofiles.open(checkpoint_file, 'w') as f:
            await f.write(json.dumps(data, indent=2))

    async def _execute_autonomous_step(self, task: Task):
        """Execute single autonomous action for auto-advancing task"""
        # Limit frequency
        if (datetime.now() - task.last_activity).seconds < 10:
            return

        # Increment retry counter
        if task.retry_count >= task.max_retries:
            task.state = TaskState.BLOCKED
            await self.memory.add_message(
                session_id=task.context.get('session_id', 'system'),
                role='system',
                content=f"⚠️ Max retries reached for '{task.title}'. Needs user input.",
                metadata={'type': 'max_retries', 'task_id': task.id}
            )
            return

        task.retry_count += 1

        # Execute based on task type
        if task.context.get('action_type') == 'file_monitor':
            # Check if file changed
            pass
        elif task.context.get('action_type') == 'command':
            # Execute shell command
            pass

        task.last_activity = datetime.now()

    async def request_full_pc_access(self, path: str) -> bool:
        """Request access to any PC folder (escape sandbox)"""
        abs_path = Path(path).resolve()

        # Safety check even for full access
        check = await self.safety.check_file_operation('access', str(abs_path))

        if check.requires_approval:
            # In real implementation, prompt user via TUI
            print(f"🔓 Requesting access to: {abs_path}")
            # For now, auto-approve if user has set full_access: true
            if self.config.get('full_pc_access', False):
                self.working_directory = str(abs_path)
                return True
            return False

        self.working_directory = str(abs_path)
        return True
