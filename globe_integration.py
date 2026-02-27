#!/usr/bin/env python3
"""
GLOBE INTEGRATION MODULE
Connects the 3D globe visualization to the Chimera Control Center

This module:
1. Serves the globe HTML
2. Provides WebSocket updates for agent positions
3. Maps real tasks to agent journeys on the globe
4. Broadcasts task progress as travel animations
"""

import json
import asyncio
import random
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from fastapi import WebSocket
import math

# Agent journey states
JOURNEY_WAITING = "waiting"
JOURNEY_TRAVELING = "traveling"
JOURNEY_COMPLETED = "completed"

@dataclass
class GlobeAgent:
    """Represents an agent on the globe"""
    id: str
    name: str
    color: str  # hex color
    state: str = JOURNEY_WAITING
    current_task: Optional[str] = None
    path: List[Dict[str, float]] = None
    current_step: int = 0
    progress: float = 0.0
    total_steps: int = 0
    wait_time: float = 0.0
    capabilities: List[str] = None
    
    def __post_init__(self):
        if self.path is None:
            self.path = []
        if self.capabilities is None:
            self.capabilities = []


class GlobeIntegration:
    """
    Integrates the 3D globe with the multi-agent system.
    Maps real agent tasks to visual journeys on the planet.
    """
    
    # Colors for different agent types
    AGENT_COLORS = [
        "#ff6b6b", "#4ecdc4", "#ffd93d", "#6bcb77",
        "#9b59b6", "#e74c3c", "#3498db", "#f39c12",
        "#1abc9c", "#e67e22", "#95a5a6", "#34495e"
    ]
    
    # Task type to journey characteristics
    TASK_JOURNEY_CONFIG = {
        "shell": {"speed": 0.8, "waypoints": 3, "color_offset": 0},
        "code_review": {"speed": 0.5, "waypoints": 5, "color_offset": 1},
        "ai_code": {"speed": 0.6, "waypoints": 6, "color_offset": 2},
        "ai_review": {"speed": 0.5, "waypoints": 5, "color_offset": 3},
        "ai_think": {"speed": 0.4, "waypoints": 7, "color_offset": 4},
        "analyze": {"speed": 0.7, "waypoints": 4, "color_offset": 5},
        "read_file": {"speed": 0.9, "waypoints": 2, "color_offset": 6},
        "write_file": {"speed": 0.9, "waypoints": 2, "color_offset": 7},
        "echo": {"speed": 1.0, "waypoints": 2, "color_offset": 8},
    }
    
    def __init__(self):
        self.agents: Dict[str, GlobeAgent] = {}
        self.ws_clients: List[WebSocket] = []
        self.task_to_agent: Dict[str, str] = {}  # Maps task_id to agent_id
        self.running = False
        self.update_task = None
        
    def register_ws_client(self, ws: WebSocket):
        """Register a WebSocket client for updates"""
        self.ws_clients.append(ws)
        
    def unregister_ws_client(self, ws: WebSocket):
        """Unregister a WebSocket client"""
        if ws in self.ws_clients:
            self.ws_clients.remove(ws)
    
    async def broadcast(self, message: Dict):
        """Broadcast message to all connected WebSocket clients"""
        dead_clients = []
        for client in self.ws_clients:
            try:
                await client.send_json(message)
            except Exception:
                dead_clients.append(client)
        
        # Clean up dead clients
        for client in dead_clients:
            self.unregister_ws_client(client)
    
    def create_agent(self, agent_id: str, name: str, capabilities: List[str]) -> GlobeAgent:
        """Create a new globe agent"""
        color_idx = len(self.agents) % len(self.AGENT_COLORS)
        color = self.AGENT_COLORS[color_idx]
        
        agent = GlobeAgent(
            id=agent_id,
            name=name,
            color=color,
            capabilities=capabilities,
            path=self._generate_random_path(5)
        )
        
        self.agents[agent_id] = agent
        return agent
    
    def remove_agent(self, agent_id: str):
        """Remove an agent from the globe"""
        if agent_id in self.agents:
            del self.agents[agent_id]
            # Remove associated task mappings
            tasks_to_remove = [t for t, a in self.task_to_agent.items() if a == agent_id]
            for task_id in tasks_to_remove:
                del self.task_to_agent[task_id]
    
    def start_task_journey(self, agent_id: str, task_id: str, task_type: str):
        """
        Start a visual journey for a task.
        Maps the real task to a visual path on the globe.
        """
        if agent_id not in self.agents:
            return
        
        agent = self.agents[agent_id]
        config = self.TASK_JOURNEY_CONFIG.get(task_type, {"speed": 0.5, "waypoints": 5, "color_offset": 0})
        
        # Generate path based on task type
        waypoints = config["waypoints"]
        agent.path = self._generate_random_path(waypoints)
        agent.total_steps = len(agent.path)
        agent.current_step = 0
        agent.progress = 0.0
        agent.state = JOURNEY_TRAVELING
        agent.current_task = task_id
        agent.wait_time = 0.0
        
        self.task_to_agent[task_id] = agent_id
        
        # Broadcast update
        asyncio.create_task(self.broadcast({
            "type": "AGENT_JOURNEY_STARTED",
            "agent": self._agent_to_dict(agent),
            "task_id": task_id,
            "task_type": task_type
        }))
    
    def complete_task_journey(self, task_id: str, result: Any = None):
        """Mark a task journey as completed"""
        if task_id not in self.task_to_agent:
            return
        
        agent_id = self.task_to_agent[task_id]
        if agent_id not in self.agents:
            return
        
        agent = self.agents[agent_id]
        agent.state = JOURNEY_COMPLETED
        agent.current_task = None
        agent.progress = 1.0
        agent.current_step = agent.total_steps - 1
        
        # Broadcast completion
        asyncio.create_task(self.broadcast({
            "type": "AGENT_JOURNEY_COMPLETED",
            "agent_id": agent_id,
            "task_id": task_id,
            "result": result is not None
        }))
        
        # Auto-reset after delay
        asyncio.create_task(self._auto_reset_agent(agent_id))
    
    def fail_task_journey(self, task_id: str, error: str = None):
        """Mark a task journey as failed"""
        if task_id not in self.task_to_agent:
            return
        
        agent_id = self.task_to_agent[task_id]
        if agent_id not in self.agents:
            return
        
        agent = self.agents[agent_id]
        agent.state = JOURNEY_WAITING
        agent.current_task = None
        
        asyncio.create_task(self.broadcast({
            "type": "AGENT_JOURNEY_FAILED",
            "agent_id": agent_id,
            "task_id": task_id,
            "error": error
        }))
    
    async def _auto_reset_agent(self, agent_id: str, delay: float = 3.0):
        """Auto-reset agent to waiting state after completion"""
        await asyncio.sleep(delay)
        
        if agent_id in self.agents:
            agent = self.agents[agent_id]
            agent.state = JOURNEY_WAITING
            agent.current_step = 0
            agent.progress = 0.0
            agent.path = []
            
            await self.broadcast({
                "type": "AGENT_RESET",
                "agent_id": agent_id
            })
    
    def update_agent_progress(self, agent_id: str, progress: float):
        """Update agent journey progress (0.0 to 1.0)"""
        if agent_id not in self.agents:
            return
        
        agent = self.agents[agent_id]
        agent.progress = progress
        
        # Calculate current step based on progress
        if agent.total_steps > 1:
            agent.current_step = min(int(progress * (agent.total_steps - 1)), agent.total_steps - 2)
            step_progress = (progress * (agent.total_steps - 1)) - agent.current_step
        else:
            agent.current_step = 0
            step_progress = progress
    
    def _generate_random_path(self, num_waypoints: int = 5) -> List[Dict[str, float]]:
        """Generate a random path on the sphere surface"""
        path = []
        
        # Start at random position
        start_lat = (random.random() - 0.5) * math.pi
        start_lon = random.random() * math.pi * 2
        
        # End at different random position
        end_lat = (random.random() - 0.5) * math.pi
        end_lon = random.random() * math.pi * 2
        
        radius = 5.15  # Planet radius + agent height
        
        for i in range(num_waypoints):
            t = i / (num_waypoints - 1)
            
            # Interpolate with some randomness
            lat = start_lat + (end_lat - start_lat) * t + (random.random() - 0.5) * 0.3
            lon = start_lon + (end_lon - start_lon) * t + (random.random() - 0.5) * 0.3
            
            # Convert to Cartesian
            x = radius * math.cos(lat) * math.cos(lon)
            y = radius * math.sin(lat)
            z = radius * math.cos(lat) * math.sin(lon)
            
            path.append({"x": x, "y": y, "z": z})
        
        return path
    
    def _agent_to_dict(self, agent: GlobeAgent) -> Dict:
        """Convert agent to dictionary for JSON serialization"""
        return {
            "id": agent.id,
            "name": agent.name,
            "color": agent.color,
            "state": agent.state,
            "current_task": agent.current_task,
            "path": agent.path,
            "current_step": agent.current_step,
            "progress": agent.progress,
            "total_steps": agent.total_steps,
            "capabilities": agent.capabilities
        }
    
    def get_all_agents(self) -> List[Dict]:
        """Get all agents as dictionaries"""
        return [self._agent_to_dict(a) for a in self.agents.values()]
    
    def get_agent(self, agent_id: str) -> Optional[Dict]:
        """Get a specific agent"""
        if agent_id in self.agents:
            return self._agent_to_dict(self.agents[agent_id])
        return None
    
    async def start_update_loop(self):
        """Start the background update loop"""
        self.running = True
        while self.running:
            await self._update_step()
            await asyncio.sleep(0.1)  # 10 FPS updates
    
    async def _update_step(self):
        """Single update step - animate agents"""
        delta = 0.1  # 100ms
        
        for agent in self.agents.values():
            if agent.state == JOURNEY_WAITING:
                agent.wait_time -= delta
                if agent.wait_time <= 0:
                    agent.state = JOURNEY_TRAVELING
                    
            elif agent.state == JOURNEY_TRAVELING:
                # Get speed based on task type
                speed = 0.3
                if agent.current_task:
                    # Extract task type from task_id or use default
                    task_type = "shell"  # default
                    for tt in self.TASK_JOURNEY_CONFIG:
                        if tt in agent.current_task:
                            task_type = tt
                            break
                    speed = self.TASK_JOURNEY_CONFIG.get(task_type, {}).get("speed", 0.3)
                
                agent.progress += speed * delta
                
                if agent.progress >= 1.0:
                    agent.progress = 1.0
                    agent.state = JOURNEY_COMPLETED
                    
                    # Broadcast completion
                    await self.broadcast({
                        "type": "AGENT_JOURNEY_COMPLETED",
                        "agent_id": agent.id,
                        "task_id": agent.current_task
                    })
                    
                    # Auto-reset
                    asyncio.create_task(self._auto_reset_agent(agent.id))
                
                # Update current step
                if agent.total_steps > 1:
                    agent.current_step = min(int(agent.progress * (agent.total_steps - 1)), agent.total_steps - 2)
        
        # Broadcast positions
        if self.agents and self.ws_clients:
            positions = {
                agent.id: {
                    "step": agent.current_step,
                    "progress": agent.progress,
                    "state": agent.state,
                    "position": self._calculate_position(agent)
                }
                for agent in self.agents.values()
            }
            
            await self.broadcast({
                "type": "AGENT_POSITIONS",
                "positions": positions,
                "timestamp": datetime.now().isoformat()
            })
    
    def _calculate_position(self, agent: GlobeAgent) -> Dict[str, float]:
        """Calculate current 3D position of agent"""
        if not agent.path or agent.current_step >= len(agent.path) - 1:
            if agent.path:
                return agent.path[-1]
            return {"x": 0, "y": 0, "z": 5.15}
        
        start = agent.path[agent.current_step]
        end = agent.path[agent.current_step + 1]
        
        # Linear interpolation
        step_progress = (agent.progress * (agent.total_steps - 1)) - agent.current_step
        
        x = start["x"] + (end["x"] - start["x"]) * step_progress
        y = start["y"] + (end["y"] - start["y"]) * step_progress
        z = start["z"] + (end["z"] - start["z"]) * step_progress
        
        return {"x": x, "y": y, "z": z}
    
    def stop(self):
        """Stop the update loop"""
        self.running = False


