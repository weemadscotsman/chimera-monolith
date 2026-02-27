#!/usr/bin/env python3
"""
Compound Surveillance Server
Dr. Evil Command Center Backend
"""
import json
import sqlite3
import asyncio
import websockets
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
import threading
import time

DB_PATH = Path("./memory/moltbot.db")
WS_PORT = 7345
HTTP_PORT = 8080

# Connected clients
clients = set()

async def broadcast(message):
    """Broadcast to all connected surveillance clients"""
    if clients:
        await asyncio.gather(
            *[client.send(json.dumps(message)) for client in clients],
            return_exceptions=True
        )

async def surveillance_handler(websocket, path):
    """Handle WebSocket connections from the lair"""
    clients.add(websocket)
    print(f"[SURVEILLANCE] Client connected. Total: {len(clients)}")
    
    try:
        # Send initial data
        await websocket.send(json.dumps({
            "type": "init",
            "agents": get_agents(),
            "chat": get_recent_chat(),
            "tasks": get_tasks()
        }))
        
        async for message in websocket:
            data = json.loads(message)
            await handle_command(data, websocket)
            
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        clients.remove(websocket)
        print(f"[SURVEILLANCE] Client disconnected. Total: {len(clients)}")

async def handle_command(data, websocket):
    """Handle commands from the overlord"""
    cmd_type = data.get("type")
    
    if cmd_type == "decree":
        decree = data.get("decree", "")
        print(f"[DECREE] {decree}")
        save_chat("user", f"[DECREE] {decree}")
        
        # Auto-responses
        responses = [
            ("kimi", "Your wish is my command, my liege!"),
            ("arcane", "The foundations align with your vision."),
            ("sparks", "MWAHAHA I LIKE IT!"),
            ("cipher", "Analyzing decree parameters..."),
            ("nexus", "Family acknowledges command")
        ]
        
        for agent, response in responses:
            save_chat(agent, response)
        
        await broadcast({
            "type": "decree",
            "decree": decree,
            "responses": responses
        })
    
    elif cmd_type == "summon":
        agent = data.get("agent", "")
        print(f"[SUMMON] {agent}")
        save_chat("user", f"[SUMMONS] {agent}")
        save_chat(agent, "*appears* You called, my liege?")
        
        await broadcast({
            "type": "summon",
            "agent": agent
        })
    
    elif cmd_type == "task":
        task = data.get("task", "")
        print(f"[TASK] {task}")
        save_task(task)
        
        await broadcast({
            "type": "task",
            "task": task
        })

def get_agents():
    """Get all agents from database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, role FROM agents WHERE is_active = 1")
        agents = [{"id": row[0], "name": row[1], "role": row[2]} for row in cursor.fetchall()]
        conn.close()
        return agents
    except:
        # Fallback
        return [
            {"id": "kimi", "name": "Kimi", "role": "king"},
            {"id": "arcane", "name": "Arcane", "role": "architect"},
            {"id": "sparks", "name": "Sparks", "role": "creative"},
            {"id": "cipher", "name": "Cipher", "role": "analyst"},
            {"id": "nexus", "name": "Nexus", "role": "diplomat"}
        ]

def get_recent_chat(limit=50):
    """Get recent family chat"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT c.sender_id, c.content, c.timestamp, a.name 
            FROM agent_chat c 
            JOIN agents a ON c.sender_id = a.id 
            ORDER BY c.timestamp DESC LIMIT ?
        """, (limit,))
        
        chat = []
        for row in cursor.fetchall():
            chat.append({
                "sender_id": row[0],
                "content": row[1],
                "timestamp": row[2],
                "sender_name": row[3]
            })
        
        conn.close()
        return list(reversed(chat))
    except:
        return []

def get_tasks():
    """Get active tasks"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, status FROM family_tasks WHERE status != 'completed'")
        tasks = [{"id": row[0], "title": row[1], "status": row[2]} for row in cursor.fetchall()]
        conn.close()
        return tasks
    except:
        return []

def save_chat(sender_id, content):
    """Save message to database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        import uuid
        from datetime import datetime
        
        cursor.execute("""
            INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
            VALUES (?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), sender_id, content, datetime.now().isoformat(), "chat"))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[ERROR] Could not save chat: {e}")

def save_task(title):
    """Save task to database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        import uuid
        from datetime import datetime
        
        cursor.execute("""
            INSERT INTO family_tasks (id, title, description, created_by, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()),
            title[:50],
            title,
            "user",
            "pending",
            datetime.now().isoformat(),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[ERROR] Could not save task: {e}")

class LairHandler(SimpleHTTPRequestHandler):
    """Serve the lair"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=".", **kwargs)
    
    def log_message(self, format, *args):
        print(f"[HTTP] {args[0]}")
    
    def do_GET(self):
        if self.path == '/':
            self.path = '/lair.html'
        return super().do_GET()

def start_http_server():
    """Start HTTP server"""
    server = HTTPServer(('localhost', HTTP_PORT), LairHandler)
    print(f"[HTTP] Serving lair at http://localhost:{HTTP_PORT}")
    server.serve_forever()

async def main():
    """Start everything"""
    print("""
    ================================================================
         COMPOUND SURVEILLANCE SYSTEM
         
         WebSocket: ws://localhost:7345
         HTTP: http://localhost:8080
         
         "I'm going to place them in an easily escapable
          situation involving an overly elaborate..."
    ================================================================
    """)
    
    # Check database
    if DB_PATH.exists():
        print(f"[OK] Database found: {DB_PATH}")
        print(f"[OK] Agents: {len(get_agents())}")
        print(f"[OK] Chat messages: {len(get_recent_chat(1000))}")
    else:
        print(f"[WARN] Database not found. Running in demo mode.")
    
    print(f"\n[STARTING] Servers...")
    print(f"[INFO] Open http://localhost:{HTTP_PORT} in your browser")
    print(f"[INFO] Press Ctrl+C to stop\n")
    
    # Start HTTP server in thread
    http_thread = threading.Thread(target=start_http_server, daemon=True)
    http_thread.start()
    
    # Start WebSocket server
    async with websockets.serve(surveillance_handler, "localhost", WS_PORT):
        print(f"[WEBSOCKET] Listening on port {WS_PORT}")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Surveillance system offline.")
