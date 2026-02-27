#!/usr/bin/env python3
"""
CHIMERA CONTROL CENTER v1.0
============================
One server to rule them all.

Integrates:
- Real Multi-Agent System (chimera_real_agents)
- TWAGBOTS Economic Layer
- Cognitive Bridge (sliders, DNA, thought stream)
- Memory System
- OpenRouter AI (40+ models)
- Family/Orchestration System

Usage:
    python chimera_control_center.py
    python chimera_control_center.py --port 8080
    python chimera_control_center.py --openrouter-key YOUR_KEY
"""

import os
import sys
import json
import asyncio
import argparse
import subprocess
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager

# FastAPI
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Add paths
sys.path.insert(0, str(Path(__file__).parent))

# Import our systems
try:
    from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator
    from chimera_real_agents.mesh.message_bus import AgentMesh
    from chimera_real_agents.bridge.openrouter_bridge import OpenRouterBridge, TASK_MODEL_CHAINS
    REAL_AGENTS_AVAILABLE = True
except ImportError as e:
    print(f"[WARN] Real agents not available: {e}")
    REAL_AGENTS_AVAILABLE = False

try:
    from chimera_integration import get_integration, ChimeraIntegration
    INTEGRATION_AVAILABLE = True
except ImportError as e:
    print(f"[WARN] Integration layer not available: {e}")
    INTEGRATION_AVAILABLE = False

# Import Globe Integration
try:
    from globe_integration import get_globe_integration, GlobeIntegration
    GLOBE_AVAILABLE = True
except ImportError as e:
    print(f"[WARN] Globe integration not available: {e}")
    GLOBE_AVAILABLE = False

# Import Chimera Core (OpenClaw-style system)
try:
    from chimera_core import (
        get_database, get_memory_manager, get_crm, 
        get_knowledge, get_scheduler, get_backup_manager
    )
    from chimera_core.integration import router as core_router
    CHIMERA_CORE_AVAILABLE = True
except ImportError as e:
    print(f"[WARN] Chimera Core not available: {e}")
    CHIMERA_CORE_AVAILABLE = False

# ============================================================================
# CONFIGURATION
# ============================================================================

DEFAULT_PORT = 8080
OPENROUTER_KEY = os.environ.get('OPENROUTER_API_KEY', '')

# ============================================================================
# DATA MODELS
# ============================================================================

class CommandRequest(BaseModel):
    command: str
    agent_id: Optional[str] = None
    context: Optional[Dict] = None

class TaskRequest(BaseModel):
    task_type: str
    params: Dict[str, Any]
    priority: int = 5

class SpawnRequest(BaseModel):
    capabilities: List[str]
    name: Optional[str] = None

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    model_preference: Optional[str] = None

class SliderUpdate(BaseModel):
    verbosity: Optional[int] = None
    humor: Optional[int] = None
    creativity: Optional[int] = None
    morality: Optional[int] = None
    directness: Optional[int] = None
    technicality: Optional[int] = None

# ============================================================================
# THE UNIFIED CONTROL CENTER
# ============================================================================

