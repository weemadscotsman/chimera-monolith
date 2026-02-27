#!/usr/bin/env python3
"""
CHIMERA GLOBE SERVER
===================
3D Globe visualization for agent journeys integrated with Control Center

Features:
- Procedural planet with terrain
- Real-time agent travel visualization
- WebSocket updates from Control Center
- Task-to-journey mapping

Usage:
    python globe_server.py
    python globe_server.py --port 8090
"""

import os
import sys
import json
import asyncio
import argparse
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

# Add parent path
sys.path.insert(0, str(Path(__file__).parent))

from globe_integration import (
    get_globe_integration, GlobeIntegration, 
    JOURNEY_WAITING, JOURNEY_TRAVELING, JOURNEY_COMPLETED,
    router as globe_router
)

# ============================================================================
# THE GLOBE HTML (Embedded)
# ============================================================================

def get_globe_html() -> str:
    """Get the globe visualization HTML"""
    # Read the original globe HTML
    globe_html_path = Path(__file__).parent / "globe_visualization.html"
    if globe_html_path.exists():
        return globe_html_path.read_text()
    
    # Fallback: return placeholder
    return """<!DOCTYPE html>
<html>
<head><title>Globe Visualization</title></head>
<body style="background:#0a0a12;color:#fff;">
    <h1>Globe visualization file not found</h1>
    <p>Please ensure globe_visualization.html exists</p>
</body>
</html>"""

# ============================================================================
# WEBSOCKET MANAGER
# ============================================================================

class GlobeWebSocketManager:
    """Manages WebSocket connections for globe updates"""
    
    def __init__(self, globe_integration: GlobeIntegration):
        self.gi = globe_integration
        self.active_connections: list[WebSocket] = []
    
    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active_connections.append(ws)
        self.gi.register_ws_client(ws)
        
        # Send initial state
        await ws.send_json({
            "type": "INIT",
            "agents": self.gi.get_all_agents()
        })
    
    def disconnect(self, ws: WebSocket):
        if ws in self.active_connections:
            self.active_connections.remove(ws)
        self.gi.unregister_ws_client(ws)
    
    async def handle_message(self, ws: WebSocket, message: dict):
        """Handle incoming WebSocket messages"""
        msg_type = message.get("type", "")
        
        if msg_type == "PING":
            await ws.send_json({"type": "PONG"})
        
        elif msg_type == "START_JOURNEY":
            agent_id = message.get("agent_id")
            task_id = message.get("task_id")
            task_type = message.get("task_type", "shell")
            self.gi.start_task_journey(agent_id, task_id, task_type)
        
        elif msg_type == "COMPLETE_JOURNEY":
            task_id = message.get("task_id")
            self.gi.complete_task_journey(task_id)
        
        elif msg_type == "REGISTER_AGENT":
            agent_id = message.get("agent_id")
            name = message.get("name", f"Agent {agent_id}")
            capabilities = message.get("capabilities", [])
            self.gi.create_agent(agent_id, name, capabilities)
        
        elif msg_type == "REMOVE_AGENT":
            agent_id = message.get("agent_id")
            self.gi.remove_agent(agent_id)


# ============================================================================
# FASTAPI APP
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    # Startup
    gi = get_globe_integration()
    
    # Start the update loop
    update_task = asyncio.create_task(gi.start_update_loop())
    
    print("""
+==================================================================+
|                                                                  |
|           CHIMERA GLOBE SERVER                                   |
|                                                                  |
|           http://localhost:8090                                  |
|                                                                  |
|  Features:                                                       |
|  - 3D Procedural Planet                                          |
|  - Real-time Agent Visualization                                 |
|  - Task Journey Mapping                                          |
|  - WebSocket Live Updates                                        |
|                                                                  |
+==================================================================+
""")
    
    yield
    
    # Shutdown
    gi.stop()
    update_task.cancel()
    print("Globe server shutdown")

# Create app
app = FastAPI(
    title="Chimera Globe Server",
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

# Include globe API routes
app.include_router(globe_router)

# WebSocket manager
ws_manager = None

# ============================================================================
# ROUTES
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the globe visualization"""
    return HTMLResponse(content=get_globe_html())

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """WebSocket for real-time globe updates"""
    global ws_manager
    if ws_manager is None:
        ws_manager = GlobeWebSocketManager(get_globe_integration())
    
    await ws_manager.connect(ws)
    
    try:
        while True:
            data = await ws.receive_text()
            message = json.loads(data)
            await ws_manager.handle_message(ws, message)
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception as e:
        print(f"[WS ERROR] {e}")
        ws_manager.disconnect(ws)

# ============================================================================
# INTEGRATION WITH CONTROL CENTER
# ============================================================================

async def connect_to_control_center(globe_url: str = "ws://localhost:8080/ws"):
    """
    Connect to Control Center WebSocket to receive real agent updates.
    This allows the globe to show actual agent tasks from the Control Center.
    """
    import websockets
    
    gi = get_globe_integration()
    
    try:
        async with websockets.connect(globe_url) as ws:
            print(f"[GLOBE] Connected to Control Center at {globe_url}")
            
            while True:
                message = await ws.recv()
                data = json.loads(message)
                
                # Handle Control Center messages
                msg_type = data.get("type", "")
                
                if msg_type == "AGENT_SPAWNED":
                    # Register new agent on globe
                    agent_data = data.get("agent", {})
                    gi.create_agent(
                        agent_id=agent_data.get("id"),
                        name=agent_data.get("name", "Unknown"),
                        capabilities=agent_data.get("capabilities", [])
                    )
                
                elif msg_type == "AGENT_KILLED":
                    agent_id = data.get("agent_id")
                    gi.remove_agent(agent_id)
                
                elif msg_type == "TASK_STARTED":
                    # Start journey for this task
                    task_data = data.get("task", {})
                    agent_id = task_data.get("agent_id")
                    task_id = task_data.get("task_id")
                    task_type = task_data.get("task_type", "shell")
                    
                    if agent_id and task_id:
                        gi.start_task_journey(agent_id, task_id, task_type)
                
                elif msg_type == "TASK_COMPLETED":
                    task_id = data.get("task_id")
                    gi.complete_task_journey(task_id)
                
    except Exception as e:
        print(f"[GLOBE] Control Center connection error: {e}")
        print("[GLOBE] Retrying in 5 seconds...")
        await asyncio.sleep(5)
        asyncio.create_task(connect_to_control_center(globe_url))


# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description='Chimera Globe Server')
    parser.add_argument('--port', type=int, default=8090, help='Port to run on')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--control-center', default='ws://localhost:8080/ws',
                        help='Control Center WebSocket URL')
    parser.add_argument('--standalone', action='store_true',
                        help='Run without Control Center connection')
    
    args = parser.parse_args()
    
    import uvicorn
    
    # Start Control Center connection if not standalone
    if not args.standalone:
        asyncio.create_task(connect_to_control_center(args.control_center))
    
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")

if __name__ == "__main__":
    main()
