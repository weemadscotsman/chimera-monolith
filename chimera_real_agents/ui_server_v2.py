#!/usr/bin/env python3
"""
CHIMERA REAL UI SERVER v2 - Clean Implementation
================================================
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Dict, List, Optional, Any

from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator
from chimera_real_agents.simple_ui import create_simple_ui

# Global orchestrator
orchestrator = None

class CommandRequest(BaseModel):
    command: str

class SpawnRequest(BaseModel):
    capabilities: List[str]
    name: Optional[str] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator
    print("[BOOT] Starting Chimera Multi-Agent System...")
    
    orchestrator = MultiAgentOrchestrator(max_agents=20)
    orchestrator.start()
    
    # Spawn initial fleet
    print("[BOOT] Deploying agent fleet...")
    orchestrator.spawn_agent(['shell', 'analyze'], 'ShellMaster')
    orchestrator.spawn_agent(['code_review', 'read_file', 'write_file'], 'CodeMaster')
    orchestrator.spawn_agent(['echo', 'analyze'], 'UtilityBot')
    orchestrator.spawn_agent(['shell', 'read_file'], 'FileScanner')
    
    print("[BOOT] System ready at http://localhost:8080")
    print("[BOOT] NO REFUNDS.\n")
    
    yield
    
    print("\n[SHUTDOWN] Stopping system...")
    if orchestrator:
        orchestrator.stop()

app = FastAPI(title="CHIMERA REAL", version="3.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the working UI"""
    return HTMLResponse(content=create_simple_ui())

@app.get("/api/status")
async def get_status():
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    stats = orchestrator.get_stats()
    return {
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "agents": {
            "active": stats['active_agents'],
            "total": stats['agents_spawned']
        },
        "tasks": {
            "active": stats['active_tasks'],
            "completed": stats['completed_tasks']
        }
    }

@app.get("/api/agents")
async def list_agents():
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    return {"agents": orchestrator.get_all_agents()}

@app.post("/api/agents/spawn")
async def spawn_agent(req: SpawnRequest):
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    agent_id = orchestrator.spawn_agent(req.capabilities, req.name)
    if not agent_id:
        raise HTTPException(status_code=500, detail="Spawn failed")
    return {"success": True, "agent_id": agent_id}

@app.delete("/api/agents/{agent_id}")
async def kill_agent(agent_id: str):
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    success = orchestrator.kill_agent(agent_id)
    return {"success": success}

@app.post("/api/command")
async def execute_command(req: CommandRequest):
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    
    cmd = req.command.strip()
    parts = cmd.split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    
    if action == "shell" and arg:
        task_id = orchestrator.submit_task("shell", {"command": arg})
        return {"success": True, "task_id": task_id, "message": f"Shell task: {task_id}"}
    
    elif action == "review" and arg:
        task_id = orchestrator.submit_task("code_review", {"file_path": arg})
        return {"success": True, "task_id": task_id, "message": f"Review task: {task_id}"}
    
    elif action == "analyze":
        path = arg or "."
        task_id = orchestrator.submit_task("analyze", {"path": path})
        return {"success": True, "task_id": task_id, "message": f"Analyze task: {task_id}"}
    
    elif action == "spawn" and arg:
        caps = arg.split(",")
        agent_id = orchestrator.spawn_agent(caps)
        return {"success": True, "agent_id": agent_id, "message": f"Spawned: {agent_id}"}
    
    elif action == "kill" and arg:
        success = orchestrator.kill_agent(arg)
        return {"success": success, "message": "Killed" if success else "Not found"}
    
    elif action == "status":
        stats = orchestrator.get_stats()
        return {"success": True, "message": f"Agents: {stats['active_agents']}, Tasks: {stats['active_tasks']}"}
    
    else:
        task_id = orchestrator.submit_task("echo", {"message": cmd})
        return {"success": True, "task_id": task_id, "message": f"Echo task: {task_id}"}

@app.get("/api/tasks/{task_id}/result")
async def get_result(task_id: str):
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    
    for agent in orchestrator.agents.values():
        result_file = agent.work_dir / "results" / f"{task_id}.json"
        if result_file.exists():
            return json.loads(result_file.read_text())
    
    raise HTTPException(status_code=404, detail="Result not found")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
