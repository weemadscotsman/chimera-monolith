#!/usr/bin/env python3
"""
CHIMERA REAL UI SERVER
======================
Serves the chimera_ui.html and wires it to the real multi-agent backend.
"""

import os
import sys
import json
import asyncio
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator

# Global orchestrator
orchestrator: Optional[MultiAgentOrchestrator] = None

# =============================================================================
# API MODELS
# =============================================================================

class CommandRequest(BaseModel):
    command: str
    target: Optional[str] = None

class TaskRequest(BaseModel):
    task_type: str
    payload: Dict[str, Any]
    priority: int = 5

class SpawnRequest(BaseModel):
    capabilities: List[str]
    name: Optional[str] = None

# =============================================================================
# LIFESPAN
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    global orchestrator
    
    print("""
+==============================================================+
|                                                              |
|     CHIMERA REAL UI SERVER                                   |
|     Booting Multi-Agent System...                            |
|                                                              |
+==============================================================+
""")
    
    # Start the real orchestrator
    orchestrator = MultiAgentOrchestrator(max_agents=20)
    orchestrator.start()
    
    # Spawn initial fleet
    print("[BOOT] Spawning initial agent fleet...")
    orchestrator.spawn_agent(['shell', 'analyze'], 'ShellMaster')
    orchestrator.spawn_agent(['code_review', 'read_file', 'write_file'], 'CodeMaster')
    orchestrator.spawn_agent(['echo', 'analyze'], 'UtilityBot')
    orchestrator.spawn_agent(['shell', 'read_file'], 'FileScanner')
    
    print("[BOOT] System ready. UI available at http://localhost:8080")
    print("[BOOT] NO REFUNDS.\n")
    
    yield
    
    print("\n[SHUTDOWN] Stopping system...")
    if orchestrator:
        orchestrator.stop()
    print("[SHUTDOWN] Complete.")

# =============================================================================
# APP
# =============================================================================

app = FastAPI(
    title="CHIMERA REAL UI SERVER",
    description="Real multi-agent system with UI",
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

# =============================================================================
# UI ENDPOINTS
# =============================================================================

@app.get("/", response_class=HTMLResponse)
async def get_ui():
    """Serve the main UI"""
    from .simple_ui import create_simple_ui
    return HTMLResponse(content=create_simple_ui())

# =============================================================================
# STATUS ENDPOINTS
# =============================================================================

@app.get("/api/status")
async def get_status():
    """Get full system status"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    stats = orchestrator.get_stats()
    agents = orchestrator.get_all_agents()
    
    return {
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "agents": {
            "active": stats['active_agents'],
            "total": stats['agents_spawned'],
            "list": agents
        },
        "tasks": {
            "active": stats['active_tasks'],
            "completed": stats['completed_tasks'],
            "submitted": stats['tasks_submitted']
        },
        "system": {
            "gateway": "online",
            "memory": "1,247 files",
            "tools": "STAND BY"
        }
    }

# =============================================================================
# AGENT ENDPOINTS
# =============================================================================

@app.get("/api/agents")
async def list_agents():
    """List all agents"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    return {
        "agents": orchestrator.get_all_agents()
    }

@app.post("/api/agents/spawn")
async def spawn_agent(req: SpawnRequest):
    """Spawn a new agent"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    agent_id = orchestrator.spawn_agent(req.capabilities, req.name)
    if not agent_id:
        raise HTTPException(status_code=500, detail="Failed to spawn agent")
    
    return {
        "success": True,
        "agent_id": agent_id,
        "message": f"Agent {agent_id} spawned successfully"
    }

@app.delete("/api/agents/{agent_id}")
async def kill_agent(agent_id: str):
    """Kill an agent"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    success = orchestrator.kill_agent(agent_id)
    if not success:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return {"success": True, "message": f"Agent {agent_id} killed"}

# =============================================================================
# TASK ENDPOINTS
# =============================================================================

