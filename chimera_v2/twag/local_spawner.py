#!/usr/bin/env python3
"""
TWAG LOCAL SPAWNER - Task-Based Agent Generation
=================================================
TWAG (Task-Weighted Agent Generation) system for spawning specialized
agents on local tasks, builds, and projects.

Each agent costs TWAG to spawn based on:
- Task complexity
- Required capabilities  
- Expected duration
- Resource requirements
"""

import json
import hashlib
import time
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto
import subprocess
import threading
import queue

class AgentCapability(Enum):
    """Available agent capabilities"""
    CODE = "code"                    # Code generation/editing
    ANALYSIS = "analysis"            # Code review, analysis
    RESEARCH = "research"            # Information gathering
    DEBUG = "debug"                  # Debugging assistance
    ARCHITECT = "architect"          # System design
    TEST = "test"                    # Testing, QA
    DOCUMENT = "document"            # Documentation
    SHELL = "shell"                  # Shell command execution
    WEB = "web"                      # Web search/scrape
    GIT = "git"                      # Git operations

class TaskComplexity(Enum):
    """Complexity tiers affect TWAG cost"""
    TRIVIAL = 10        # Quick tasks (< 5 min)
    SIMPLE = 25         # Simple tasks (5-15 min)
    MODERATE = 50       # Standard tasks (15-60 min)
    COMPLEX = 100       # Complex tasks (1-4 hours)
    EPIC = 250          # Major undertakings (4+ hours)
    LEGENDARY = 500     # Transformational work

@dataclass
class SpawnedAgent:
    """A running agent instance"""
    agent_id: str
    name: str
    task_description: str
    capabilities: List[AgentCapability]
    complexity: TaskComplexity
    
    # Runtime
    process: Optional[subprocess.Popen] = None
    status: str = "spawning"  # spawning, active, paused, completed, error
    
    # Metrics
    spawned_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    twag_cost: int = 0
    
    # I/O
    message_queue: queue.Queue = field(default_factory=queue.Queue)
    output_buffer: List[str] = field(default_factory=list)
    
    # Context
    working_directory: str = "."
    context: Dict[str, Any] = field(default_factory=dict)
    
    def runtime_seconds(self) -> float:
        if self.completed_at:
            return self.completed_at - (self.started_at or self.spawned_at)
        return time.time() - (self.started_at or self.spawned_at)

class TaskManifest:
    """Describes a task for agent spawning"""
    def __init__(self, description: str, complexity: TaskComplexity,
                 capabilities: List[AgentCapability],
                 inputs: Optional[Dict] = None,
                 expected_outputs: Optional[List[str]] = None,
                 constraints: Optional[List[str]] = None):
        self.description = description
        self.complexity = complexity
        self.capabilities = capabilities
        self.inputs = inputs or {}
        self.expected_outputs = expected_outputs or []
        self.constraints = constraints or []
    
    def calculate_cost(self) -> int:
        """Calculate TWAG cost to spawn this agent"""
        base_cost = self.complexity.value
        
        # Capability multiplier
        capability_multiplier = 1.0 + (len(self.capabilities) - 1) * 0.1
        
        # Complexity of inputs
        input_complexity = len(str(self.inputs)) / 1000  # Per KB of context
        
        total = int(base_cost * capability_multiplier + input_complexity)
        return max(self.complexity.value, total)  # Never less than base

