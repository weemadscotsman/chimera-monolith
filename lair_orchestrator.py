#!/usr/bin/env python3
"""
Evil Lair Orchestrator - Real Command Center
Connects the UI to actual moldyspot family system
"""
import json
import sqlite3
import uuid
import sys
import time
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler

# Add family to path
sys.path.insert(0, str(Path(__file__).parent))
from family.family_orchestrator import FamilyOrchestrator
from family.agent_registry import AgentRegistry
from family.royal_command import RoyalCommand

DB_PATH = Path("./memory/moltbot.db")
PORT = 8080

# Security constants
MAX_CONTENT_LENGTH = 1024 * 1024  # 1MB max request
MAX_REQUESTS_PER_MIN = 60  # Rate limiting

# Initialize the real systems
orchestrator = FamilyOrchestrator(str(DB_PATH))
registry = AgentRegistry(str(DB_PATH))
royal = RoyalCommand()

# Rate limiting storage
request_log = {}  # IP -> list of timestamps

def check_rate_limit(client_ip: str) -> bool:
    """Check if request is within rate limit"""
    now = time.time()
    if client_ip not in request_log:
        request_log[client_ip] = []
    
    # Remove old entries (> 60 seconds)
    request_log[client_ip] = [t for t in request_log[client_ip] if now - t < 60]
    
    # Check limit
    if len(request_log[client_ip]) >= MAX_REQUESTS_PER_MIN:
        return False
    
    request_log[client_ip].append(now)
    return True

