#!/usr/bin/env python3
"""
Compound Surveillance Server - Simple HTTP Version
No WebSocket bullshit, just works
"""
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

DB_PATH = Path("./memory/moltbot.db")
PORT = 8080

class LairHandler(BaseHTTPRequestHandler):
    """Handle all requests"""
    
    def log_message(self, format, *args):
        print(f"[LAIR] {args[0]}")
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/' or self.path == '/lair.html':
            self.serve_html()
        elif self.path == '/api/agents':
            self.serve_agents()
        elif self.path == '/api/chat':
            self.serve_chat()
        elif self.path == '/api/stats':
            self.serve_stats()
        elif self.path == '/api/health':
            self.serve_health()
        else:
            self.send_error(404)
    
    def do_POST(self):
        """Handle POST requests"""
        content_len = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_len).decode('utf-8')
        
        try:
            data = json.loads(body)
        except:
            data = {}
        
        if self.path == '/api/decree':
            self.handle_decree(data)
        elif self.path == '/api/summon':
            self.handle_summon(data)
        elif self.path == '/api/task':
            self.handle_task(data)
        else:
            self.send_error(404)
    
    def send_json(self, data):
        """Send JSON response"""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def serve_html(self):
        """Serve the lair HTML"""
        html_path = Path(__file__).parent / 'lair.html'
        if html_path.exists():
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(html_path.read_bytes())
        else:
            self.send_error(404, "Lair not found")
    
    def serve_agents(self):
        """Get all agents"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, role FROM agents WHERE is_active = 1")
            agents = [{"id": row[0], "name": row[1], "role": row[2]} for row in cursor.fetchall()]
            conn.close()
            self.send_json(agents)
        except Exception as e:
            print(f"[ERROR] {e}")
            # Fallback
            self.send_json([
                {"id": "kimi", "name": "Kimi", "role": "king"},
                {"id": "arcane", "name": "Arcane", "role": "architect"},
                {"id": "sparks", "name": "Sparks", "role": "creative"},
                {"id": "cipher", "name": "Cipher", "role": "analyst"},
                {"id": "nexus", "name": "Nexus", "role": "diplomat"}
            ])
    
    def serve_chat(self):
        """Get recent chat"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT c.sender_id, c.content, c.timestamp, a.name 
                FROM agent_chat c 
                LEFT JOIN agents a ON c.sender_id = a.id 
                ORDER BY c.timestamp DESC LIMIT 50
            """)
            
            chat = []
            for row in cursor.fetchall():
                chat.append({
                    "sender_id": row[0],
                    "content": row[1],
                    "timestamp": row[2],
                    "sender_name": row[3] or row[0]
                })
            
            conn.close()
            self.send_json(list(reversed(chat)))
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json([])
    
    def serve_stats(self):
        """Get system stats"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM agents WHERE is_active = 1")
            agent_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM agent_chat")
            chat_count = cursor.fetchone()[0]
            
            try:
                cursor.execute("SELECT COUNT(*) FROM family_tasks")
                task_count = cursor.fetchone()[0]
            except:
                task_count = 0
            
            conn.close()
            
            self.send_json({
                "agents": agent_count,
                "chat": chat_count,
                "tasks": task_count
            })
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json({"agents": 5, "chat": 0, "tasks": 0})
    
    def serve_health(self):
        """Health check"""
        self.send_json({"status": "EVIL OPERATIONAL"})
    
    def handle_decree(self, data):
        """Handle royal decree"""
        decree = data.get('decree', '')
        print(f"[DECREE] {decree}")
        
        # Save to database
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # User decree
            cursor.execute("""
                INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                VALUES (?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), "user", f"[DECREE] {decree}", datetime.now().isoformat(), "decree"))
            
            # Auto-responses
            responses = [
                ("kimi", "Your wish is my command, my liege!"),
                ("arcane", "The foundations align with your vision."),
                ("sparks", "MWAHAHA I LIKE IT!"),
                ("cipher", "Analyzing decree parameters..."),
                ("nexus", "Family acknowledges command")
            ]
            
            for agent_id, response in responses:
                cursor.execute("""
                    INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                    VALUES (?, ?, ?, ?, ?)
                """, (str(uuid.uuid4()), agent_id, response, datetime.now().isoformat(), "response"))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self.send_json({"status": "DECREE ISSUED", "decree": decree})
    
    def handle_summon(self, data):
        """Handle agent summon"""
        agent = data.get('agent', '')
        print(f"[SUMMON] {agent}")
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                VALUES (?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), "user", f"[SUMMONS] {agent}", datetime.now().isoformat(), "summons"))
            
            cursor.execute("""
                INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                VALUES (?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), agent, "*appears* You called, my liege?", datetime.now().isoformat(), "response"))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self.send_json({"status": "AGENT SUMMONED", "agent": agent})
    
    def handle_task(self, data):
        """Handle task creation"""
        task = data.get('task', '')
        print(f"[TASK] {task}")
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Save task
            try:
                cursor.execute("""
                    INSERT INTO family_tasks (id, title, description, created_by, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(uuid.uuid4()),
                    task[:50],
                    task,
                    "user",
                    "pending",
                    datetime.now().isoformat(),
                    datetime.now().isoformat()
                ))
            except:
                pass  # Table might not exist
            
            # Announce in chat
            cursor.execute("""
                INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                VALUES (?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), "user", f"[TASK] {task}", datetime.now().isoformat(), "task"))
            
            # Responses
            for agent in ['kimi', 'arcane', 'sparks', 'cipher', 'nexus']:
                responses = {
                    'kimi': 'Dividing task among family...',
                    'arcane': 'I shall architect this properly.',
                    'sparks': 'I HAVE IDEAS FOR THIS!',
                    'cipher': 'Analyzing requirements...',
                    'nexus': 'Coordinating family efforts.'
                }
                cursor.execute("""
                    INSERT INTO agent_chat (id, sender_id, content, timestamp, message_type)
                    VALUES (?, ?, ?, ?, ?)
                """, (str(uuid.uuid4()), agent, responses[agent], datetime.now().isoformat(), "response"))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self.send_json({"status": "TASK CREATED", "task": task})


def print_banner():
    print("""
    ================================================================
         COMPOUND SURVEILLANCE SYSTEM
         
         HTTP: http://localhost:8080
         
         "I'm going to place them in an easily escapable
          situation involving an overly elaborate..."
    ================================================================
    """)

def main():
    print_banner()
    
    # Check database
    if DB_PATH.exists():
        print(f"[OK] Database found: {DB_PATH}")
    else:
        print(f"[WARN] Database not found at {DB_PATH}")
        print("[INFO] Running in demo mode")
    
    print(f"[STARTING] Server on http://localhost:{PORT}")
    print("[INFO] Open your browser to that URL")
    print("[INFO] Press Ctrl+C to stop\n")
    
    server = HTTPServer(('localhost', PORT), LairHandler)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Surveillance system offline.")

if __name__ == "__main__":
    main()