# Singleton instance
globe_integration: Optional[GlobeIntegration] = None

def get_globe_integration() -> GlobeIntegration:
    """Get or create the globe integration singleton"""
    global globe_integration
    if globe_integration is None:
        globe_integration = GlobeIntegration()
    return globe_integration


# ============================================================================
# FASTAPI ROUTES (to be added to main app)
# ============================================================================

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/globe", tags=["globe"])

class TaskJourneyStart(BaseModel):
    agent_id: str
    task_id: str
    task_type: str

@router.get("/agents")
async def get_globe_agents():
    """Get all agents on the globe"""
    gi = get_globe_integration()
    return {"agents": gi.get_all_agents()}

@router.get("/agents/{agent_id}")
async def get_globe_agent(agent_id: str):
    """Get a specific agent"""
    gi = get_globe_integration()
    agent = gi.get_agent(agent_id)
    if agent:
        return agent
    raise HTTPException(status_code=404, detail="Agent not found")

@router.post("/journeys/start")
async def start_journey(req: TaskJourneyStart):
    """Start a task journey"""
    gi = get_globe_integration()
    gi.start_task_journey(req.agent_id, req.task_id, req.task_type)
    return {"success": True}

@router.post("/journeys/{task_id}/complete")
async def complete_journey(task_id: str):
    """Complete a task journey"""
    gi = get_globe_integration()
    gi.complete_task_journey(task_id)
    return {"success": True}

@router.post("/journeys/{task_id}/fail")
async def fail_journey(task_id: str, error: str = None):
    """Fail a task journey"""
    gi = get_globe_integration()
    gi.fail_task_journey(task_id, error)
    return {"success": True}

@router.post("/agents/{agent_id}/reset")
async def reset_agent(agent_id: str):
    """Reset an agent"""
    gi = get_globe_integration()
    if agent_id in gi.agents:
        agent = gi.agents[agent_id]
        agent.state = JOURNEY_WAITING
        agent.current_step = 0
        agent.progress = 0.0
        agent.path = []
        return {"success": True}
    raise HTTPException(status_code=404, detail="Agent not found")