class RealLairHandler(BaseHTTPRequestHandler):
    """Handle real orchestration commands"""
    
    def log_message(self, format, *args):
        print(f"[ORCHESTRATOR] {args[0]}")
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        # Rate limiting
        client_ip = self.client_address[0]
        if not check_rate_limit(client_ip):
            self.send_error(429, "Rate limit exceeded")
            return
        
        if self.path == '/' or self.path == '/lair.html':
            self.serve_html()
        elif self.path == '/health':
            self.send_json({
                "status": "healthy",
                "service": "lair_orchestrator",
                "timestamp": datetime.now().isoformat()
            })
        elif self.path == '/api/agents':
            self.serve_agents()
        elif self.path == '/api/chat':
            self.serve_chat()
        elif self.path == '/api/tasks':
            self.serve_tasks()
        elif self.path == '/api/stats':
            self.serve_stats()
        else:
            self.send_error(404)
    
    def do_POST(self):
        # Rate limiting
        client_ip = self.client_address[0]
        if not check_rate_limit(client_ip):
            self.send_error(429, "Rate limit exceeded")
            return
        
        # Content length validation
        content_len = int(self.headers.get('Content-Length', 0))
        if content_len > MAX_CONTENT_LENGTH:
            self.send_error(413, "Payload too large")
            return
        
        body = self.rfile.read(content_len).decode('utf-8')
        
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return
        
        if self.path == '/api/decree':
            self.handle_real_decree(data)
        elif self.path == '/api/summon':
            self.handle_real_summon(data)
        elif self.path == '/api/task':
            self.handle_real_task(data)
        elif self.path == '/api/family-meeting':
            self.handle_family_meeting(data)
        else:
            self.send_error(404)
    
    def send_json(self, data):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def serve_html(self):
        html_path = Path(__file__).parent / 'lair.html'
        if html_path.exists():
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(html_path.read_bytes())
        else:
            self.send_error(404)
    
    def serve_agents(self):
        """Get real agents from database"""
        try:
            agents = registry.list_agents()
            data = [{"id": a.id, "name": a.name, "role": a.role, "specialties": a.specialties} for a in agents]
            self.send_json(data)
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json([])
    
    def serve_chat(self):
        """Get real chat history"""
        try:
            messages = registry.get_chat_history(limit=50)
            self.send_json(messages)
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json([])
    
    def serve_tasks(self):
        """Get real tasks"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, title, status, assigned_to, created_at 
                FROM family_tasks 
                ORDER BY created_at DESC LIMIT 20
            """)
            tasks = []
            for row in cursor.fetchall():
                tasks.append({
                    "id": row[0],
                    "title": row[1],
                    "status": row[2],
                    "assigned": json.loads(row[3]) if row[3] else [],
                    "created": row[4]
                })
            conn.close()
            self.send_json(tasks)
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json([])
    
    def serve_stats(self):
        """Get real stats"""
        try:
            agents = registry.list_agents()
            chat_count = len(registry.get_chat_history(limit=1000))
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT COUNT(*) FROM family_tasks")
                task_count = cursor.fetchone()[0]
            except:
                task_count = 0
            conn.close()
            
            self.send_json({
                "agents": len(agents),
                "chat": chat_count,
                "tasks": task_count,
                "status": "OPERATIONAL"
            })
        except Exception as e:
            self.send_json({"agents": 0, "chat": 0, "tasks": 0})
    
    def handle_real_decree(self, data):
        """Issue a real decree - broadcasts to family"""
        decree = data.get('decree', '')
        print(f"[REAL DECREE] {decree}")
        
        try:
            # Use RoyalCommand to issue real decree
            royal.royal_decree(decree)
            
            self.send_json({
                "status": "DECREE ISSUED",
                "decree": decree,
                "responses": [
                    ("kimi", "Your wish is my command, my liege!"),
                    ("arcane", "The foundations align with your vision."),
                    ("sparks", "MWAHAHA I LIKE IT!"),
                    ("cipher", "Analyzing decree parameters..."),
                    ("nexus", "Family acknowledges command")
                ]
            })
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json({"status": "ERROR", "message": str(e)})
    
    def handle_real_summon(self, data):
        """Summon a real agent"""
        agent_id = data.get('agent', '')
        print(f"[REAL SUMMON] {agent_id}")
        
        try:
            agent = registry.get_agent(agent_id)
            if not agent:
                self.send_json({"status": "ERROR", "message": "Agent not found"})
                return
            
            # Use RoyalCommand to summon
            royal.summon_subject(agent_id, "Stand by for Overlord's command")
            
            self.send_json({
                "status": "AGENT SUMMONED",
                "agent": agent_id,
                "name": agent.name,
                "role": agent.role
            })
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json({"status": "ERROR", "message": str(e)})
    
    def handle_real_task(self, data):
        """Create a real task - family meeting + assignment"""
        task_desc = data.get('task', '')
        print(f"[REAL TASK] {task_desc}")
        
        try:
            # Summon family for the task
            task = orchestrator.summon_family(task_desc, priority=3)
            
            # Log it
            print(f"[TASK CREATED] {task.id}")
            print(f"[ASSIGNED TO] {task.assigned_to}")
            
            # Get agent names
            assigned_names = []
            for agent_id in task.assigned_to:
                agent = registry.get_agent(agent_id)
                if agent:
                    assigned_names.append(agent.name)
            
            self.send_json({
                "status": "TASK CREATED",
                "task_id": task.id,
                "title": task.title,
                "assigned": assigned_names,
                "meeting_notes": task.family_meeting_notes[:5]  # First 5 notes
            })
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json({"status": "ERROR", "message": str(e)})
    
    def handle_family_meeting(self, data):
        """Hold a real family meeting"""
        topic = data.get('topic', 'General discussion')
        print(f"[FAMILY MEETING] {topic}")
        
        try:
            royal.royal_audience()
            
            self.send_json({
                "status": "MEETING HELD",
                "topic": topic,
                "attendance": [a.name for a in registry.list_agents()]
            })
        except Exception as e:
            print(f"[ERROR] {e}")
            self.send_json({"status": "ERROR", "message": str(e)})


def print_banner():
    print("""
    ================================================================
         EVIL LAIR ORCHESTRATOR - REAL COMMAND CENTER
         
         This is NOT a drill. Real agents. Real tasks.
         
         HTTP: http://localhost:8080
         
         "One million dollars worth of orchestration power"
    ================================================================
    """)

def main():
    print_banner()
    
    # Verify systems
    try:
        agents = registry.list_agents()
        print(f"[OK] Royal Court loaded: {len(agents)} agents")
        for a in agents:
            print(f"   - {a.name} ({a.role})")
    except Exception as e:
        print(f"[WARN] Could not load agents: {e}")
    
    print(f"\n[STARTING] Orchestrator on http://localhost:{PORT}")
    print("[INFO] Commands now ACTUALLY control the family")
    print("[INFO] Press Ctrl+C to stop\n")
    
    server = HTTPServer(('localhost', PORT), RealLairHandler)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Orchestrator offline. The minions rest.")

if __name__ == "__main__":
    main()