class ChimeraControlCenter:
    """
    Central hub connecting all Chimera subsystems.
    """
    
    def __init__(self, openrouter_key: str = None):
        self.openrouter_key = openrouter_key or OPENROUTER_KEY
        self.started_at = datetime.now()
        
        # Subsystems
        self.orchestrator: Optional[MultiAgentOrchestrator] = None
        self.mesh: Optional[AgentMesh] = None
        self.ai_bridge: Optional[OpenRouterBridge] = None
        self.integration: Optional[ChimeraIntegration] = None
        
        # State
        self.agents: Dict[str, Any] = {}
        self.tasks: Dict[str, Any] = {}
        self.sessions: Dict[str, Dict] = {}
        self.cognitive_sliders = {
            "verbosity": 40,
            "humor": 30,
            "creativity": 60,
            "morality": 80,
            "directness": 70,
            "technicality": 50
        }
        self.thought_stream: List[str] = []
        self.system_logs: List[Dict] = []
        
        # WebSocket connections
        self.ws_clients: List[WebSocket] = []
        
    def log(self, message: str, level: str = "info"):
        """Add to system logs"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message
        }
        self.system_logs.append(entry)
        if len(self.system_logs) > 1000:
            self.system_logs = self.system_logs[-500:]
        print(f"[{level.upper()}] {message}")
        
    async def start(self):
        """Initialize all subsystems"""
        self.log("Starting Chimera Control Center...", "system")
        
        # 1. Start Multi-Agent Orchestrator
        if REAL_AGENTS_AVAILABLE:
            self.log("Initializing Multi-Agent Orchestrator...")
            self.orchestrator = MultiAgentOrchestrator(
                max_agents=20,
                work_dir=Path("./chimera_work")
            )
            self.orchestrator.start()
            
            # Spawn initial fleet
            self._spawn_default_fleet()
            self.log(f"Orchestrator ready with {len(self.orchestrator.agents)} agents")
        
        # 2. Initialize AI Bridge
        if self.openrouter_key:
            self.log("Connecting to OpenRouter...")
            self.ai_bridge = OpenRouterBridge(self.openrouter_key)
            self.log("OpenRouter connected (40+ models available)")
        
        # 3. Initialize Integration Layer
        if INTEGRATION_AVAILABLE:
            self.log("Loading Integration Layer...")
            self.integration = get_integration()
            self.log("Integration layer ready")
        
        # 4. Initialize Mesh
        self.mesh = AgentMesh()
        self.log("Agent Mesh initialized")
        
        # 5. Initialize Globe Integration
        if GLOBE_AVAILABLE:
            self.log("Initializing Globe Integration...")
            self.globe = get_globe_integration()
            self.log("Globe integration ready")
        
        self.log("Control Center FULLY OPERATIONAL", "success")
        
    def _spawn_default_fleet(self):
        """Spawn the default agent fleet"""
        if not self.orchestrator:
            return
            
        fleet = [
            (['shell', 'analyze', 'ai_think'], 'ShellMaster'),
            (['code_review', 'ai_review', 'read_file', 'write_file', 'ai_code'], 'CodeAI'),
            (['echo', 'analyze', 'ai_think'], 'UtilityBot'),
            (['shell', 'read_file', 'analyze'], 'FileScanner'),
        ]
        
        for caps, name in fleet:
            try:
                if self.openrouter_key and REAL_AGENTS_AVAILABLE:
                    # Spawn AI-enabled agent
                    agent_id = self._spawn_ai_agent(caps, name)
                else:
                    agent_id = self.orchestrator.spawn_agent(caps, name)
                self.log(f"Spawned {name} ({agent_id[:16]}...)")
            except Exception as e:
                self.log(f"Failed to spawn {name}: {e}", "error")
    
    def _spawn_ai_agent(self, capabilities: list, name: str) -> str:
        """Spawn an AI-enabled agent with OpenRouter"""
        import subprocess
        import sys
        
        self.orchestrator.agent_counter += 1
        agent_id = f"ai_agent_{self.orchestrator.agent_counter}_{int(time.time())}"
        
        agent_work_dir = self.orchestrator.work_dir / agent_id
        agent_work_dir.mkdir(parents=True, exist_ok=True)
        
        cmd = [
            sys.executable,
            "-m", "chimera_real_agents.core.worker_agent_ai",
            "--agent-id", agent_id,
            "--name", name,
            "--capabilities", ",".join(capabilities),
            "--work-dir", str(self.orchestrator.work_dir),
            "--openrouter-key", self.openrouter_key
        ]
        
        process = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        
        from chimera_real_agents.core.orchestrator import SpawnedAgentProcess
        agent_proc = SpawnedAgentProcess(
            agent_id=agent_id, name=name, capabilities=capabilities,
            process=process, work_dir=agent_work_dir, spawned_at=time.time()
        )
        
        self.orchestrator.agents[agent_id] = agent_proc
        for cap in capabilities:
            self.orchestrator.capability_index[cap].add(agent_id)
        self.orchestrator.mesh.register_agent(agent_id, capabilities, {'name': name})
        self.orchestrator.stats['agents_spawned'] += 1
        
        # Register with globe
        if GLOBE_AVAILABLE and hasattr(self, 'globe'):
            self.globe.create_agent(agent_id, name, capabilities)
            asyncio.create_task(self.globe.broadcast({
                "type": "AGENT_SPAWNED",
                "agent": {
                    "id": agent_id,
                    "name": name,
                    "capabilities": capabilities
                }
            }))
        
        return agent_id
    
    async def stop(self):
        """Shutdown all subsystems"""
        self.log("Shutting down Control Center...", "system")
        
        if self.orchestrator:
            self.orchestrator.stop()
            self.log("Orchestrator stopped")
        
        self.log("Shutdown complete", "success")
    
    # ========================================================================
    # AGENT OPERATIONS
    # ========================================================================
    
    def get_agents(self) -> List[Dict]:
        """Get all agents"""
        if not self.orchestrator:
            return []
        return self.orchestrator.get_all_agents()
    
    def spawn_agent(self, capabilities: List[str], name: str = None) -> Optional[str]:
        """Spawn a new agent"""
        if not self.orchestrator:
            return None
            
        if self.openrouter_key and 'ai_' in ','.join(capabilities):
            return self._spawn_ai_agent(capabilities, name)
        else:
            return self.orchestrator.spawn_agent(capabilities, name)
    
    def kill_agent(self, agent_id: str) -> bool:
        """Kill an agent"""
        if not self.orchestrator:
            return False
        
        result = self.orchestrator.kill_agent(agent_id)
        
        # Remove from globe
        if result and GLOBE_AVAILABLE and hasattr(self, 'globe'):
            self.globe.remove_agent(agent_id)
            asyncio.create_task(self.globe.broadcast({
                "type": "AGENT_KILLED",
                "agent_id": agent_id
            }))
        
        return result
    
    # ========================================================================
    # TASK OPERATIONS
    # ========================================================================
    
    def submit_task(self, task_type: str, params: Dict, agent_id: str = None) -> str:
        """Submit a task to the system"""
        task_id = None
        
        # Route to orchestrator if available
        if self.orchestrator:
            task_id = self.orchestrator.submit_task(task_type, params)
            self.tasks[task_id] = {
                "id": task_id,
                "type": task_type,
                "params": params,
                "status": "submitted",
                "created_at": datetime.now().isoformat()
            }
            
            # Start journey on globe
            if GLOBE_AVAILABLE and hasattr(self, 'globe'):
                # Find an available agent if none specified
                if not agent_id and self.orchestrator.agents:
                    agent_id = list(self.orchestrator.agents.keys())[0]
                
                if agent_id:
                    self.globe.start_task_journey(agent_id, task_id, task_type)
                    asyncio.create_task(self.globe.broadcast({
                        "type": "TASK_STARTED",
                        "task": {
                            "task_id": task_id,
                            "agent_id": agent_id,
                            "task_type": task_type
                        }
                    }))
        
        # Handle AI tasks directly if no orchestrator
        elif self.ai_bridge and task_type.startswith('ai_'):
            task_id = f"ai_task_{int(time.time() * 1000)}"
            asyncio.create_task(self._run_ai_task(task_id, task_type, params))
        
        return task_id
    
    async def _run_ai_task(self, task_id: str, task_type: str, params: Dict):
        """Run an AI task asynchronously"""
        try:
            self.tasks[task_id] = {
                "id": task_id,
                "type": task_type,
                "status": "running",
                "created_at": datetime.now().isoformat()
            }
            
            if task_type == 'ai_code':
                result = await self.ai_bridge.generate_code(
                    instruction=params.get('instruction', ''),
                    language=params.get('language', 'python'),
                    context=params.get('context', {})
                )
            elif task_type == 'ai_review':
                result = await self.ai_bridge.review_code(
                    code=params.get('code', ''),
                    file_path=params.get('file_path', '')
                )
            elif task_type == 'ai_think':
                result = await self.ai_bridge.think(
                    prompt=params.get('prompt', ''),
                    task_type=params.get('task_type', 'analysis')
                )
            else:
                result = {"error": "Unknown AI task type"}
            
            self.tasks[task_id].update({
                "status": "completed",
                "result": result,
                "completed_at": datetime.now().isoformat()
            })
            
            # Complete journey on globe
            if GLOBE_AVAILABLE and hasattr(self, 'globe'):
                self.globe.complete_task_journey(task_id, result)
                asyncio.create_task(self.globe.broadcast({
                    "type": "TASK_COMPLETED",
                    "task_id": task_id,
                    "result": result
                }))
            
        except Exception as e:
            self.tasks[task_id].update({
                "status": "failed",
                "error": str(e)
            })
            
            # Fail journey on globe
            if GLOBE_AVAILABLE and hasattr(self, 'globe'):
                self.globe.fail_task_journey(task_id, str(e))
                asyncio.create_task(self.globe.broadcast({
                    "type": "TASK_FAILED",
                    "task_id": task_id,
                    "error": str(e)
                }))
    
    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """Get task status"""
        # Check local cache
        if task_id in self.tasks:
            return self.tasks[task_id]
        
        # Check orchestrator
        if self.orchestrator:
            return self.orchestrator.get_task_status(task_id)
        
        return None
    
    def get_task_result(self, task_id: str) -> Optional[Dict]:
        """Get task result"""
        # Try orchestrator first
        if self.orchestrator:
            for agent in self.orchestrator.agents.values():
                result_file = agent.work_dir / "results" / f"{task_id}.json"
                if result_file.exists():
                    return json.loads(result_file.read_text())
        
        # Check local cache
        task = self.tasks.get(task_id)
        if task and task.get('status') == 'completed':
            return task.get('result')
        
        return None
    
    # ========================================================================
    # AI CHAT
    # ========================================================================
    
    async def chat(self, message: str, session_id: str = None, model: str = None) -> Dict:
        """Chat with AI - uses local brain if no OpenRouter"""
        if not self.ai_bridge:
            # Use local brain for smart responses (no API key needed!)
            try:
                from chimera_core.local_brain import get_local_brain
                brain = get_local_brain()
                response_text = brain.generate_response(message)
                return {
                    "response": response_text,
                    "session_id": session_id or "local",
                    "model": "chimera-local-brain"
                }
            except Exception as e:
                return {
                    "response": f"[CHIMERA] I received: '{message}'\n\n(Local brain error: {e})",
                    "session_id": session_id or "fallback",
                    "model": "chimera-fallback"
                }
        
        # Create session if needed
        if not session_id:
            session_id = f"session_{int(time.time() * 1000)}"
        
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "id": session_id,
                "created_at": datetime.now().isoformat(),
                "messages": []
            }
        
        # Add user message
        self.sessions[session_id]["messages"].append({
            "role": "user",
            "content": message,
            "timestamp": datetime.now().isoformat()
        })
        
        # Get AI response
        try:
            response = await self.ai_bridge.chat(
                message=message,
                history=self.sessions[session_id]["messages"][-10:],
                model_preference=model
            )
            
            # Add assistant message
            self.sessions[session_id]["messages"].append({
                "role": "assistant",
                "content": response.get('content', ''),
                "model": response.get('model', 'unknown'),
                "timestamp": datetime.now().isoformat()
            })
            
            # Add to thought stream
            self.thought_stream.append(f"AI: {response.get('content', '')[:100]}...")
            if len(self.thought_stream) > 50:
                self.thought_stream = self.thought_stream[-50:]
            
            return {
                "response": response.get('content', ''),
                "model": response.get('model', 'unknown'),
                "session_id": session_id,
                "cost": response.get('cost', 0)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    # ========================================================================
    # COGNITIVE SYSTEM
    # ========================================================================
    
    def get_agent_dna(self) -> Dict:
        """Get agent DNA"""
        if self.integration:
            try:
                # Run async method sync
                loop = asyncio.get_event_loop()
                return loop.run_until_complete(self.integration.get_agent_dna())
            except:
                pass
        
        return {
            "agent_id": "coco_control_center",
            "generation": 1,
            "confidence": 85,
            "instability_risk": 5,
            "mutations": 3,
            "memory_freshness_days": 0,
            "name": "Chimera Control Center",
            "role": "orchestrator"
        }
    
    def update_sliders(self, updates: Dict) -> Dict:
        """Update cognitive sliders"""
        for key, value in updates.items():
            if key in self.cognitive_sliders and value is not None:
                self.cognitive_sliders[key] = max(0, min(100, int(value)))
        return self.cognitive_sliders
    
    def get_thought_stream(self) -> List[str]:
        """Get thought stream"""
        if not self.thought_stream:
            return ["System initialized...", "Awaiting input...", "All systems nominal"]
        return self.thought_stream[-20:]
    
    # ========================================================================
    # SYSTEM STATUS
    # ========================================================================
    
    def get_status(self) -> Dict:
        """Get full system status"""
        status = {
            "status": "operational",
            "version": "1.0.0",
            "started_at": self.started_at.isoformat(),
            "uptime_seconds": (datetime.now() - self.started_at).total_seconds(),
            "agents": {
                "active": len(self.orchestrator.agents) if self.orchestrator else 0,
                "total": self.orchestrator.stats.get('agents_spawned', 0) if self.orchestrator else 0
            },
            "tasks": {
                "active": len([t for t in self.tasks.values() if t.get('status') == 'running']),
                "completed": self.orchestrator.stats.get('completed_tasks', 0) if self.orchestrator else 0,
                "total": len(self.tasks)
            },
            "ai": {
                "available": self.ai_bridge is not None,
                "models": 40 if self.ai_bridge else 0
            },
            "sessions": len(self.sessions),
            "logs_count": len(self.system_logs)
        }
        
        # Add globe status
        if GLOBE_AVAILABLE and hasattr(self, 'globe'):
            globe_agents = len(self.globe.agents)
            traveling = len([a for a in self.globe.agents.values() if a.state == "traveling"])
            status["globe"] = {
                "available": True,
                "agents_on_globe": globe_agents,
                "traveling": traveling,
                "url": "http://localhost:8090"  # Default globe URL
            }
        else:
            status["globe"] = {"available": False}
        
        return status


# ============================================================================
# GLOBAL INSTANCE
# ============================================================================

control_center: Optional[ChimeraControlCenter] = None

# ============================================================================
# FASTAPI APP
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    global control_center
    
    # Startup
    openrouter_key = os.environ.get('OPENROUTER_API_KEY', '')
    control_center = ChimeraControlCenter(openrouter_key=openrouter_key)
    await control_center.start()
    
    # Initialize Chimera Core
    if CHIMERA_CORE_AVAILABLE:
        print("[INIT] Starting Chimera Core...")
        # Initialize database (creates tables)
        db = get_database()
        print(f"[INIT] Database ready: {db.db_path}")
        
        # Initialize memory system
        memory = get_memory_manager()
        print(f"[INIT] Memory system ready: {memory.memory_dir}")
        
        # Initialize CRM
        crm = get_crm()
        print(f"[INIT] CRM ready: {crm.get_crm_stats()}")
        
        # Initialize knowledge base
        kb = get_knowledge()
        print(f"[INIT] Knowledge base ready: {kb.get_stats()}")
        
        # Start scheduler
        scheduler = get_scheduler()
        scheduler.start()
        print(f"[INIT] Scheduler started with {len(scheduler.tasks)} tasks")
    
    yield
    
    # Shutdown
    if CHIMERA_CORE_AVAILABLE:
        scheduler = get_scheduler()
        scheduler.stop()
        print("[SHUTDOWN] Scheduler stopped")
    
    await control_center.stop()

# Create app
app = FastAPI(
    title="Chimera Control Center",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# Include Chimera Core router (OpenClaw-style features)
if CHIMERA_CORE_AVAILABLE:
    app.include_router(core_router)
    print("[INIT] Chimera Core routes loaded")

# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/api/status")
async def get_status():
    """Get system status"""
    return control_center.get_status()

@app.get("/api/agents")
async def list_agents():
    """List all agents"""
    return {"agents": control_center.get_agents()}

@app.post("/api/agents/spawn")
async def spawn_agent(req: SpawnRequest):
    """Spawn a new agent"""
    agent_id = control_center.spawn_agent(req.capabilities, req.name)
    if agent_id:
        return {"success": True, "agent_id": agent_id}
    raise HTTPException(status_code=500, detail="Failed to spawn agent")

@app.delete("/api/agents/{agent_id}")
async def kill_agent(agent_id: str):
    """Kill an agent"""
    success = control_center.kill_agent(agent_id)
    return {"success": success}

@app.get("/api/tasks")
async def list_tasks():
    """List all tasks"""
    return {
        "tasks": list(control_center.tasks.values()),
        "count": len(control_center.tasks)
    }

@app.post("/api/tasks")
async def submit_task(req: TaskRequest):
    """Submit a task"""
    task_id = control_center.submit_task(req.task_type, req.params)
    if task_id:
        return {"success": True, "task_id": task_id}
    raise HTTPException(status_code=500, detail="Failed to submit task")

@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    """Get task status"""
    status = control_center.get_task_status(task_id)
    if status:
        return status
    raise HTTPException(status_code=404, detail="Task not found")

@app.get("/api/tasks/{task_id}/result")
async def get_task_result(task_id: str):
    """Get task result"""
    result = control_center.get_task_result(task_id)
    if result:
        return result
    raise HTTPException(status_code=404, detail="Result not found")

@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Chat with AI"""
    result = await control_center.chat(
        req.message, req.session_id, req.model_preference
    )
    return result

