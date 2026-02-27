#!/usr/bin/env python3
"""
CHIMERA REAL MULTI-AGENT API SERVER
====================================
FastAPI server exposing the real multi-agent system.

Endpoints:
- /agents - List and manage agents
- /tasks - Submit and monitor tasks
- /mesh - Mesh status and messaging
- /orchestrator - High-level orchestration
"""

import os
import sys
import json
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ..core.orchestrator import MultiAgentOrchestrator
from ..mesh.message_bus import AgentMesh


# Global orchestrator instance
orchestrator: Optional[MultiAgentOrchestrator] = None


class SpawnRequest(BaseModel):
    capabilities: List[str]
    name: Optional[str] = None
    agent_type: str = "worker"


class TaskRequest(BaseModel):
    task_type: str
    payload: Dict[str, Any]
    priority: int = 5
    required_capabilities: Optional[List[str]] = None


class MessageRequest(BaseModel):
    msg_type: str
    target_id: Optional[str] = None
    payload: Dict[str, Any]
    priority: int = 5


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    global orchestrator
    
    print("[API] Starting Real Multi-Agent System...")
    orchestrator = MultiAgentOrchestrator(max_agents=20)
    orchestrator.start()
    
    # Spawn some default agents
    orchestrator.spawn_agent(["shell", "analyze"], "ShellWorker-1")
    orchestrator.spawn_agent(["code_review", "read_file", "write_file"], "CodeWorker-1")
    orchestrator.spawn_agent(["echo", "analyze"], "Helper-1")
    
    print("[API] System ready")
    yield
    
    print("[API] Shutting down...")
    if orchestrator:
        orchestrator.stop()


app = FastAPI(
    title="CHIMERA REAL MULTI-AGENT API",
    description="No edemoo. Real agents. Real work.",
    version="3.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# HEALTH & INFO
# ============================================================================

@app.get("/")
async def root():
    return {
        "name": "CHIMERA REAL MULTI-AGENT API",
        "version": "3.0.0",
        "status": "operational",
        "edemoo": False,
        "real": True
    }

@app.get("/health")
async def health():
    if orchestrator:
        stats = orchestrator.get_stats()
        return {"status": "healthy", "stats": stats}
    return {"status": "initializing"}


# ============================================================================
# AGENTS
# ============================================================================

@app.get("/agents")
async def list_agents():
    """List all agents"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    return {"agents": orchestrator.get_all_agents()}

@app.post("/agents/spawn")
async def spawn_agent(req: SpawnRequest):
    """Spawn a new agent"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    agent_id = orchestrator.spawn_agent(req.capabilities, req.name)
    if not agent_id:
        raise HTTPException(status_code=500, detail="Failed to spawn agent")
    
    return {"agent_id": agent_id, "status": "spawned"}

@app.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    """Get agent details"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    status = orchestrator.get_agent_status(agent_id)
    if not status:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return status

@app.delete("/agents/{agent_id}")
async def kill_agent(agent_id: str):
    """Kill an agent"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    success = orchestrator.kill_agent(agent_id)
    if not success:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return {"status": "killed", "agent_id": agent_id}


# ============================================================================
# TASKS
# ============================================================================

@app.get("/tasks")
async def list_tasks():
    """List all tasks"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    return {
        "active": list(orchestrator.active_tasks.values()),
        "completed_count": len(orchestrator.completed_tasks)
    }

@app.post("/tasks")
async def submit_task(req: TaskRequest):
    """Submit a new task"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    task_id = orchestrator.submit_task(
        task_type=req.task_type,
        payload=req.payload,
        required_capabilities=req.required_capabilities,
        priority=req.priority
    )
    
    return {"task_id": task_id, "status": "submitted"}

@app.get("/tasks/{task_id}")
async def get_task(task_id: str):
    """Get task status"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    status = orchestrator.get_task_status(task_id)
    if not status:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return status

@app.post("/tasks/{task_id}/result")
async def get_task_result(task_id: str):
    """Get task result"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    # Look for result file
    for agent in orchestrator.agents.values():
        result_file = agent.work_dir / "results" / f"{task_id}.json"
        if result_file.exists():
            result = json.loads(result_file.read_text())
            return result
    
    raise HTTPException(status_code=404, detail="Result not found")


# ============================================================================
# ORCHESTRATOR
# ============================================================================

@app.get("/orchestrator/stats")
async def get_stats():
    """Get orchestrator statistics"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    return orchestrator.get_stats()

@app.post("/orchestrator/command")
async def send_command(command: Dict[str, Any]):
    """Send command to orchestrator"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    cmd = command.get('command')
    
    if cmd == 'spawn_default_fleet':
        agents = []
        agents.append(orchestrator.spawn_agent(["shell", "analyze"], "Shell-1"))
        agents.append(orchestrator.spawn_agent(["code_review", "write_file"], "Code-1"))
        agents.append(orchestrator.spawn_agent(["read_file", "analyze"], "Reader-1"))
        return {"spawned": agents}
    
    elif cmd == 'kill_all':
        for agent_id in list(orchestrator.agents.keys()):
            orchestrator.kill_agent(agent_id)
        return {"status": "all agents killed"}
    
    return {"error": "Unknown command"}


# ============================================================================
# MESH
# ============================================================================

@app.get("/mesh/stats")
async def get_mesh_stats():
    """Get mesh statistics"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    return orchestrator.mesh.get_stats()

@app.get("/mesh/agents/{capability}")
async def get_agents_by_capability(capability: str):
    """Get agents with specific capability"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    agents = orchestrator.mesh.get_agents_by_capability(capability)
    return {"capability": capability, "agents": agents}


def create_app() -> FastAPI:
    """Factory function to create the app"""
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9001, log_level="info")
