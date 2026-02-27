#!/usr/bin/env python3
"""
MULTI-AGENT ORCHESTRATOR - The Swarm Commander
==============================================
Coordinates multiple real agents:
- Spawns agent processes
- Routes tasks to appropriate agents
- Collects and aggregates results
- Manages agent lifecycle
- Balances load across agents
"""

import os
import sys
import json
import time
import asyncio
import subprocess
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from collections import defaultdict
import queue

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ..mesh.message_bus import AgentMesh, Message, MessageType
from .worker_agent import AgentConfig


@dataclass
class SpawnedAgentProcess:
    """A spawned agent process"""
    agent_id: str
    name: str
    capabilities: List[str]
    process: subprocess.Popen
    work_dir: Path
    spawned_at: float
    status: str = "spawning"
    current_task: Optional[str] = None
    stats: Dict = field(default_factory=dict)


@dataclass
class TaskAssignment:
    """Task assigned to an agent"""
    task_id: str
    task_type: str
    payload: Dict
    assigned_to: str
    assigned_at: float
    priority: int = 5
    status: str = "pending"


class MultiAgentOrchestrator:
    """
    Real multi-agent orchestrator that manages a swarm of agent processes.
    
    Features:
    - Dynamic agent spawning
    - Capability-based task routing
    - Load balancing
    - Health monitoring
    - Result aggregation
    """
    
    def __init__(self, max_agents: int = 10, work_dir: str = "./chimera_real_agents/work"):
        self.max_agents = max_agents
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        
        # Agent management
        self.agents: Dict[str, SpawnedAgentProcess] = {}
        self.agent_counter = 0
        
        # Task management - use simple queue with manual priority sorting
        self.task_queue: queue.Queue = queue.Queue()
        self.active_tasks: Dict[str, TaskAssignment] = {}
        self.completed_tasks: List[TaskAssignment] = []
        self.task_counter = 0
        
        # Capability tracking
        self.capability_index: Dict[str, Set[str]] = defaultdict(set)
        
        # Message mesh
        self.mesh = AgentMesh("main")
        
        # Callbacks
        self._task_callbacks: Dict[str, List[Callable]] = defaultdict(list)
        
        # Stats
        self.stats = {
            'agents_spawned': 0,
            'agents_killed': 0,
            'tasks_submitted': 0,
            'tasks_completed': 0,
            'tasks_failed': 0
        }
        
        # Control
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._dispatcher_thread: Optional[threading.Thread] = None
        
        # Load integration with v2 systems if available
        self._load_v2_integration()
    
    def _load_v2_integration(self):
        """Integrate with Chimera v2 systems"""
        try:
            from chimera_v2.core.orchestrator import ChimeraOrchestrator
            from chimera_v2.core.soul_engine import SoulEngine
            self.v2_available = True
        except ImportError:
            self.v2_available = False
    
    def start(self):
        """Start the orchestrator"""
        print("[ORCHESTRATOR] Starting Multi-Agent System...")
        self._running = True
        
        # Start mesh
        self.mesh.start()
        
        # Start monitor thread
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        
        # Start dispatcher thread
        self._dispatcher_thread = threading.Thread(target=self._dispatcher_loop, daemon=True)
        self._dispatcher_thread.start()
        
        print(f"[ORCHESTRATOR] Ready. Max agents: {self.max_agents}")
    
    def stop(self):
        """Stop the orchestrator and all agents"""
        print("[ORCHESTRATOR] Stopping...")
        self._running = False
        
        # Kill all agents
        for agent in list(self.agents.values()):
            self.kill_agent(agent.agent_id)
        
        # Stop mesh
        self.mesh.stop()
        
        print("[ORCHESTRATOR] Stopped")
    
    def spawn_agent(self, capabilities: List[str], name: Optional[str] = None) -> Optional[str]:
        """Spawn a new agent process"""
        if len(self.agents) >= self.max_agents:
            print(f"[ORCHESTRATOR] Max agents reached ({self.max_agents})")
            return None
        
        self.agent_counter += 1
        agent_id = f"agent_{self.agent_counter}_{int(time.time())}"
        name = name or f"Agent-{self.agent_counter}"
        
        agent_work_dir = self.work_dir / agent_id
        agent_work_dir.mkdir(parents=True, exist_ok=True)
        
        # Prepare agent config
        config = AgentConfig(
            agent_id=agent_id,
            name=name,
            capabilities=capabilities,
            work_dir=str(self.work_dir)
        )
        
        # Start agent process
        try:
            cmd = [
                sys.executable,
                "-m", "chimera_real_agents.core.worker_agent",
                "--agent-id", agent_id,
                "--name", name,
                "--capabilities", ",".join(capabilities),
                "--work-dir", str(self.work_dir)
            ]
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            agent_proc = SpawnedAgentProcess(
                agent_id=agent_id,
                name=name,
                capabilities=capabilities,
                process=process,
                work_dir=agent_work_dir,
                spawned_at=time.time()
            )
            
            self.agents[agent_id] = agent_proc
            
            # Update capability index
            for cap in capabilities:
                self.capability_index[cap].add(agent_id)
            
            # Register with mesh
            self.mesh.register_agent(agent_id, capabilities, {'name': name})
            
            self.stats['agents_spawned'] += 1
            
            print(f"[ORCHESTRATOR] Spawned {agent_id} ({name}) with capabilities: {capabilities}")
            return agent_id
            
        except Exception as e:
            print(f"[ORCHESTRATOR] Failed to spawn agent: {e}")
            return None
    
    def kill_agent(self, agent_id: str) -> bool:
        """Kill an agent process"""
        if agent_id not in self.agents:
            return False
        
        agent = self.agents[agent_id]
        
        try:
            agent.process.terminate()
            agent.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            agent.process.kill()
        except Exception as e:
            print(f"[ORCHESTRATOR] Error killing {agent_id}: {e}")
        
        # Remove from tracking
        del self.agents[agent_id]
        
        # Update capability index
        for cap in list(self.capability_index.keys()):
            self.capability_index[cap].discard(agent_id)
        
        # Unregister from mesh
        self.mesh.unregister_agent(agent_id)
        
        self.stats['agents_killed'] += 1
        print(f"[ORCHESTRATOR] Killed {agent_id}")
        return True
    
    def submit_task(self, task_type: str, payload: Dict[str, Any],
                   required_capabilities: Optional[List[str]] = None,
                   priority: int = 5, callback: Optional[Callable] = None) -> str:
        """Submit a task to the queue"""
        self.task_counter += 1
        task_id = f"task_{self.task_counter}_{int(time.time()*1000)}"
        
        assignment = TaskAssignment(
            task_id=task_id,
            task_type=task_type,
            payload=payload,
            assigned_to="",  # Not assigned yet
            assigned_at=0,
            priority=priority
        )
        
        # Add to queue with priority info
        self.task_queue.put((priority, time.time(), assignment))
        
        # Store for tracking
        self.active_tasks[task_id] = assignment
        
        if callback:
            self._task_callbacks[task_id].append(callback)
        
        self.stats['tasks_submitted'] += 1
        print(f"[ORCHESTRATOR] Submitted task {task_id}: {task_type}")
        
        return task_id
    
    def _dispatcher_loop(self):
        """Background thread to dispatch tasks to agents"""
        pending_tasks = []  # Local list for priority management
        
        while self._running:
            try:
                # Collect tasks from queue
                while not self.task_queue.empty():
                    try:
                        priority, timestamp, assignment = self.task_queue.get_nowait()
                        pending_tasks.append((priority, timestamp, assignment))
                    except queue.Empty:
                        break
                
                # Sort by priority
                pending_tasks.sort(key=lambda x: (x[0], x[1]))
                
                # Try to dispatch
                still_pending = []
                for priority, timestamp, assignment in pending_tasks:
                    agent_id = self._find_agent_for_task(assignment)
                    
                    if agent_id:
                        self._assign_task_to_agent(assignment, agent_id)
                    else:
                        # Re-queue with increased priority number (lower priority)
                        still_pending.append((min(priority + 1, 10), timestamp, assignment))
                
                pending_tasks = still_pending
                
                time.sleep(0.5)
                
            except Exception as e:
                print(f"[ORCHESTRATOR] Dispatcher error: {e}")
                time.sleep(1)
    
    def _find_agent_for_task(self, assignment: TaskAssignment) -> Optional[str]:
        """Find an idle agent that can handle this task"""
        # Look for agents with matching capability
        capable_agents: Set[str] = set()
        
        if assignment.task_type in self.capability_index:
            capable_agents = self.capability_index[assignment.task_type].copy()
        else:
            # Find agents with any capability
            capable_agents = set(self.agents.keys())
        
        # Find idle agent
        for agent_id in capable_agents:
            agent = self.agents.get(agent_id)
            if agent and agent.status == "idle" and not agent.current_task:
                return agent_id
        
        return None
    
    def _assign_task_to_agent(self, assignment: TaskAssignment, agent_id: str):
        """Assign a task to a specific agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return
        
        assignment.assigned_to = agent_id
        assignment.assigned_at = time.time()
        assignment.status = "assigned"
        
        agent.current_task = assignment.task_id
        agent.status = "working"
        
        # Write task to agent's task directory
        task_file = agent.work_dir / "tasks" / f"{assignment.task_id}.json"
        task_file.parent.mkdir(parents=True, exist_ok=True)
        
        task_data = {
            'task_id': assignment.task_id,
            'type': assignment.task_type,
            'payload': assignment.payload,
            'priority': assignment.priority
        }
        task_file.write_text(json.dumps(task_data, indent=2))
        
        print(f"[ORCHESTRATOR] Assigned {assignment.task_id} to {agent_id}")
    
    def _monitor_loop(self):
        """Background thread to monitor agents and collect results"""
        while self._running:
            try:
                # Check agent health
                for agent_id, agent in list(self.agents.items()):
                    # Check if process is alive
                    if agent.process.poll() is not None:
                        print(f"[ORCHESTRATOR] Agent {agent_id} died unexpectedly")
                        self.kill_agent(agent_id)
                        continue
                    
                    # Read heartbeat
                    hb_file = agent.work_dir / "memory" / "heartbeat.json"
                    if hb_file.exists():
                        try:
                            hb = json.loads(hb_file.read_text())
                            agent.status = hb.get('state', 'unknown').lower()
                        except:
                            pass
                    
                    # Check for completed tasks
                    results_dir = agent.work_dir / "results"
                    if results_dir.exists():
                        for result_file in results_dir.glob("*.json"):
                            try:
                                result = json.loads(result_file.read_text())
                                task_id = result.get('task_id')
                                
                                if task_id in self.active_tasks:
                                    self._handle_task_completion(task_id, result)
                                    result_file.unlink()
                                
                                # Clear agent's current task
                                if agent.current_task == task_id:
                                    agent.current_task = None
                                    agent.status = "idle"
                                    
                            except Exception as e:
                                print(f"[ORCHESTRATOR] Error reading result: {e}")
                
                time.sleep(1)
                
            except Exception as e:
                print(f"[ORCHESTRATOR] Monitor error: {e}")
    
    def _handle_task_completion(self, task_id: str, result: Dict):
        """Handle a completed task"""
        assignment = self.active_tasks.pop(task_id, None)
        if assignment:
            assignment.status = "completed" if result.get('success') else "failed"
            self.completed_tasks.append(assignment)
            
            if result.get('success'):
                self.stats['tasks_completed'] += 1
            else:
                self.stats['tasks_failed'] += 1
            
            print(f"[ORCHESTRATOR] Task {task_id} completed: {assignment.status}")
            
            # Trigger callbacks
            for callback in self._task_callbacks.get(task_id, []):
                try:
                    callback(task_id, result)
                except Exception as e:
                    print(f"[ORCHESTRATOR] Callback error: {e}")
            
            del self._task_callbacks[task_id]
    
    def get_agent_status(self, agent_id: str) -> Optional[Dict]:
        """Get status of a specific agent"""
        if agent_id not in self.agents:
            return None
        
        agent = self.agents[agent_id]
        return {
            'agent_id': agent_id,
            'name': agent.name,
            'status': agent.status,
            'capabilities': agent.capabilities,
            'current_task': agent.current_task,
            'uptime': time.time() - agent.spawned_at
        }
    
    def get_all_agents(self) -> List[Dict]:
        """Get status of all agents"""
        return [self.get_agent_status(aid) for aid in self.agents.keys()]
    
    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """Get status of a task"""
        if task_id in self.active_tasks:
            assignment = self.active_tasks[task_id]
            return {
                'task_id': task_id,
                'status': assignment.status,
                'assigned_to': assignment.assigned_to,
                'task_type': assignment.task_type
            }
        
        # Check completed
        for assignment in self.completed_tasks:
            if assignment.task_id == task_id:
                return {
                    'task_id': task_id,
                    'status': 'completed',
                    'assigned_to': assignment.assigned_to,
                    'task_type': assignment.task_type
                }
        
        return None
    
    def get_stats(self) -> Dict:
        """Get orchestrator statistics"""
        return {
            **self.stats,
            'active_agents': len(self.agents),
            'active_tasks': len(self.active_tasks),
            'completed_tasks': len(self.completed_tasks),
            'queue_size': self.task_queue.qsize()
        }
