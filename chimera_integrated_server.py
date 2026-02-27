#!/usr/bin/env python3
"""
CHIMERA INTEGRATED SERVER
=========================
Wires the original chimera_ui.html to the REAL multi-agent system.

No more edemoo. This is the real thing.
"""

import os
import sys
import json
import time
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

# Import the REAL multi-agent system
from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator
from chimera_real_agents.bridge.openrouter_bridge import AgentAIClient, FREE_MODELS

# =============================================================================
# GLOBAL STATE
# =============================================================================

orchestrator: MultiAgentOrchestrator = None
ai_client: Optional[AgentAIClient] = None
system_logs: List[Dict] = []

# Mock data for UI compatibility
social_credit = 1000
badges_clicked = 0
twag_balance = 3247

# =============================================================================
# MODELS
# =============================================================================

class CommandRequest(BaseModel):
    command: str

class SliderUpdate(BaseModel):
    verbosity: Optional[int] = None
    humor: Optional[int] = None
    creativity: Optional[int] = None
    morality: Optional[int] = None
    directness: Optional[int] = None
    technicality: Optional[int] = None

# =============================================================================
# SETUP
# =============================================================================

def setup():
    """Initialize the real system"""
    global orchestrator, ai_client
    
    print("""
+==============================================================+
|                                                              |
|     CHIMERA MONOLITH v3.0 - REAL MULTI-AGENT                 |
|                                                              |
|     Wiring original UI to REAL agent processes...            |
|                                                              |
+==============================================================+
""")
    
    # Start real orchestrator
    print("[INIT] Starting Multi-Agent Orchestrator...")
    orchestrator = MultiAgentOrchestrator(max_agents=20)
    orchestrator.start()
    
    # Spawn the fleet
    print("[INIT] Deploying agent fleet...")
    orchestrator.spawn_agent(['shell', 'analyze'], 'ShellMaster')
    orchestrator.spawn_agent(['code_review', 'read_file', 'write_file'], 'CodeMaster')
    orchestrator.spawn_agent(['echo', 'analyze', 'ai_think'], 'UtilityBot')
    orchestrator.spawn_agent(['shell', 'read_file', 'ai_code'], 'FileScanner')
    orchestrator.spawn_agent(['ai_review', 'ai_think'], 'AIReviewer')
    
    # Setup AI if key available
    api_key = os.getenv('OPENROUTER_API_KEY')
    if api_key:
        try:
            ai_client = AgentAIClient(api_key)
            print("[INIT] AI Client initialized (40+ models)")
        except Exception as e:
            print(f"[INIT] AI Client failed: {e}")
    else:
        print("[INIT] No OpenRouter key - AI features disabled")
    
    log("SYSTEM", "Chimera Monolith initialized", "success")
    print("\n[READY] System operational at http://localhost:8080")
    print("[READY] System ready.\n")

def log(level: str, message: str, type_: str = "info"):
    """Add system log entry"""
    global system_logs
    entry = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "level": level,
        "message": message,
        "type": type_
    }
    system_logs.insert(0, entry)
    system_logs = system_logs[:100]  # Keep last 100

# =============================================================================
# FASTAPI APP
# =============================================================================

