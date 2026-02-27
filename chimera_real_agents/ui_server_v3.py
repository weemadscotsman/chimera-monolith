#!/usr/bin/env python3
"""
CHIMERA REAL UI SERVER v3 - Simple Startup
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Dict, List, Optional, Any

from chimera_real_agents.simple_ui import create_simple_ui
from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator

# Create app
app = FastAPI(title="CHIMERA REAL", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Global orchestrator - will be initialized on first request
orchestrator = None
orchestrator_started = False

def ensure_orchestrator():
    global orchestrator, orchestrator_started
    if orchestrator is None:
        print("[INIT] Starting orchestrator...")
        orchestrator = MultiAgentOrchestrator(max_agents=20)
        orchestrator.start()
        print("[INIT] Spawning fleet...")
        orchestrator.spawn_agent(['shell', 'analyze'], 'ShellMaster')
        orchestrator.spawn_agent(['code_review', 'read_file', 'write_file'], 'CodeMaster')
        orchestrator.spawn_agent(['echo', 'analyze'], 'UtilityBot')
        orchestrator.spawn_agent(['shell', 'read_file'], 'FileScanner')
        print("[INIT] Ready!")
        orchestrator_started = True
    return orchestrator

@app.get("/", response_class=HTMLResponse)
async def root():
    return HTMLResponse(content=create_simple_ui())

@app.get("/api/status")
async def get_status():
    orch = ensure_orchestrator()
    stats = orch.get_stats()
    return {
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "agents": {"active": stats['active_agents'], "total": stats['agents_spawned']},
        "tasks": {"active": stats['active_tasks'], "completed": stats['completed_tasks']}
    }

@app.get("/api/agents")
async def list_agents():
    orch = ensure_orchestrator()
    return {"agents": orch.get_all_agents()}

class CommandReq(BaseModel):
    command: str

@app.post("/api/command")
async def exec_cmd(req: CommandReq):
    orch = ensure_orchestrator()
    cmd = req.command.strip()
    parts = cmd.split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    
    if action == "shell" and arg:
        tid = orch.submit_task("shell", {"command": arg})
        return {"success": True, "task_id": tid, "message": f"Shell: {tid[:16]}..."}
    elif action == "review" and arg:
        tid = orch.submit_task("code_review", {"file_path": arg})
        return {"success": True, "task_id": tid, "message": f"Review: {tid[:16]}..."}
    elif action == "analyze":
        tid = orch.submit_task("analyze", {"path": arg or "."})
        return {"success": True, "task_id": tid, "message": f"Analyze: {tid[:16]}..."}
    elif action == "spawn" and arg:
        aid = orch.spawn_agent(arg.split(","))
        return {"success": True, "agent_id": aid, "message": f"Spawned: {aid}"}
    elif action == "kill" and arg:
        ok = orch.kill_agent(arg)
        return {"success": ok, "message": "Killed" if ok else "Not found"}
    else:
        tid = orch.submit_task("echo", {"message": cmd})
        return {"success": True, "task_id": tid, "message": f"Echo: {tid[:16]}..."}

@app.get("/api/tasks/{task_id}/result")
async def get_result(task_id: str):
    orch = ensure_orchestrator()
    for agent in orch.agents.values():
        rf = agent.work_dir / "results" / f"{task_id}.json"
        if rf.exists():
            return json.loads(rf.read_text())
    raise HTTPException(status_code=404, detail="Not found")

if __name__ == "__main__":
    import uvicorn
    print("""
+==============================================================+
|  CHIMERA REAL MULTI-AGENT v3.0                               |
|  http://localhost:8080                                       |
+==============================================================+
""")
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