@app.get("/api/dna")
async def get_dna():
    """Get agent DNA"""
    return control_center.get_agent_dna()

@app.get("/api/sliders")
async def get_sliders():
    """Get cognitive sliders"""
    return control_center.cognitive_sliders

@app.post("/api/sliders")
async def update_sliders(req: SliderUpdate):
    """Update cognitive sliders"""
    updates = req.dict(exclude_unset=True)
    return control_center.update_sliders(updates)

@app.get("/api/thoughts")
async def get_thoughts():
    """Get thought stream"""
    return {"thoughts": control_center.get_thought_stream()}

@app.get("/api/logs")
async def get_logs(limit: int = 100):
    """Get system logs"""
    return {"logs": control_center.system_logs[-limit:]}

@app.post("/api/command")
async def exec_command(req: CommandRequest):
    """Execute a command"""
    cmd = req.command.strip()
    parts = cmd.split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    
    # Route commands
    if action == "shell" and arg:
        task_id = control_center.submit_task("shell", {"command": arg})
        return {"success": True, "task_id": task_id, "type": "shell"}
    
    elif action == "review" and arg:
        task_id = control_center.submit_task("ai_review" if control_center.ai_bridge else "code_review", 
                                              {"file_path": arg})
        return {"success": True, "task_id": task_id, "type": "review"}
    
    elif action == "code" and arg:
        task_id = control_center.submit_task("ai_code", {
            "instruction": arg,
            "language": "python",
            "output_path": f"generated_{int(time.time())}.py"
        })
        return {"success": True, "task_id": task_id, "type": "ai_code"}
    
    elif action == "think" and arg:
        task_id = control_center.submit_task("ai_think", {
            "prompt": arg,
            "task_type": "analysis"
        })
        return {"success": True, "task_id": task_id, "type": "ai_think"}
    
    elif action == "analyze":
        task_id = control_center.submit_task("analyze", {"path": arg or "."})
        return {"success": True, "task_id": task_id, "type": "analyze"}
    
    elif action == "spawn" and arg:
        caps = arg.split(",")
        agent_id = control_center.spawn_agent(caps)
        return {"success": True, "agent_id": agent_id, "type": "spawn"}
    
    elif action == "kill" and arg:
        success = control_center.kill_agent(arg)
        return {"success": success, "type": "kill"}
    
    else:
        # Unknown command - echo
        task_id = control_center.submit_task("echo", {"message": cmd})
        return {"success": True, "task_id": task_id, "type": "echo"}

