"""
Multi-Agent Orchestrator
Manages specialized agents, task delegation, and inter-agent communication
"""
import os
import json
import asyncio
from typing import Dict, List, Optional, Any, AsyncGenerator
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class Task:
    id: str
    agent_id: str
    description: str
    status: TaskStatus
    context: Dict[str, Any] = field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None

@dataclass
class Agent:
    id: str
    name: str
    type: str
    model: Optional[str]
    system_prompt: str
    tools: List[str]
    auto_approve: List[str]
    status: str = "idle"
    current_task: Optional[str] = None

class AgentOrchestrator:
    """Orchestrates multiple specialized agents"""
    
    def __init__(self):
        self.agents: Dict[str, Agent] = {}
        self.tasks: Dict[str, Task] = {}
        self.message_bus: asyncio.Queue = asyncio.Queue()
        self._lock = asyncio.Lock()
        self._model_router = None
        self._memory = None
    
    def set_dependencies(self, model_router, memory):
        """Set dependencies to avoid circular imports"""
        self._model_router = model_router
        self._memory = memory
    
    async def register_agent(self, config: Dict[str, Any]) -> Agent:
        """Register a new agent"""
        agent = Agent(
            id=config['id'],
            name=config['name'],
            type=config.get('type', 'general'),
            model=config.get('model'),
            system_prompt=config.get('system_prompt', 'You are a helpful assistant.'),
            tools=config.get('tools', ['read_file', 'write_file', 'shell']),
            auto_approve=config.get('auto_approve', [])
        )
        
        async with self._lock:
            self.agents[agent.id] = agent
        
        return agent
    
    async def unregister_agent(self, agent_id: str):
        """Unregister an agent"""
        async with self._lock:
            if agent_id in self.agents:
                del self.agents[agent_id]
    
    async def execute_task(self, agent_id: str, task_description: str, 
                          context: Dict = None) -> Dict:
        """Execute a task with an agent"""
        if agent_id not in self.agents:
            return {'success': False, 'error': 'Agent not found'}
        
        agent = self.agents[agent_id]
        
        # Create task
        task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{id(task_description) % 10000}"
        task = Task(
            id=task_id,
            agent_id=agent_id,
            description=task_description,
            status=TaskStatus.RUNNING,
            context=context or {}
        )
        
        async with self._lock:
            self.tasks[task_id] = task
            agent.status = "busy"
            agent.current_task = task_id
        
        try:
            # Build messages
            messages = [
                {'role': 'system', 'content': agent.system_prompt},
                {'role': 'user', 'content': self._build_task_prompt(task)}
            ]
            
            # Get response from model
            if self._model_router:
                result = await self._model_router.route_request(
                    messages=messages,
                    preferred_model=agent.model
                )
                
                if result['success']:
                    task.result = result['response']['content']
                    task.status = TaskStatus.COMPLETED
                else:
                    task.error = result.get('error', 'Unknown error')
                    task.status = TaskStatus.FAILED
            else:
                task.error = 'Model router not available'
                task.status = TaskStatus.FAILED
        
        except Exception as e:
            task.error = str(e)
            task.status = TaskStatus.FAILED
        
        finally:
            task.completed_at = datetime.now().isoformat()
            agent.status = "idle"
            agent.current_task = None
        
        return {
            'task_id': task_id,
            'status': task.status.value,
            'result': task.result,
            'error': task.error
        }
    
    async def stream_task(self, agent_id: str, task_description: str) -> AsyncGenerator[Dict, None]:
        """Execute a task and stream updates"""
        if agent_id not in self.agents:
            yield {'type': 'error', 'message': 'Agent not found'}
            return
        
        agent = self.agents[agent_id]
        
        yield {'type': 'status', 'message': f'Agent {agent.name} starting task...'}
        
        messages = [
            {'role': 'system', 'content': agent.system_prompt},
            {'role': 'user', 'content': task_description}
        ]
        
        if self._model_router:
            async for chunk in self._model_router.stream_request(messages, agent.model):
                if 'chunk' in chunk:
                    yield {'type': 'chunk', 'content': chunk['chunk']}
                elif 'error' in chunk:
                    yield {'type': 'error', 'message': chunk['error']}
        
        yield {'type': 'complete'}
    
    async def chat(self, agent_id: str, message: str, session_id: Optional[str] = None) -> Dict:
        """Chat with a specific agent"""
        if agent_id not in self.agents:
            return {'success': False, 'error': 'Agent not found'}
        
        agent = self.agents[agent_id]
        
        # Get conversation history if session provided
        messages = [{'role': 'system', 'content': agent.system_prompt}]
        
        if session_id and self._memory:
            session = await self._memory.get_session(session_id)
            if session:
                for msg in session['messages'][-10:]:  # Last 10 messages
                    messages.append({'role': msg['role'], 'content': msg['content']})
        
        messages.append({'role': 'user', 'content': message})
        
        if self._model_router:
            result = await self._model_router.route_request(
                messages=messages,
                preferred_model=agent.model
            )
            
            if result['success']:
                # Save to memory if session provided
                if session_id and self._memory:
                    await self._memory.add_message(session_id, 'user', message)
                    await self._memory.add_message(session_id, 'assistant', result['response']['content'])
                
                return {
                    'success': True,
                    'response': result['response']['content'],
                    'model': result['model']
                }
            else:
                return {'success': False, 'error': result.get('error')}
        else:
            return {'success': False, 'error': 'Model router not available'}
    
    def _build_task_prompt(self, task: Task) -> str:
        """Build prompt for task execution"""
        prompt = f"""Task: {task.description}

Context:
"""
        for key, value in task.context.items():
            prompt += f"- {key}: {value}\n"
        
        prompt += """
Please complete this task. If you need to use tools, describe what you would do.
Available tools: file operations, shell commands, web search (describe your approach).
"""
        return prompt
    
    async def delegate_task(self, task_description: str, required_capabilities: List[str] = None) -> Dict:
        """Automatically delegate task to most suitable agent"""
        # Find best agent
        best_agent = None
        best_score = -1
        
        for agent in self.agents.values():
            if agent.status != "idle":
                continue
            
            score = 0
            
            # Check capabilities
            if required_capabilities:
                for cap in required_capabilities:
                    if cap in agent.tools or cap in agent.type:
                        score += 1
            
            # Prefer agents with specific matching types
            if agent.type in task_description.lower():
                score += 2
            
            if score > best_score:
                best_score = score
                best_agent = agent
        
        if not best_agent:
            return {'success': False, 'error': 'No suitable agent available'}
        
        return await self.execute_task(best_agent.id, task_description)
    
    async def get_agent_status(self, agent_id: str) -> Optional[Dict]:
        """Get agent status"""
        if agent_id not in self.agents:
            return None
        
        agent = self.agents[agent_id]
        return {
            'id': agent.id,
            'name': agent.name,
            'type': agent.type,
            'status': agent.status,
            'current_task': agent.current_task,
            'tools': agent.tools
        }
    
    async def list_agents(self) -> List[Dict]:
        """List all agents with status"""
        return [
            {
                'id': agent.id,
                'name': agent.name,
                'type': agent.type,
                'status': agent.status,
                'current_task': agent.current_task
            }
            for agent in self.agents.values()
        ]