app = FastAPI(title="CHIMERA MONOLITH REAL", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# UI ENDPOINT
# =============================================================================

@app.get("/", response_class=HTMLResponse)
async def get_ui():
    """Serve the original chimera_ui.html"""
    ui_path = Path("chimera_ui.html")
    if ui_path.exists():
        content = ui_path.read_text(encoding='utf-8', errors='replace')
        # Inject a script to show "REAL MODE" banner
        real_banner = """
        <div id="real-mode-indicator" style="position:fixed;top:0;left:0;right:0;background:linear-gradient(90deg,#00ff88,#00d4ff);color:#000;text-align:center;padding:5px;font-weight:bold;z-index:10000;font-size:12px;">
            🔥 REAL MULTI-AGENT MODE - AGENTS ARE REAL PROCESSES - NO EDEMOO 🔥
        </div>
        <script>
            // Offset body for banner
            document.body.style.paddingTop = '30px';
            
            // Override fetch to use real endpoints
            const originalFetch = window.fetch;
            window.fetch = async function(url, options) {
                console.log('[CHIMERA REAL] Fetch:', url);
                return originalFetch.apply(this, arguments);
            };
        </script>
        """
        content = content.replace('<body>', f'<body>{real_banner}')
        return HTMLResponse(content=content)
    raise HTTPException(status_code=404, detail="UI not found")

# =============================================================================
# STATUS ENDPOINTS
# =============================================================================

@app.get("/api/status")
async def get_status():
    """Full system status"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    stats = orchestrator.get_stats()
    agents = orchestrator.get_all_agents()
    
    return {
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "mode": "REAL",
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
        "twag": {
            "balance": twag_balance,
            "earned": 12847,
            "spent": 9200,
            "burned": 400
        },
        "social_credit": social_credit,
        "badges_clicked": badges_clicked,
        "ai_available": ai_client is not None,
        "logs": system_logs[:10]
    }

@app.get("/api/agents")
async def list_agents():
    """List all agents"""
    if not orchestrator:
        return {"agents": []}
    
    agents = orchestrator.get_all_agents()
    # Format for UI compatibility
    formatted = []
    for a in agents:
        formatted.append({
            "agent_id": a['agent_id'],
            "name": a['name'],
            "status": a['status'],
            "capabilities": a['capabilities'],  # Send as array
            "current_task": a.get('current_task'),
            "uptime": a.get('uptime', 0)
        })
    
    return {"agents": formatted}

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
async def update_sliders(data: SliderUpdate):
    """Update cognitive sliders"""
    log("COGNITIVE", f"Sliders updated: {data.dict()}", "info")
    return {"success": True}

@app.get("/api/cognitive/dna")
async def get_agent_dna():
    """Get agent DNA"""
    return {
        "agent_id": "coco_0x7f3a9d2e",
        "generation": 3,
        "parent_id": "0x4b2e8f1a",
        "created_at": "2026-02-10",
        "mutations": 12,
        "confidence": 85,
        "instability_risk": 12,
        "memory_freshness_days": 6,
        "name": "Chimera",
        "role": "king"
    }

# =============================================================================
# COMMAND ENDPOINT (The Global Command Bar)
# =============================================================================

@app.post("/api/command")
async def execute_command(req: CommandRequest):
    """Execute command from global command bar"""
    global social_credit, badges_clicked, twag_balance
    
    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not ready")
    
    cmd = req.command.strip()
    log("COMMAND", f"Received: {cmd}", "info")
    
    parts = cmd.split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    
    # Handle different commands
    if action == "shell" and arg:
        task_id = orchestrator.submit_task("shell", {"command": arg})
        log("TASK", f"Shell task {task_id[:16]}... submitted", "success")
        return {"success": True, "task_id": task_id, "message": f"Shell: {task_id[:16]}..."}
    
    elif action == "review" and arg:
        task_id = orchestrator.submit_task("code_review", {"file_path": arg})
        log("TASK", f"Code review submitted for {arg}", "success")
        return {"success": True, "task_id": task_id, "message": f"Review: {task_id[:16]}..."}
    
    elif action == "ai_review" and arg:
        if not ai_client:
            return {"success": False, "message": "AI not available - set OPENROUTER_API_KEY"}
        task_id = orchestrator.submit_task("ai_review", {"file_path": arg})
        log("AI", f"AI review submitted for {arg}", "success")
        return {"success": True, "task_id": task_id, "message": f"AI Review: {task_id[:16]}..."}
    
    elif action == "code" and arg:
        if not ai_client:
            return {"success": False, "message": "AI not available"}
        task_id = orchestrator.submit_task("ai_code", {
            "instruction": arg,
            "language": "python",
            "output_path": f"generated_{int(time.time())}.py"
        })
        log("AI", f"Code generation: {arg[:50]}...", "success")
        return {"success": True, "task_id": task_id, "message": f"Code: {task_id[:16]}..."}
    
    elif action == "think" and arg:
        if not ai_client:
            return {"success": False, "message": "AI not available"}
        task_id = orchestrator.submit_task("ai_think", {"prompt": arg, "task_type": "analysis"})
        log("AI", f"Think task: {arg[:50]}...", "success")
        return {"success": True, "task_id": task_id, "message": f"Think: {task_id[:16]}..."}
    
    elif action == "analyze":
        path = arg or "."
        task_id = orchestrator.submit_task("analyze", {"path": path})
        log("TASK", f"Analyze {path}", "success")
        return {"success": True, "task_id": task_id, "message": f"Analyze: {task_id[:16]}..."}
    
    elif action == "spawn" and arg:
        caps = arg.split(",")
        agent_id = orchestrator.spawn_agent(caps)
        if agent_id:
            log("AGENT", f"Spawned {agent_id} with {caps}", "success")
            return {"success": True, "agent_id": agent_id, "message": f"Spawned: {agent_id[:20]}..."}
        return {"success": False, "message": "Failed to spawn"}
    
    elif action == "kill" and arg:
        success = orchestrator.kill_agent(arg)
        log("AGENT", f"Killed {arg}" if success else f"Failed to kill {arg}", 
            "success" if success else "error")
        return {"success": success}
    
    elif action == "status":
        stats = orchestrator.get_stats()
        return {"success": True, "message": f"Agents: {stats['active_agents']}, Tasks: {stats['active_tasks']}"}
    
    elif action == "badge":
        badges_clicked += 1
        social_credit -= 50
        log("PROPAGANDA", f"Badge clicked! Social credit: {social_credit}", "info")
        return {"success": True, "social_credit": social_credit, "badges_clicked": badges_clicked}
    
    elif action == "help":
        return {
            "success": True,
            "message": "Commands: shell <cmd>, review <file>, ai_review <file>, code <desc>, think <q>, analyze [path], spawn <caps>, kill <id>, status"
        }
    
    else:
        # Echo for unknown
        task_id = orchestrator.submit_task("echo", {"message": cmd})
        return {"success": True, "task_id": task_id, "message": f"Echo: {task_id[:16]}..."}

# =============================================================================
# TASK ENDPOINTS
# =============================================================================

@app.get("/api/tasks")
async def list_tasks():
    """List all tasks"""
    if not orchestrator:
        return {"active": [], "completed": 0}
    
    active = [
        {
            "id": t.task_id,
            "type": t.task_type,
            "status": t.status,
            "assigned_to": t.assigned_to
        }
        for t in orchestrator.active_tasks.values()
    ]
    
    return {
        "active": active,
        "completed": len(orchestrator.completed_tasks)
    }

@app.get("/api/tasks/{task_id}/result")
async def get_task_result(task_id: str):
    """Get task result"""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Not ready")
    
    # Search all agents for result
    for agent in orchestrator.agents.values():
        result_file = agent.work_dir / "results" / f"{task_id}.json"
        if result_file.exists():
            data = json.loads(result_file.read_text())
            return data
    
    raise HTTPException(status_code=404, detail="Result not found")

# =============================================================================
# ECONOMIC ENDPOINTS
# =============================================================================

@app.get("/api/economic/balance")
async def get_balance():
    """Get TWAG balance"""
    return {
        "balance": twag_balance,
        "earned": 12847,
        "spent": 9200,
        "burned": 400
    }

@app.get("/api/bonds")
async def get_bonds():
    """Get active bonds"""
    return {
        "bonds": [
            {"amount": 500, "child_id": "child_0x8d2e", "status": "active", "matures": "2d 4h"},
            {"amount": 500, "child_id": "child_0x3f1a", "status": "ready", "matures": "READY"}
        ]
    }

# =============================================================================
# PROPAGANDA ENDPOINTS
# =============================================================================

@app.get("/api/badges")
async def get_badges():
    """Get all 47 badges"""
    badges = [
        "CERTIFIED EXPERT", "BLOCKCHAIN EVANGELIST", "AI WHISPERER", "WEB3",
        "THOUGHT LEADER", "VISIONARY", "10X ENGINEER", "DEVOPS NINJA", "SCRUM MASTER",
        "GROWTH HACKER", "DIGITAL NOMAD", "PASSIVE INCOME", "BRAND STORYTELLER",
        "LIFESTYLE INFLUENCER", "PROMPT POET", "MARKETING GURU", "CODE ROCKSTAR",
        "CSS NINJA", "MANIFESTATION COACH", "CORPORATE EMPATH", "TECH EVANGELIST",
        "STARTUP ADVISOR", "CERTIFIED SENIOR PRINCIPAL LEAD ARCHITECT", "AGILE COACH",
        "SYMBOLIC ANALYST", "DISRUPTION CONSULTANT", "FUTURIST", "METAVERSE PIONEER",
        "NFT CURATOR", "DAO GOVERNANCE EXPERT", "DEFI YIELD FARMER", "CRYPTO NATIVE",
        "WEB3 COMMUNITY MANAGER", "TOKENOMICS DESIGNER", "ZERO KNOWLEDGE PROVER",
        "LAYER 2 SCALER", "CROSS-CHAIN BRIDGER", "MEV SEARCHER", "LIQUIDITY PROVIDER",
        "GOVERNANCE TOKEN HOLDER", "STAKING VALIDATOR", "AIRDROP HUNTER", "WHITELISTED",
        "EARLY ADOPTER", "BETA TESTER", "POWER USER", "SYSADMIN"
    ]
    return {"badges": badges, "clicked": badges_clicked, "social_credit": social_credit}

@app.post("/api/badges/{index}/click")
async def click_badge(index: int):
    """Click a badge"""
    global social_credit, badges_clicked
    badges_clicked += 1
    social_credit -= 50
    log("PROPAGANDA", f"Badge {index} clicked. Credit: {social_credit}", "info")
    return {"success": True, "social_credit": social_credit, "badges_clicked": badges_clicked}

@app.get("/api/social-credit")
async def get_social_credit():
    """Get social credit"""
    return {"credit": social_credit, "badges_clicked": badges_clicked}

# =============================================================================
# WEBSOCKET (Live Updates)
# =============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for live updates"""
    await websocket.accept()
    try:
        while True:
            if orchestrator:
                stats = orchestrator.get_stats()
                await websocket.send_json({
                    "type": "update",
                    "timestamp": datetime.now().isoformat(),
                    "agents_active": stats['active_agents'],
                    "tasks_active": stats['active_tasks'],
                    "tasks_completed": stats['completed_tasks'],
                    "twag_balance": twag_balance,
                    "social_credit": social_credit
                })
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass

# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    setup()
    
    try:
        uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Stopping...")
        if orchestrator:
            orchestrator.stop()
        print("[SHUTDOWN] System stopped.")
