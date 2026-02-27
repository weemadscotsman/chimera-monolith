#!/usr/bin/env python3
"""
Evil Overlord Command Center Server
Serves the Dr. Evil surveillance dashboard
"""
import sys
import json
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
import sqlite3
import threading
import time

# Add family to path
sys.path.insert(0, str(Path(__file__).parent))
from family.agent_registry import AgentRegistry
from family.family_orchestrator import FamilyOrchestrator

DB_PATH = "./memory/moltbot.db"
PORT = 9999

# Security constants
MAX_CONTENT_LENGTH = 1024 * 1024  # 1MB max
MAX_REQUESTS_PER_MIN = 60  # Rate limiting

# Rate limiting storage
request_log = {}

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

class EvilHandler(SimpleHTTPRequestHandler):
    """Handle requests with evil efficiency"""
    
    def log_message(self, format, *args):
        """Custom logging - evil style"""
        print(f"[OVERLORD SERVER] {args[0]}")
    
    def _check_rate_limit(self):
        """Check rate limit for this request"""
        client_ip = self.client_address[0]
        if not check_rate_limit(client_ip):
            self.send_error(429, "Rate limit exceeded - too many evil requests")
            return False
        return True
    
    def do_GET(self):
        """Handle GET requests"""
        if not self._check_rate_limit():
            return
        
        if self.path == '/':
            self.path = '/evil_lair.html'
        elif self.path == '/health':
            self._send_json({
                "status": "healthy",
                "service": "evil_lair",
                "evil_level": "MAXIMUM",
                "timestamp": time.time()
            })
            return
        elif self.path == '/api/stats':
            self._send_stats()
            return
        elif self.path == '/api/agents':
            self._send_agents()
            return
        elif self.path == '/api/family-chat':
            self._send_chat()
            return
        elif self.path == '/api/health':
            self._send_health()
            return
        
        return SimpleHTTPRequestHandler.do_GET(self)
    
    def do_POST(self):
        """Handle POST requests"""
        if not self._check_rate_limit():
            return
        
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > MAX_CONTENT_LENGTH:
            self.send_error(413, "Payload too large - evil has limits")
            return
        
        body = self.rfile.read(content_length).decode('utf-8')
        
        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON - even evil needs valid data")
            return
        
        if self.path == '/api/royal-decree':
            self._handle_decree(data)
        elif self.path == '/api/summon':
            self._handle_summon(data)
        elif self.path == '/api/family-chat':
            self._handle_chat_message(data)
        else:
            self._send_json({"status": "unknown command"})
    
    def _send_json(self, data):
        """Send JSON response"""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def _send_stats(self):
        """Get evil statistics"""
        try:
            registry = AgentRegistry(DB_PATH)
            chat_count = len(registry.get_chat_history(limit=1000))
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Count tasks
            try:
                cursor.execute("SELECT COUNT(*) FROM family_tasks")
                task_count = cursor.fetchone()[0]
            except:
                task_count = 0
            
            conn.close()
            
            self._send_json({
                "agents": 5,
                "messages": chat_count,
                "tasks": task_count,
                "evil_level": "MAXIMUM"
            })
        except Exception as e:
            self._send_json({"error": str(e), "agents": 5, "messages": 36, "tasks": 0})
    
    def _send_agents(self):
        """Get agent list"""
        try:
            registry = AgentRegistry(DB_PATH)
            agents = registry.list_agents()
            
            data = [{
                "id": a.id,
                "name": a.name,
                "role": a.role,
                "specialties": a.specialties
            } for a in agents]
            
            self._send_json(data)
        except Exception as e:
            # Fallback data
            self._send_json([
                {"id": "kimi", "name": "Kimi", "role": "king", "specialties": ["Python", "Leadership"]},
                {"id": "arcane", "name": "Arcane", "role": "architect", "specialties": ["System Design", "Patterns"]},
                {"id": "sparks", "name": "Sparks", "role": "creative", "specialties": ["Brainstorming", "Chaos"]},
                {"id": "cipher", "name": "Cipher", "role": "analyst", "specialties": ["Data Analysis", "Security"]},
                {"id": "nexus", "name": "Nexus", "role": "diplomat", "specialties": ["Communication", "Coordination"]}
            ])
    
    def _send_chat(self):
        """Get family chat"""
        try:
            registry = AgentRegistry(DB_PATH)
            messages = registry.get_chat_history(limit=50)
            self._send_json(messages)
        except Exception as e:
            self._send_json([])
    
    def _send_health(self):
        """Health check"""
        self._send_json({"status": "EVIL OPERATIONAL", "timestamp": time.time()})
    
    def _handle_decree(self, data):
        """Handle royal decree"""
        decree = data.get('decree', 'No decree provided')
        print(f"[ROYAL DECREE] {decree}")
        
        try:
            registry = AgentRegistry(DB_PATH)
            registry.send_message('user', f"[ROYAL DECREE] {decree}", msg_type='decree')
            
            # Auto-responses from family
            responses = [
                ("kimi", "Your wish is my command, my liege!"),
                ("arcane", "The foundations shall align with your vision."),
                ("sparks", "MWAHAHA I LIKE WHERE THIS IS GOING!"),
                ("cipher", "Analyzing decree parameters..."),
                ("nexus", "The family acknowledges your command.")
            ]
            
            for agent_id, response in responses:
                registry.send_message(agent_id, response, recipient_id='user', msg_type='response')
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self._send_json({"status": "DECREE ISSUED", "message": decree})
    
    def _handle_summon(self, data):
        """Handle agent summon"""
        agent_id = data.get('agent_id')
        task = data.get('task', 'Unknown task')
        
        print(f"[SUMMON] {agent_id} assigned: {task}")
        
        try:
            registry = AgentRegistry(DB_PATH)
            registry.send_message('user', f"[SUMMONS] {agent_id}: {task}", msg_type='summons')
            
            # Agent acceptance
            acceptances = {
                'kimi': "At your service, my liege!",
                'arcane': "*bows* I shall weave the architecture you require.",
                'sparks': "YO! I GOT MAD IDEAS FOR THIS!",
                'cipher': "Acknowledged. Commencing analysis.",
                'nexus': "I shall coordinate this effort."
            }
            
            if agent_id in acceptances:
                registry.send_message(agent_id, acceptances[agent_id], recipient_id='user', msg_type='acceptance')
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self._send_json({"status": "AGENT SUMMONED", "agent": agent_id, "task": task})
    
    def _handle_chat_message(self, data):
        """Handle chat message from user"""
        content = data.get('content', '')
        
        try:
            registry = AgentRegistry(DB_PATH)
            registry.send_message('user', content, msg_type='chat')
        except Exception as e:
            print(f"[ERROR] {e}")
        
        self._send_json({"status": "MESSAGE SENT"})


def print_banner():
    """Print evil banner"""
    print("""
    ================================================================
              EVIL OVERLORD COMMAND CENTER
    
         "I'm going to place them in an easily escapable
          situation involving an overly elaborate..."
    
         Serving evil dashboard at: http://localhost:9999
    
    ================================================================
    """)


def main():
    """Run the evil server"""
    print_banner()
    
    # Check database
    db_path = Path(DB_PATH)
    if not db_path.exists():
        print(f"[WARNING] Database not found at {DB_PATH}")
        print("[INFO] Running in demo mode with mock data")
    else:
        print(f"[OK] Connected to database: {DB_PATH}")
        
        # Verify family exists
        try:
            registry = AgentRegistry(DB_PATH)
            agents = registry.list_agents()
            print(f"[OK] Royal Court loaded: {len(agents)} agents")
        except Exception as e:
            print(f"[WARNING] Could not load agents: {e}")
    
    print(f"[STARTING] Evil server on port {PORT}...")
    print("[INFO] Press Ctrl+C to stop the evil\n")
    
    server = HTTPServer(('localhost', PORT), EvilHandler)
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Evil has been stopped. The minions rest.")


if __name__ == "__main__":
    main()