# ============================================================================
# WEBSOCKET
# ============================================================================

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """WebSocket for real-time updates"""
    await ws.accept()
    control_center.ws_clients.append(ws)
    
    try:
        # Send initial status
        await ws.send_json({
            "type": "CONNECTED",
            "data": control_center.get_status()
        })
        
        while True:
            # Receive message
            data = await ws.receive_text()
            msg = json.loads(data)
            
            # Handle different message types
            msg_type = msg.get('type', '')
            
            if msg_type == 'PING':
                await ws.send_json({"type": "PONG"})
            
            elif msg_type == 'GET_STATUS':
                await ws.send_json({
                    "type": "STATUS",
                    "data": control_center.get_status()
                })
            
            elif msg_type == 'COMMAND':
                # Execute command
                cmd = msg.get('command', '')
                # TODO: Execute and return result
                await ws.send_json({
                    "type": "COMMAND_RESULT",
                    "data": {"command": cmd, "status": "received"}
                })
            
    except WebSocketDisconnect:
        control_center.ws_clients.remove(ws)
    except Exception as e:
        print(f"[WS ERROR] {e}")
        if ws in control_center.ws_clients:
            control_center.ws_clients.remove(ws)

# ============================================================================
# WEB UI
# ============================================================================

def generate_ui() -> str:
    """Generate the unified web UI"""
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CHIMERA CONTROL CENTER</title>
    <style>
        :root {
            --bg-dark: #0a0a0f;
            --bg-panel: #12121a;
            --bg-card: #1a1a2e;
            --border-dim: #2a2a3e;
            --text-primary: #e0e0ff;
            --text-secondary: #8080a0;
            --accent-cognitive: #00d4ff;
            --accent-economic: #ffd700;
            --accent-autonomous: #00ff88;
            --accent-propaganda: #ff0066;
            --accent-memory: #9933ff;
            --accent-system: #ff6600;
            --danger: #ff3333;
            --success: #00ff88;
        }
        
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: 'Segoe UI', system-ui, sans-serif;
            background: var(--bg-dark);
            color: var(--text-primary);
            min-height: 100vh;
        }
        
        /* Header */
        .header {
            background: var(--bg-panel);
            border-bottom: 1px solid var(--border-dim);
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .logo {
            font-size: 1.5em;
            font-weight: 900;
            background: linear-gradient(90deg, var(--accent-cognitive), var(--accent-memory));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .status-badge {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 5px 15px;
            background: var(--bg-card);
            border-radius: 20px;
            font-size: 0.85em;
        }
        
        .status-dot {
            width: 8px;
            height: 8px;
            background: var(--success);
            border-radius: 50%;
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        
        /* Main Layout */
        .container {
            display: grid;
            grid-template-columns: 250px 1fr 300px;
            gap: 20px;
            padding: 20px;
            max-width: 1800px;
            margin: 0 auto;
        }
        
        /* Sidebar */
        .sidebar {
            display: flex;
            flex-direction: column;
            gap: 15px;
        }
        
        .nav-section {
            background: var(--bg-panel);
            border-radius: 10px;
            padding: 15px;
            border: 1px solid var(--border-dim);
        }
        
        .nav-title {
            font-size: 0.75em;
            text-transform: uppercase;
            letter-spacing: 2px;
            color: var(--text-secondary);
            margin-bottom: 10px;
        }
        
        .nav-btn {
            display: block;
            width: 100%;
            padding: 10px;
            margin: 5px 0;
            background: var(--bg-card);
            border: 1px solid var(--border-dim);
            color: var(--text-primary);
            border-radius: 6px;
            cursor: pointer;
            text-align: left;
            transition: all 0.2s;
        }
        
        .nav-btn:hover, .nav-btn.active {
            background: var(--accent-cognitive);
            color: var(--bg-dark);
        }
        
        /* Main Content */
        .main-content {
            background: var(--bg-panel);
            border-radius: 10px;
            border: 1px solid var(--border-dim);
            overflow: hidden;
        }
        
        .content-header {
            padding: 15px 20px;
            border-bottom: 1px solid var(--border-dim);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .content-title {
            font-size: 1.2em;
            font-weight: 600;
        }
        
        .content-body {
            padding: 20px;
            min-height: 500px;
        }
        
        /* Panels */
        .panel-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
        }
        
        .panel {
            background: var(--bg-card);
            border-radius: 8px;
            padding: 15px;
            border: 1px solid var(--border-dim);
        }
        
        .panel-title {
            font-size: 0.85em;
            color: var(--text-secondary);
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        
        .panel-value {
            font-size: 2em;
            font-weight: 700;
            color: var(--accent-cognitive);
        }
        
        /* Agent List */
        .agent-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        
        .agent-item {
            background: var(--bg-card);
            border-radius: 8px;
            padding: 12px;
            border: 1px solid var(--border-dim);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .agent-name {
            font-weight: 600;
        }
        
        .agent-caps {
            font-size: 0.75em;
            color: var(--text-secondary);
        }
        
        .agent-status {
            padding: 3px 10px;
            background: var(--success);
            color: var(--bg-dark);
            border-radius: 10px;
            font-size: 0.75em;
            font-weight: 600;
        }
        
        /* Command Input */
        .command-bar {
            display: flex;
            gap: 10px;
            margin-top: 20px;
            padding: 15px;
            background: var(--bg-card);
            border-radius: 8px;
        }
        
        .command-input {
            flex: 1;
            background: var(--bg-dark);
            border: 1px solid var(--border-dim);
            color: var(--text-primary);
            padding: 12px 15px;
            border-radius: 6px;
            font-size: 1em;
        }
        
        .command-input:focus {
            outline: none;
            border-color: var(--accent-cognitive);
        }
        
        .btn-primary {
            background: var(--accent-cognitive);
            color: var(--bg-dark);
            border: none;
            padding: 12px 25px;
            border-radius: 6px;
            font-weight: 600;
            cursor: pointer;
        }
        
        /* Right Panel */
        .right-panel {
            display: flex;
            flex-direction: column;
            gap: 15px;
        }
        
        .info-card {
            background: var(--bg-panel);
            border-radius: 10px;
            padding: 15px;
            border: 1px solid var(--border-dim);
        }
        
        .info-title {
            font-size: 0.85em;
            color: var(--text-secondary);
            margin-bottom: 10px;
        }
        
        /* Sliders */
        .slider-container {
            margin: 10px 0;
        }
        
        .slider-label {
            display: flex;
            justify-content: space-between;
            font-size: 0.85em;
            margin-bottom: 5px;
        }
        
        .slider {
            width: 100%;
            height: 6px;
            border-radius: 3px;
            background: var(--bg-card);
            outline: none;
            -webkit-appearance: none;
        }
        
        .slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            width: 16px;
            height: 16px;
            border-radius: 50%;
            background: var(--accent-cognitive);
            cursor: pointer;
        }
        
        /* Thought Stream */
        .thought-stream {
            max-height: 200px;
            overflow-y: auto;
            font-size: 0.85em;
            line-height: 1.6;
        }
        
        .thought-item {
            padding: 5px 0;
            border-bottom: 1px solid var(--border-dim);
            color: var(--text-secondary);
        }
        
        /* Logs */
        .log-container {
            max-height: 300px;
            overflow-y: auto;
            font-family: monospace;
            font-size: 0.8em;
        }
        
        .log-entry {
            padding: 3px 0;
            border-bottom: 1px solid var(--border-dim);
        }
        
        .log-time { color: var(--text-secondary); }
        .log-info { color: var(--accent-cognitive); }
        .log-error { color: var(--danger); }
        .log-success { color: var(--success); }
        
        /* Chat */
        .chat-container {
            display: flex;
            flex-direction: column;
            height: 400px;
        }
        
        .chat-messages {
            flex: 1;
            overflow-y: auto;
            padding: 10px;
            background: var(--bg-card);
            border-radius: 8px;
            margin-bottom: 10px;
        }
        
        .chat-message {
            margin: 8px 0;
            padding: 10px;
            border-radius: 8px;
        }
        
        .chat-message.user {
            background: var(--accent-cognitive);
            color: var(--bg-dark);
            margin-left: 20%;
        }
        
        .chat-message.assistant {
            background: var(--bg-dark);
            border: 1px solid var(--border-dim);
            margin-right: 20%;
        }
        
        /* Task List */
        .task-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        
        .task-item {
            background: var(--bg-card);
            padding: 10px;
            border-radius: 6px;
            border-left: 3px solid var(--accent-cognitive);
            font-size: 0.85em;
        }
        
        .task-item.completed { border-color: var(--success); }
        .task-item.failed { border-color: var(--danger); }
        
        /* Responsive */
        @media (max-width: 1200px) {
            .container {
                grid-template-columns: 200px 1fr;
            }
            .right-panel { display: none; }
        }
        
        @media (max-width: 768px) {
            .container {
                grid-template-columns: 1fr;
            }
            .sidebar { display: none; }
        }
    </style>
</head>
<body>
    <header class="header">
        <div class="logo">CHIMERA CONTROL CENTER</div>
        <div class="status-badge">
            <span class="status-dot"></span>
            <span id="system-status">OPERATIONAL</span>
        </div>
    </header>
    
    <div class="container">
        <!-- Sidebar -->
        <aside class="sidebar">
            <div class="nav-section">
                <div class="nav-title">Navigation</div>
                <button class="nav-btn active" onclick="showTab('dashboard')">📊 Dashboard</button>
                <button class="nav-btn" onclick="showTab('agents')">🤖 Agents</button>
                <button class="nav-btn" onclick="showTab('tasks')">📋 Tasks</button>
                <button class="nav-btn" onclick="showTab('chat')">💬 AI Chat</button>
                <button class="nav-btn" onclick="showTab('cognitive')">🧠 Cognitive</button>
                <button class="nav-btn" onclick="showTab('logs')">📜 Logs</button>
            </div>
            
            <div class="nav-section">
                <div class="nav-title">Quick Actions</div>
                <button class="nav-btn" onclick="spawnAgent()">+ Spawn Agent</button>
                <button class="nav-btn" onclick="runShell()">$ Shell Command</button>
                <button class="nav-btn" onclick="analyzeCode()">🔍 Analyze Code</button>
            </div>
            
            <div class="nav-section">
                <div class="nav-title">Visualization</div>
                <button class="nav-btn" onclick="openGlobe()">🌍 Open Globe</button>
                <div id="globe-status" style="font-size: 11px; color: var(--text-secondary); margin-top: 8px; padding: 0 10px;">
                    Globe: Not connected
                </div>
            </div>
        </aside>
        
        <!-- Main Content -->
        <main class="main-content">
            <div class="content-header">
                <h2 class="content-title" id="page-title">Dashboard</h2>
                <span id="page-subtitle">System Overview</span>
            </div>
            
            <div class="content-body" id="content-area">
                <!-- Content loaded dynamically -->
            </div>
            
            <!-- Command Bar -->
            <div class="command-bar">
                <input type="text" class="command-input" id="command-input" 
                       placeholder="Enter command (shell, review, code, think, analyze, spawn, kill)..."
                       onkeypress="handleCommandKey(event)">
                <button class="btn-primary" onclick="executeCommand()">EXECUTE</button>
            </div>
        </main>
        
        <!-- Right Panel -->
        <aside class="right-panel">
            <div class="info-card">
                <div class="info-title">COGNITIVE SLIDERS</div>
                <div class="slider-container">
                    <div class="slider-label">
                        <span>Verbosity</span>
                        <span id="val-verbosity">40%</span>
                    </div>
                    <input type="range" class="slider" id="verbosity" min="0" max="100" value="40"
                           oninput="updateSlider('verbosity', this.value)">
                </div>
                <div class="slider-container">
                    <div class="slider-label">
                        <span>Creativity</span>
                        <span id="val-creativity">60%</span>
                    </div>
                    <input type="range" class="slider" id="creativity" min="0" max="100" value="60"
                           oninput="updateSlider('creativity', this.value)">
                </div>
                <div class="slider-container">
                    <div class="slider-label">
                        <span>Technicality</span>
                        <span id="val-technicality">50%</span>
                    </div>
                    <input type="range" class="slider" id="technicality" min="0" max="100" value="50"
                           oninput="updateSlider('technicality', this.value)">
                </div>
            </div>
            
            <div class="info-card">
                <div class="info-title">THOUGHT STREAM</div>
                <div class="thought-stream" id="thought-stream">
                    <div class="thought-item">System initialized...</div>
                    <div class="thought-item">Awaiting input...</div>
                </div>
            </div>
            
            <div class="info-card">
                <div class="info-title">SYSTEM LOGS</div>
                <div class="log-container" id="log-container">
                    <div class="log-entry">
                        <span class="log-time">--:--:--</span>
                        <span class="log-info">System ready</span>
                    </div>
                </div>
            </div>
        </aside>
    </div>
    
    <script>
        // State
        let currentTab = 'dashboard';
        let agents = [];
        let tasks = [];
        let logs = [];
        let ws = null;
        
        // Initialize
        document.addEventListener('DOMContentLoaded', () => {
            connectWebSocket();
            loadDashboard();
            refreshData();
            setInterval(refreshData, 5000);
        });
        
        // WebSocket
        function connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${protocol}//${window.location.host}/ws`);
            
            ws.onopen = () => console.log('WebSocket connected');
            ws.onmessage = (e) => {
                const msg = JSON.parse(e.data);
                handleWebSocketMessage(msg);
            };
            ws.onclose = () => {
                console.log('WebSocket disconnected, reconnecting...');
                setTimeout(connectWebSocket, 3000);
            };
        }
        
        function handleWebSocketMessage(msg) {
            if (msg.type === 'STATUS') {
                updateStatus(msg.data);
            }
        }
        
        // Tab Navigation
        function showTab(tab) {
            currentTab = tab;
            document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));
            event.target.classList.add('active');
            
            const titles = {
                'dashboard': ['Dashboard', 'System Overview'],
                'agents': ['Agent Management', 'Spawn and Control Agents'],
                'tasks': ['Task Queue', 'Monitor and Manage Tasks'],
                'chat': ['AI Chat', 'Chat with 40+ Models'],
                'cognitive': ['Cognitive State', 'DNA and Thought Stream'],
                'logs': ['System Logs', 'Real-time Log Stream']
            };
            
            document.getElementById('page-title').textContent = titles[tab][0];
            document.getElementById('page-subtitle').textContent = titles[tab][1];
            
            switch(tab) {
                case 'dashboard': loadDashboard(); break;
                case 'agents': loadAgents(); break;
                case 'tasks': loadTasks(); break;
                case 'chat': loadChat(); break;
                case 'cognitive': loadCognitive(); break;
                case 'logs': loadLogs(); break;
            }
        }
        
        // Load Content
        async function loadDashboard() {
            const content = document.getElementById('content-area');
            content.innerHTML = `
                <div class="panel-grid">
                    <div class="panel">
                        <div class="panel-title">Active Agents</div>
                        <div class="panel-value" id="stat-agents">-</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">Tasks Completed</div>
                        <div class="panel-value" id="stat-tasks">-</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">AI Models</div>
                        <div class="panel-value" id="stat-models">-</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">Sessions</div>
                        <div class="panel-value" id="stat-sessions">-</div>
                    </div>
                </div>
                <div style="margin-top: 20px;">
                    <h3 style="margin-bottom: 15px;">Quick Stats</h3>
                    <p style="color: var(--text-secondary);">
                        Use the command bar below to execute tasks.<br>
                        Examples: <code>shell ls -la</code>, <code>code "fibonacci function"</code>, 
                        <code>think "analyze this"</code>, <code>spawn shell,analyze</code>
                    </p>
                </div>
            `;
            refreshStats();
        }
        
        async function loadAgents() {
            const content = document.getElementById('content-area');
            const res = await fetch('/api/agents');
            const data = await res.json();
            agents = data.agents || [];
            
            content.innerHTML = `
                <div style="margin-bottom: 20px;">
                    <button class="btn-primary" onclick="spawnAgent()">+ Spawn New Agent</button>
                </div>
                <div class="agent-list" id="agent-list">
                    ${agents.map(a => `
                        <div class="agent-item">
                            <div>
                                <div class="agent-name">${a.name}</div>
                                <div class="agent-caps">${a.capabilities?.join(', ')}</div>
                            </div>
                            <div style="display: flex; gap: 10px; align-items: center;">
                                <span class="agent-status">${a.status}</span>
                                <button onclick="killAgent('${a.agent_id}')" style="background: var(--danger); color: white; border: none; padding: 5px 10px; border-radius: 4px; cursor: pointer;">Kill</button>
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        async function loadTasks() {
            const content = document.getElementById('content-area');
            content.innerHTML = `
                <div class="task-list" id="task-list">
                    <p style="color: var(--text-secondary);">Submit tasks via the command bar to see them here.</p>
                </div>
            `;
        }
        
        async function loadChat() {
            const content = document.getElementById('content-area');
            content.innerHTML = `
                <div class="chat-container">
                    <div class="chat-messages" id="chat-messages"></div>
                    <div style="display: flex; gap: 10px;">
                        <input type="text" class="command-input" id="chat-input" 
                               placeholder="Message AI..." style="flex: 1;"
                               onkeypress="if(event.key==='Enter') sendChat()">
                        <button class="btn-primary" onclick="sendChat()">Send</button>
                    </div>
                </div>
            `;
        }
        
        async function loadCognitive() {
            const content = document.getElementById('content-area');
            const res = await fetch('/api/dna');
            const dna = await res.json();
            
            content.innerHTML = `
                <div class="panel-grid">
                    <div class="panel">
                        <div class="panel-title">Agent ID</div>
                        <div style="font-size: 1.2em; word-break: break-all;">${dna.agent_id}</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">Generation</div>
                        <div class="panel-value">${dna.generation}</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">Confidence</div>
                        <div class="panel-value">${dna.confidence}%</div>
                    </div>
                    <div class="panel">
                        <div class="panel-title">Mutations</div>
                        <div class="panel-value">${dna.mutations || 0}</div>
                    </div>
                </div>
                <div style="margin-top: 20px;">
                    <h3>Recent Thoughts</h3>
                    <div id="cognitive-thoughts" style="margin-top: 10px;"></div>
                </div>
            `;
            
            const thoughtsRes = await fetch('/api/thoughts');
            const thoughts = await thoughtsRes.json();
            document.getElementById('cognitive-thoughts').innerHTML = 
                thoughts.thoughts.map(t => `<div class="thought-item">${t}</div>`).join('');
        }
        
        async function loadLogs() {
            const content = document.getElementById('content-area');
            const res = await fetch('/api/logs?limit=50');
            const data = await res.json();
            
            content.innerHTML = `
                <div class="log-container" style="max-height: 500px;">
                    ${data.logs.map(l => `
                        <div class="log-entry">
                            <span class="log-time">${l.timestamp?.split('T')[1]?.split('.')[0] || '--:--:--'}</span>
                            <span class="log-${l.level}">${l.message}</span>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        // Actions
        async function executeCommand() {
            const input = document.getElementById('command-input');
            const cmd = input.value.trim();
            if (!cmd) return;
            
            input.value = '';
            addLog(`Executing: ${cmd}`, 'info');
            
            const res = await fetch('/api/command', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({command: cmd})
            });
            
            const result = await res.json();
            if (result.success) {
                addLog(`Task created: ${result.task_id?.slice(0, 16)}...`, 'success');
                if (result.type === 'ai_code' || result.type === 'ai_think') {
                    pollTaskResult(result.task_id);
                }
            } else {
                addLog(`Failed: ${result.error}`, 'error');
            }
        }
        
        function handleCommandKey(e) {
            if (e.key === 'Enter') executeCommand();
        }
        
        async function sendChat() {
            const input = document.getElementById('chat-input');
            const msg = input.value.trim();
            if (!msg) return;
            
            input.value = '';
            const container = document.getElementById('chat-messages');
            container.innerHTML += `<div class="chat-message user">${msg}</div>`;
            container.scrollTop = container.scrollHeight;
            
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({message: msg})
            });
            
            const result = await res.json();
            if (result.response) {
                container.innerHTML += `<div class="chat-message assistant">${result.response}</div>`;
            } else if (result.error) {
                container.innerHTML += `<div class="chat-message assistant" style="color:#ff6666">[ERROR] ${result.error}</div>`;
            } else {
                container.innerHTML += `<div class="chat-message assistant" style="color:#ff6666">[ERROR] No response from server</div>`;
            }
            container.scrollTop = container.scrollHeight;
        }
        
        async function spawnAgent() {
            const caps = prompt('Enter capabilities (comma-separated):', 'shell,analyze');
            if (!caps) return;
            
            const res = await fetch('/api/agents/spawn', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({capabilities: caps.split(',').map(c => c.trim())})
            });
            
            const result = await res.json();
            if (result.success) {
                addLog(`Spawned agent: ${result.agent_id.slice(0, 16)}...`, 'success');
                if (currentTab === 'agents') loadAgents();
            }
        }
        
        async function killAgent(id) {
            if (!confirm('Kill this agent?')) return;
            
            const res = await fetch(`/api/agents/${id}`, {method: 'DELETE'});
            const result = await res.json();
            if (result.success) {
                addLog('Agent killed', 'success');
                if (currentTab === 'agents') loadAgents();
            }
        }
        
        function runShell() {
            document.getElementById('command-input').value = 'shell ';
            document.getElementById('command-input').focus();
        }
        
        function analyzeCode() {
            document.getElementById('command-input').value = 'review ';
            document.getElementById('command-input').focus();
        }
        
        // Helpers
        async function refreshData() {
            refreshStats();
            refreshThoughts();
            if (currentTab === 'agents') loadAgents();
        }
        
        async function refreshStats() {
            const res = await fetch('/api/status');
            const status = await res.json();
            
            // Only update if dashboard elements exist (user is on dashboard tab)
            const statAgents = document.getElementById('stat-agents');
            const statTasks = document.getElementById('stat-tasks');
            const statModels = document.getElementById('stat-models');
            const statSessions = document.getElementById('stat-sessions');
            
            if (statAgents) statAgents.textContent = status.agents?.active || 0;
            if (statTasks) statTasks.textContent = status.tasks?.completed || 0;
            if (statModels) statModels.textContent = status.ai?.models || 0;
            if (statSessions) statSessions.textContent = status.sessions || 0;
            
            // Update globe status
            const globeStatus = document.getElementById('globe-status');
            if (globeStatus && status.globe) {
                if (status.globe.available) {
                    globeStatus.innerHTML = `Globe: ${status.globe.agents_on_globe} agents, ${status.globe.traveling} traveling`;
                    globeStatus.style.color = '#4ade80';
                } else {
                    globeStatus.textContent = 'Globe: Not connected';
                    globeStatus.style.color = 'var(--text-secondary)';
                }
            }
        }
        
        function openGlobe() {
            window.open('http://localhost:8090', '_blank');
        }
        
        async function refreshThoughts() {
            const res = await fetch('/api/thoughts');
            const data = await res.json();
            const container = document.getElementById('thought-stream');
            if (container && data.thoughts) {
                container.innerHTML = data.thoughts.map(t => 
                    `<div class="thought-item">${t}</div>`
                ).join('');
            }
        }
        
        async function pollTaskResult(taskId) {
            for (let i = 0; i < 30; i++) {
                await new Promise(r => setTimeout(r, 1000));
                const res = await fetch(`/api/tasks/${taskId}`);
                const status = await res.json();
                
                if (status.status === 'completed') {
                    const resultRes = await fetch(`/api/tasks/${taskId}/result`);
                    const result = await resultRes.json();
                    addLog(`Task completed!`, 'success');
                    console.log('Task result:', result);
                    return;
                } else if (status.status === 'failed') {
                    addLog(`Task failed: ${status.error}`, 'error');
                    return;
                }
            }
            addLog('Task timeout', 'error');
        }
        
        function updateSlider(name, value) {
            document.getElementById(`val-${name}`).textContent = value + '%';
            fetch('/api/sliders', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({[name]: parseInt(value)})
            });
        }
        
        function addLog(msg, level) {
            const container = document.getElementById('log-container');
            if (!container) return;
            
            const time = new Date().toLocaleTimeString();
            container.innerHTML = `<div class="log-entry">
                <span class="log-time">${time}</span>
                <span class="log-${level}">${msg}</span>
            </div>` + container.innerHTML;
        }
        
        function updateStatus(status) {
            const badge = document.getElementById('system-status');
            if (badge) badge.textContent = status.status.toUpperCase();
        }
    </script>
</body>
</html>"""

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main UI"""
    return HTMLResponse(content=generate_ui())

# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description='Chimera Control Center')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT, help='Port to run on')
    parser.add_argument('--openrouter-key', help='OpenRouter API key')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    
    args = parser.parse_args()
    
    # Set OpenRouter key if provided
    if args.openrouter_key:
        os.environ['OPENROUTER_API_KEY'] = args.openrouter_key
    
    import uvicorn
    
    print(f"""
+==================================================================+
|                                                                  |
|           CHIMERA CONTROL CENTER v1.0                            |
|                                                                  |
|           http://localhost:{args.port}                             |
|                                                                  |
|  Features:                                                       |
|  - Real Multi-Agent System (spawn, kill, monitor)               |
|  - AI Chat (40+ models via OpenRouter)                          |
|  - Task Queue (shell, code, analyze, review)                    |
|  - Cognitive Sliders (real-time adjustment)                     |
|  - Thought Stream (agent consciousness)                         |
|  - System Logs (real-time)                                      |
|                                                                  |
+==================================================================+
""")
    
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")

if __name__ == "__main__":
    main()