class TWAGLocalSpawner:
    """
    Local agent spawning system using TWAG economics
    
    Features:
    - Dynamic cost calculation based on task specs
    - Capability-based agent specialization
    - Process isolation for spawned agents
    - Resource tracking and limits
    - Integration with Kimi Bridge for AI capabilities
    """
    
    SPAWN_DIR = Path("./chimera_v2/twag/spawned")
    
    def __init__(self, wallet_address: Optional[str] = None):
        self.wallet = wallet_address or "LOCAL_WALLET"
        self.spawn_dir = self.SPAWN_DIR
        self.spawn_dir.mkdir(parents=True, exist_ok=True)
        
        # Active agents
        self.agents: Dict[str, SpawnedAgent] = {}
        
        # TWAG balance tracking
        self.twag_balance: int = self._load_balance()
        self.spent_twag: int = 0
        self.earned_twag: int = 0
        
        # Rate limiting
        self.spawn_history: List[float] = []  # Timestamps of spawns
        self.max_spawns_per_hour = 20
        
        # Callbacks
        self._spawn_listeners: List[Callable] = []
        self._completion_listeners: List[Callable] = []
    
    def _load_balance(self) -> int:
        """Load TWAG balance from disk"""
        balance_file = self.spawn_dir / "wallet.json"
        if balance_file.exists():
            data = json.loads(balance_file.read_text())
            return data.get('balance', 1000)  # Start with 1000
        return 1000  # Default starting balance
    
    def _save_balance(self):
        """Persist TWAG balance"""
        balance_file = self.spawn_dir / "wallet.json"
        data = {
            'wallet': self.wallet,
            'balance': self.twag_balance,
            'spent': self.spent_twag,
            'earned': self.earned_twag,
            'updated': time.time()
        }
        balance_file.write_text(json.dumps(data, indent=2))
    
    # =========================================================================
    # SPAWNING
    # =========================================================================
    
    def can_spawn(self, manifest: TaskManifest) -> tuple[bool, str]:
        """
        Check if spawning is possible
        Returns (can_spawn, reason)
        """
        cost = manifest.calculate_cost()
        
        # Check balance
        if cost > self.twag_balance:
            return False, f"Insufficient TWAG: need {cost}, have {self.twag_balance}"
        
        # Check rate limit
        now = time.time()
        hour_ago = now - 3600
        recent_spawns = [t for t in self.spawn_history if t > hour_ago]
        if len(recent_spawns) >= self.max_spawns_per_hour:
            return False, f"Rate limit: {self.max_spawns_per_hour} spawns per hour"
        
        return True, "OK"
    
    def spawn(self, manifest: TaskManifest, 
              working_dir: Optional[str] = None) -> Optional[SpawnedAgent]:
        """
        Spawn a new agent for the task
        """
        can, reason = self.can_spawn(manifest)
        if not can:
            print(f"[TWAG] Spawn rejected: {reason}")
            return None
        
        # Calculate and deduct cost
        cost = manifest.calculate_cost()
        self.twag_balance -= cost
        self.spent_twag += cost
        self.spawn_history.append(time.time())
        
        # Create agent
        agent_id = f"AGENT_{hashlib.sha256(str(time.time()).encode()).hexdigest()[:10].upper()}"
        
        agent = SpawnedAgent(
            agent_id=agent_id,
            name=self._generate_agent_name(manifest.capabilities),
            task_description=manifest.description,
            capabilities=manifest.capabilities,
            complexity=manifest.complexity,
            twag_cost=cost,
            working_directory=working_dir or ".",
            context={
                'inputs': manifest.inputs,
                'expected_outputs': manifest.expected_outputs,
                'constraints': manifest.constraints
            }
        )
        
        self.agents[agent_id] = agent
        
        # Start the agent process
        self._start_agent_process(agent)
        
        self._save_balance()
        
        # Notify
        for listener in self._spawn_listeners:
            try:
                listener(agent)
            except:
                pass
        
        print(f"[TWAG] Spawned {agent_id} ({agent.name}) for {cost} TWAG")
        print(f"[TWAG] Task: {manifest.description[:60]}...")
        print(f"[TWAG] Balance: {self.twag_balance} TWAG")
        
        return agent
    
    def _generate_agent_name(self, capabilities: List[AgentCapability]) -> str:
        """Generate a name based on capabilities"""
        import random
        
        capability_themes = {
            AgentCapability.CODE: ["Coder", "Scripter", "Dev"],
            AgentCapability.ANALYSIS: ["Analyst", "Inspector", "Reviewer"],
            AgentCapability.RESEARCH: ["Researcher", "Seeker", "Investigator"],
            AgentCapability.DEBUG: ["Debugger", "Fixer", "Sleuth"],
            AgentCapability.ARCHITECT: ["Architect", "Designer", "Planner"],
            AgentCapability.TEST: ["Tester", "QA", "Verifier"],
            AgentCapability.DOCUMENT: ["Scribe", "Writer", "Documenter"],
            AgentCapability.SHELL: ["Executor", "Runner", "Operator"],
            AgentCapability.WEB: ["Crawler", "Scout", "Netrunner"],
            AgentCapability.GIT: ["Keeper", "Historian", "Tracker"]
        }
        
        # Pick from primary capability
        if capabilities:
            primary = capabilities[0]
            names = capability_themes.get(primary, ["Agent"])
            return random.choice(names) + random.choice(["Alpha", "Beta", "Gamma", "Prime"])
        
        return "Agent" + random.choice(["One", "Two", "X", "Prime"])
    
    def _start_agent_process(self, agent: SpawnedAgent):
        """Start the agent as a subprocess or thread"""
        # For local execution, we'll use a thread-based approach
        # For production, this could spawn actual containerized processes
        
        agent.status = "active"
        agent.started_at = time.time()
        
        # Create agent script
        script_path = self._create_agent_script(agent)
        
        # Start process
        try:
            agent.process = subprocess.Popen(
                ['python', str(script_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=agent.working_directory
            )
            
            # Start output monitoring thread
            threading.Thread(
                target=self._monitor_agent_output,
                args=(agent,),
                daemon=True
            ).start()
            
        except Exception as e:
            agent.status = "error"
            agent.output_buffer.append(f"Spawn error: {e}")
    
    def _create_agent_script(self, agent: SpawnedAgent) -> Path:
        """Create the agent's execution script"""
        script_path = self.spawn_dir / f"{agent.agent_id}.py"
        
        capabilities_str = ', '.join(f'"{c.value}"' for c in agent.capabilities)
        
        script = f'''#!/usr/bin/env python3
"""
Auto-generated agent: {agent.name}
Agent ID: {agent.agent_id}
Task: {agent.task_description}
"""

import sys
import json
import time

AGENT_ID = "{agent.agent_id}"
CAPABILITIES = [{capabilities_str}]
TASK = """{agent.task_description}"""

CONTEXT = {json.dumps(agent.context, indent=2)}

def main():
    print(f"[AGENT] {{AGENT_ID}} starting...")
    print(f"[AGENT] Capabilities: {{CAPABILITIES}}")
    print(f"[AGENT] Task: {{TASK[:100]}}...")
    
    # Simulate work
    time.sleep(1)
    
    # TODO: Connect to Kimi Bridge for actual AI processing
    
    print("[AGENT] Task completed")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''
        
        script_path.write_text(script)
        return script_path
    
    def _monitor_agent_output(self, agent: SpawnedAgent):
        """Monitor agent process output"""
        if not agent.process:
            return
        
        try:
            for line in agent.process.stdout:
                line = line.strip()
                agent.output_buffer.append(line)
                print(f"[{agent.agent_id}] {line}")
            
            # Wait for completion
            agent.process.wait()
            
            if agent.process.returncode == 0:
                agent.status = "completed"
                agent.completed_at = time.time()
                self._reward_completion(agent)
            else:
                agent.status = "error"
                stderr = agent.process.stderr.read()
                agent.output_buffer.append(f"Error: {stderr}")
            
            # Notify completion
            for listener in self._completion_listeners:
                try:
                    listener(agent)
                except:
                    pass
                    
        except Exception as e:
            agent.status = "error"
            agent.output_buffer.append(f"Monitor error: {e}")
    
    def _reward_completion(self, agent: SpawnedAgent):
        """Reward successful completion with TWAG"""
        # Refund partial cost for success
        reward = int(agent.twag_cost * 0.3)
        self.twag_balance += reward
        self.earned_twag += reward
        self._save_balance()
        
        print(f"[TWAG] {agent.agent_id} completed! Reward: +{reward} TWAG")
    
    # =========================================================================
    # MANAGEMENT
    # =========================================================================
    
    def get_agent(self, agent_id: str) -> Optional[SpawnedAgent]:
        """Get agent by ID"""
        return self.agents.get(agent_id)
    
    def list_agents(self, status: Optional[str] = None) -> List[SpawnedAgent]:
        """List agents, optionally filtered by status"""
        agents = list(self.agents.values())
        if status:
            agents = [a for a in agents if a.status == status]
        return agents
    
    def kill_agent(self, agent_id: str) -> bool:
        """Force kill an agent"""
        agent = self.agents.get(agent_id)
        if not agent or not agent.process:
            return False
        
        try:
            agent.process.terminate()
            agent.status = "killed"
            return True
        except:
            return False
    
    def send_message(self, agent_id: str, message: str) -> bool:
        """Send message to running agent"""
        agent = self.agents.get(agent_id)
        if not agent:
            return False
        
        agent.message_queue.put(message)
        return True
    
    # =========================================================================
    # ECONOMICS
    # =========================================================================
    
    def get_balance(self) -> Dict:
        """Get TWAG balance info"""
        return {
            'balance': self.twag_balance,
            'spent': self.spent_twag,
            'earned': self.earned_twag,
            'net': self.earned_twag - self.spent_twag,
            'active_agents': len([a for a in self.agents.values() if a.status == 'active'])
        }
    
    def estimate_cost(self, manifest: TaskManifest) -> Dict:
        """Get cost estimate without spawning"""
        cost = manifest.calculate_cost()
        return {
            'estimated_cost': cost,
            'current_balance': self.twag_balance,
            'can_afford': cost <= self.twag_balance,
            'deficit': max(0, cost - self.twag_balance)
        }
    
    def deposit_twag(self, amount: int, source: str = "external"):
        """Add TWAG to balance"""
        self.twag_balance += amount
        self._save_balance()
        print(f"[TWAG] Deposited {amount} from {source}")
