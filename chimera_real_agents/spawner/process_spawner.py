#!/usr/bin/env python3
"""
REAL AGENT SPAWNER - True Process Isolation
============================================
Spawns real agent processes with:
- Full process isolation
- Capability-based specialization
- TWAG economic model integration
- Health monitoring
- Graceful lifecycle management
"""

import os
import sys
import json
import time
import signal
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


class SpawnError(Exception):
    """Error spawning agent"""
    pass


@dataclass
class SpawnSpec:
    """Specification for spawning an agent"""
    agent_type: str
    capabilities: List[str]
    name: Optional[str] = None
    memory_limit_mb: int = 512
    cpu_limit_percent: int = 50
    work_dir: Optional[str] = None
    env_vars: Dict[str, str] = field(default_factory=dict)
    twag_budget: int = 100  # Economic budget for this agent


class RealAgentSpawner:
    """
    Spawns real agent processes with full isolation.
    
    Each spawned agent:
    - Runs in its own Python process
    - Has isolated working directory
    - Can be monitored and controlled
    - Reports health and results
    """
    
    def __init__(self, base_work_dir: str = "./chimera_real_agents/work"):
        self.base_work_dir = Path(base_work_dir)
        self.base_work_dir.mkdir(parents=True, exist_ok=True)
        
        self.spawned: Dict[str, Dict] = {}
        self.spawn_counter = 0
        
        # Economic tracking
        self.twag_balance = 1000
        self.twag_spent = 0
    
    def calculate_cost(self, spec: SpawnSpec) -> int:
        """Calculate TWAG cost to spawn this agent"""
        base_cost = 25
        capability_cost = len(spec.capabilities) * 10
        memory_cost = spec.memory_limit_mb // 100
        
        return base_cost + capability_cost + memory_cost
    
    def can_spawn(self, spec: SpawnSpec) -> tuple[bool, str]:
        """Check if we can spawn this agent"""
        cost = self.calculate_cost(spec)
        
        if cost > self.twag_balance:
            return False, f"Insufficient TWAG: need {cost}, have {self.twag_balance}"
        
        return True, "OK"
    
    def spawn(self, spec: SpawnSpec) -> Optional[str]:
        """Spawn a new agent process"""
        can, reason = self.can_spawn(spec)
        if not can:
            raise SpawnError(reason)
        
        # Deduct cost
        cost = self.calculate_cost(spec)
        self.twag_balance -= cost
        self.twag_spent += cost
        
        self.spawn_counter += 1
        agent_id = f"{spec.agent_type}_{self.spawn_counter}_{int(time.time())}"
        name = spec.name or f"{spec.agent_type.title()}-{self.spawn_counter}"
        
        work_dir = self.base_work_dir / agent_id
        work_dir.mkdir(parents=True, exist_ok=True)
        
        # Prepare environment
        env = os.environ.copy()
        env.update(spec.env_vars)
        env['AGENT_ID'] = agent_id
        env['AGENT_NAME'] = name
        env['AGENT_WORK_DIR'] = str(work_dir)
        
        # Build command
        cmd = [
            sys.executable,
            "-m", "chimera_real_agents.core.worker_agent",
            "--agent-id", agent_id,
            "--name", name,
            "--capabilities", ",".join(spec.capabilities),
            "--work-dir", str(self.base_work_dir)
        ]
        
        try:
            # Spawn process
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                cwd=str(work_dir)
            )
            
            # Store tracking info
            self.spawned[agent_id] = {
                'agent_id': agent_id,
                'name': name,
                'spec': spec,
                'process': process,
                'work_dir': work_dir,
                'spawned_at': time.time(),
                'cost': cost,
                'status': 'spawning'
            }
            
            print(f"[SPAWNER] Spawned {agent_id} ({name}) for {cost} TWAG")
            return agent_id
            
        except Exception as e:
            # Refund on failure
            self.twag_balance += cost
            self.twag_spent -= cost
            raise SpawnError(f"Failed to spawn: {e}")
    
    def kill(self, agent_id: str, grace_period: int = 5) -> bool:
        """Kill a spawned agent"""
        if agent_id not in self.spawned:
            return False
        
        info = self.spawned[agent_id]
        process = info['process']
        
        try:
            # Try graceful termination
            process.terminate()
            try:
                process.wait(timeout=grace_period)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            
            info['status'] = 'killed'
            print(f"[SPAWNER] Killed {agent_id}")
            return True
            
        except Exception as e:
            print(f"[SPAWNER] Error killing {agent_id}: {e}")
            return False
    
    def get_status(self, agent_id: str) -> Optional[Dict]:
        """Get status of a spawned agent"""
        if agent_id not in self.spawned:
            return None
        
        info = self.spawned[agent_id]
        process = info['process']
        
        # Check process state
        poll = process.poll()
        if poll is None:
            status = 'running'
        else:
            status = f'exited({poll})'
        
        return {
            'agent_id': agent_id,
            'name': info['name'],
            'status': status,
            'uptime': time.time() - info['spawned_at'],
            'cost': info['cost'],
            'capabilities': info['spec'].capabilities
        }
    
    def list_agents(self) -> List[Dict]:
        """List all spawned agents"""
        return [self.get_status(aid) for aid in self.spawned.keys()]
    
    def get_stats(self) -> Dict:
        """Get spawner statistics"""
        return {
            'twag_balance': self.twag_balance,
            'twag_spent': self.twag_spent,
            'agents_spawned': len(self.spawned),
            'active_agents': sum(
                1 for info in self.spawned.values()
                if info['process'].poll() is None
            )
        }