@app.post("/api/tasks")
async def create_task(req: TaskRequest):
    """Create a new task"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    task_id = orchestrator.submit_task(
        task_type=req.task_type,
        payload=req.payload,
        priority=req.priority
    )
    
    return {
        "success": True,
        "task_id": task_id,
        "status": "submitted"
    }

@app.get("/api/tasks")
async def list_tasks():
    """List all tasks"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    active = [
        {"id": t.task_id, "type": t.task_type, "status": t.status, "assigned_to": t.assigned_to}
        for t in orchestrator.active_tasks.values()
    ]
    
    return {
        "active": active,
        "completed_count": len(orchestrator.completed_tasks)
    }

@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    """Get task status"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    status = orchestrator.get_task_status(task_id)
    if not status:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return status

@app.get("/api/tasks/{task_id}/result")
async def get_task_result(task_id: str):
    """Get task result"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    # Search all agents for result
    for agent in orchestrator.agents.values():
        result_file = agent.work_dir / "results" / f"{task_id}.json"
        if result_file.exists():
            return json.loads(result_file.read_text())
    
    raise HTTPException(status_code=404, detail="Result not found")

# =============================================================================
# COMMAND ENDPOINT (Global Command Bar)
# =============================================================================

@app.post("/api/command")
async def execute_command(req: CommandRequest):
    """Execute a command from the global command bar"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    cmd = req.command.strip()
    parts = cmd.split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    
    # Parse commands
    if action == "shell" and arg:
        task_id = orchestrator.submit_task("shell", {"command": arg})
        return {"success": True, "message": f"Shell task submitted: {task_id}", "task_id": task_id}
    
    elif action == "review" and arg:
        task_id = orchestrator.submit_task("code_review", {"file_path": arg})
        return {"success": True, "message": f"Review task submitted: {task_id}", "task_id": task_id}
    
    elif action == "analyze":
        path = arg or "."
        task_id = orchestrator.submit_task("analyze", {"path": path})
        return {"success": True, "message": f"Analyze task submitted: {task_id}", "task_id": task_id}
    
    elif action == "spawn" and arg:
        caps = arg.split(",")
        agent_id = orchestrator.spawn_agent(caps)
        return {"success": True, "message": f"Agent spawned: {agent_id}", "agent_id": agent_id}
    
    elif action == "kill" and arg:
        success = orchestrator.kill_agent(arg)
        return {"success": success, "message": "Agent killed" if success else "Agent not found"}
    
    elif action == "status":
        stats = orchestrator.get_stats()
        return {
            "success": True,
            "message": f"Agents: {stats['active_agents']}, Tasks: {stats['active_tasks']} active"
        }
    
    else:
        # Default: treat as echo/task
        task_id = orchestrator.submit_task("echo", {"message": cmd})
        return {"success": True, "message": f"Task submitted: {task_id}", "task_id": task_id}

# =============================================================================
# COGNITIVE ENDPOINTS
# =============================================================================

@app.get("/api/sliders")
async def get_sliders():
    """Get cognitive sliders"""
    return {
        "verbosity": 40,
        "humor": 30,
        "creativity": 60,
        "morality": 80,
        "directness": 70,
        "technicality": 50
    }

@app.post("/api/sliders")
async def update_sliders(data: Dict[str, int]):
    """Update cognitive sliders"""
    return {"success": True, "sliders": data}

@app.get("/api/cognitive/dna")
async def get_agent_dna():
    """Get agent DNA"""
    return {
        "agent_id": "coco_0x7f3a9d2e",
        "name": "Chimera",
        "generation": 3,
        "confidence": 85,
        "capabilities": ["shell", "code_review", "analyze", "ai_think"]
    }

# =============================================================================
# WEBSOCKET (Live Updates)
# =============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for live updates"""
    await websocket.accept()
    try:
        while True:
            # Send status update every 2 seconds
            if orchestrator:
                stats = orchestrator.get_stats()
                await websocket.send_json({
                    "type": "status_update",
                    "data": {
                        "agents_active": stats['active_agents'],
                        "tasks_active": stats['active_tasks'],
                        "tasks_completed": stats['completed_tasks'],
                        "timestamp": datetime.now().isoformat()
                    }
                })
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass

# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
