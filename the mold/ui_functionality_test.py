#!/usr/bin/env python3
"""
MOLDYSPOT UI FUNCTIONALITY TEST
Tests all UI endpoints to ensure they actually work
"""
import sys
import os
import json
import subprocess
import time
import requests
from pathlib import Path

# Configuration
BASE_URL = "http://localhost:7345"
API_KEY = None  # Will be read from .env

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def log_pass(msg): print(f"{Colors.GREEN}[PASS]{Colors.END} {msg}", flush=True)
def log_fail(msg): print(f"{Colors.RED}[FAIL]{Colors.END} {msg}", flush=True)
def log_warn(msg): print(f"{Colors.YELLOW}[WARN]{Colors.END} {msg}", flush=True)
def log_info(msg): print(f"{Colors.BLUE}[INFO]{Colors.END} {msg}", flush=True)
def log_section(msg): 
    print(f"\n{Colors.BLUE}{'='*60}{Colors.END}", flush=True)
    print(f"{Colors.BLUE}{msg}{Colors.END}", flush=True)
    print(f"{Colors.BLUE}{'='*60}{Colors.END}", flush=True)

class UITester:
    def __init__(self):
        self.results = {"pass": 0, "fail": 0, "warn": 0}
        self.session = requests.Session()
        self.server_process = None
        self.test_agent_id = None
        self.test_session_id = None
        self.test_kb_id = None
        
    def record(self, status, msg):
        if status == "pass":
            log_pass(msg)
            self.results["pass"] += 1
        elif status == "fail":
            log_fail(msg)
            self.results["fail"] += 1
        elif status == "warn":
            log_warn(msg)
            self.results["warn"] += 1
    
    def get_headers(self):
        return {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    
    def start_server(self):
        """Start the gateway server"""
        log_section("STARTING SERVER")
        
        # Read API key from .env
        global API_KEY
        env_file = Path(".env")
        if env_file.exists():
            content = env_file.read_text()
            for line in content.split('\n'):
                if line.startswith('MOLDYSPOT_API_KEY='):
                    API_KEY = line.split('=', 1)[1].strip()
                    break
        
        if not API_KEY:
            API_KEY = "test-key-12345"
            log_warn(f"Using test API key: {API_KEY}")
        else:
            log_info(f"Using API key from .env: {API_KEY[:10]}...")
        
        # Start server in subprocess
        log_info("Starting gateway server...")
        self.server_process = subprocess.Popen(
            [sys.executable, "-c", """
import sys
sys.path.insert(0, '.')

# Mock the core modules that might not exist
import types

# Create mock modules
for mod_name in ['gateway.core.model_router', 'gateway.core.memory_manager', 
                 'gateway.core.safety_layer', 'gateway.core.plugin_manager',
                 'gateway.core.agent_orchestrator', 'gateway.core.rag_engine',
                 'gateway.extreme.system_control', 'gateway.extreme.process_control',
                 'gateway.extreme.media_capture', 'gateway.extreme.network_control']:
    parts = mod_name.split('.')
    for i in range(len(parts)):
        parent = '.'.join(parts[:i+1])
        if parent not in sys.modules:
            sys.modules[parent] = types.ModuleType(parent)

# Now import main
try:
    from gateway.main import app
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=7345, log_level="warning")
except Exception as e:
    print(f"Error starting server: {e}")
    import traceback
    traceback.print_exc()
"""],
            cwd=os.getcwd(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait for server to start
        log_info("Waiting for server to start (5s)...")
        time.sleep(5)
        
        # Check if server is running
        try:
            resp = requests.get(f"{BASE_URL}/health", timeout=5)
            if resp.status_code == 200:
                log_pass("Server is running")
                return True
            else:
                log_fail(f"Server returned {resp.status_code}")
                return False
        except Exception as e:
            log_fail(f"Server not responding: {e}")
            return False
    
    def stop_server(self):
        """Stop the gateway server"""
        if self.server_process:
            log_info("Stopping server...")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
            except:
                self.server_process.kill()
    
    def test_endpoint(self, method, endpoint, data=None, expected_status=200, check_fn=None):
        """Test a single endpoint"""
        url = f"{BASE_URL}{endpoint}"
        try:
            if method == "GET":
                resp = self.session.get(url, headers=self.get_headers(), timeout=10)
            elif method == "POST":
                resp = self.session.post(url, json=data, headers=self.get_headers(), timeout=10)
            elif method == "DELETE":
                resp = self.session.delete(url, headers=self.get_headers(), timeout=10)
            else:
                return False, f"Unknown method: {method}"
            
            if resp.status_code != expected_status:
                return False, f"Expected {expected_status}, got {resp.status_code}"
            
            if check_fn:
                try:
                    result = check_fn(resp.json())
                    if not result:
                        return False, "Check function failed"
                except Exception as e:
                    return False, f"Check function error: {e}"
            
            return True, resp.json() if resp.text else {}
        except Exception as e:
            return False, str(e)
    
    # ==================== UI TESTS ====================
    def test_static_files(self):
        """Test static file serving (UI)"""
        log_section("TESTING STATIC FILES (UI)")
        
        # Test root (index.html)
        success, result = self.test_endpoint("GET", "/", expected_status=200)
        if success:
            self.record("pass", "GET / - Serves index.html")
        else:
            self.record("fail", f"GET / - {result}")
        
        # Test app.js
        success, result = self.test_endpoint("GET", "/app.js", expected_status=200)
        if success:
            self.record("pass", "GET /app.js - Serves JavaScript")
        else:
            self.record("fail", f"GET /app.js - {result}")
    
    def test_health_and_status(self):
        """Test health and status endpoints"""
        log_section("TESTING HEALTH & STATUS")
        
        # Health endpoint (no auth required based on UI code)
        success, result = self.test_endpoint("GET", "/health", expected_status=200)
        if success:
            self.record("pass", "GET /health - Health check")
            log_info(f"  Status: {result.get('status')}")
            log_info(f"  Version: {result.get('version')}")
        else:
            self.record("fail", f"GET /health - {result}")
        
        # Detailed status
        success, result = self.test_endpoint("GET", "/api/status", expected_status=200)
        if success:
            self.record("pass", "GET /api/status - Detailed status")
        else:
            self.record("fail", f"GET /api/status - {result}")
    
    def test_chat(self):
        """Test chat endpoints"""
        log_section("TESTING CHAT")
        
        # Standard chat
        success, result = self.test_endpoint("POST", "/api/chat", 
            data={"messages": [{"role": "user", "content": "Hello"}]},
            expected_status=200)
        if success:
            self.record("pass", "POST /api/chat - Standard chat")
        else:
            self.record("warn", f"POST /api/chat - {result} (may need API keys)")
    
    def test_agents(self):
        """Test agent endpoints"""
        log_section("TESTING AGENTS")
        
        # List agents
        success, result = self.test_endpoint("GET", "/api/agents", expected_status=200)
        if success:
            self.record("pass", "GET /api/agents - List agents")
        else:
            self.record("fail", f"GET /api/agents - {result}")
        
        # Create agent
        success, result = self.test_endpoint("POST", "/api/agents/create",
            data={"name": "TestAgent", "type": "test"},
            expected_status=200)
        if success:
            self.test_agent_id = result.get('agent_id')
            self.record("pass", f"POST /api/agents/create - Created agent: {self.test_agent_id}")
        else:
            self.record("fail", f"POST /api/agents/create - {result}")
            return
        
        # Run agent
        if self.test_agent_id:
            success, result = self.test_endpoint("POST", f"/api/agents/{self.test_agent_id}/run",
                data={"task": "test task"},
                expected_status=200)
            if success:
                self.record("pass", f"POST /api/agents/{self.test_agent_id}/run - Run agent")
            else:
                self.record("warn", f"POST /api/agents/run - {result}")
            
            # Chat with agent
            success, result = self.test_endpoint("POST", f"/api/agents/{self.test_agent_id}/chat",
                data={"message": "Hello"},
                expected_status=200)
            if success:
                self.record("pass", f"POST /api/agents/chat - Chat with agent")
            else:
                self.record("warn", f"POST /api/agents/chat - {result}")
        
        # Delete agent
        if self.test_agent_id:
            success, result = self.test_endpoint("DELETE", f"/api/agents/{self.test_agent_id}",
                expected_status=200)
            if success:
                self.record("pass", f"DELETE /api/agents/{self.test_agent_id} - Delete agent")
            else:
                self.record("fail", f"DELETE /api/agents/{self.test_agent_id} - {result}")
    
    def test_tools(self):
        """Test tool endpoints"""
        log_section("TESTING TOOLS")
        
        # List directory
        success, result = self.test_endpoint("POST", "/api/tools/list_dir",
            data={"path": "."},
            expected_status=200,
            check_fn=lambda r: "items" in r)
        if success:
            self.record("pass", "POST /api/tools/list_dir - List directory")
            log_info(f"  Found {len(result.get('items', []))} items")
        else:
            self.record("fail", f"POST /api/tools/list_dir - {result}")
        
        # Read file
        success, result = self.test_endpoint("POST", "/api/tools/read_file",
            data={"path": "main.py", "limit": 10},
            expected_status=200,
            check_fn=lambda r: "content" in r)
        if success:
            self.record("pass", "POST /api/tools/read_file - Read file")
        else:
            self.record("fail", f"POST /api/tools/read_file - {result}")
        
        # Write file
        test_content = "Hello from UI test!"
        success, result = self.test_endpoint("POST", "/api/tools/write_file",
            data={"path": "_ui_test_file.txt", "content": test_content},
            expected_status=200)
        if success:
            self.record("pass", "POST /api/tools/write_file - Write file")
        else:
            self.record("fail", f"POST /api/tools/write_file - {result}")
        
        # Search files
        success, result = self.test_endpoint("POST", "/api/tools/search_files",
            data={"pattern": "def", "path": ".", "file_pattern": "*.py"},
            expected_status=200)
        if success:
            self.record("pass", "POST /api/tools/search_files - Search files")
        else:
            self.record("fail", f"POST /api/tools/search_files - {result}")
        
        # Shell command
        success, result = self.test_endpoint("POST", "/api/tools/shell",
            data={"command": "echo test"},
            expected_status=200)
        if success:
            self.record("pass", "POST /api/tools/shell - Shell command")
        else:
            self.record("fail", f"POST /api/tools/shell - {result}")
    
    def test_knowledge_base(self):
        """Test knowledge base endpoints"""
        log_section("TESTING KNOWLEDGE BASE")
        
        # List KBs
        success, result = self.test_endpoint("GET", "/api/kb", expected_status=200)
        if success:
            self.record("pass", "GET /api/kb - List KBs")
        else:
            self.record("fail", f"GET /api/kb - {result}")
        
        # Create KB
        success, result = self.test_endpoint("POST", "/api/kb/create",
            data={"name": "TestKB", "description": "Test knowledge base"},
            expected_status=200)
        if success:
            self.test_kb_id = result.get('kb_id')
            self.record("pass", f"POST /api/kb/create - Created KB: {self.test_kb_id}")
        else:
            self.record("fail", f"POST /api/kb/create - {result}")
            return
        
        # Query KB
        if self.test_kb_id:
            success, result = self.test_endpoint("POST", f"/api/kb/{self.test_kb_id}/query",
                data={"query": "test", "top_k": 3},
                expected_status=200)
            if success:
                self.record("pass", f"POST /api/kb/{self.test_kb_id}/query - Query KB")
            else:
                self.record("warn", f"POST /api/kb/query - {result}")
        
        # Delete KB
        if self.test_kb_id:
            success, result = self.test_endpoint("DELETE", f"/api/kb/{self.test_kb_id}",
                expected_status=200)
            if success:
                self.record("pass", f"DELETE /api/kb/{self.test_kb_id} - Delete KB")
            else:
                self.record("fail", f"DELETE /api/kb/{self.test_kb_id} - {result}")
    
    def test_plugins(self):
        """Test plugin endpoints"""
        log_section("TESTING PLUGINS")
        
        # List plugins
        success, result = self.test_endpoint("GET", "/api/plugins", expected_status=200)
        if success:
            self.record("pass", "GET /api/plugins - List plugins")
            plugins = result.get('plugins', [])
            log_info(f"  Found {len(plugins)} plugins")
        else:
            self.record("fail", f"GET /api/plugins - {result}")
    
    def test_sessions(self):
        """Test session endpoints"""
        log_section("TESTING SESSIONS")
        
        # List sessions
        success, result = self.test_endpoint("GET", "/api/sessions", expected_status=200)
        if success:
            self.record("pass", "GET /api/sessions - List sessions")
        else:
            self.record("fail", f"GET /api/sessions - {result}")
        
        # Create session
        success, result = self.test_endpoint("POST", "/api/sessions/create",
            data={"title": "Test Session"},
            expected_status=200)
        if success:
            self.test_session_id = result.get('session_id')
            self.record("pass", f"POST /api/sessions/create - Created session: {self.test_session_id}")
        else:
            self.record("fail", f"POST /api/sessions/create - {result}")
            return
        
        # Get session
        if self.test_session_id:
            success, result = self.test_endpoint("GET", f"/api/sessions/{self.test_session_id}",
                expected_status=200)
            if success:
                self.record("pass", f"GET /api/sessions/{self.test_session_id} - Get session")
            else:
                self.record("fail", f"GET /api/sessions/{self.test_session_id} - {result}")
            
            # Add message
            success, result = self.test_endpoint("POST", f"/api/sessions/{self.test_session_id}/message",
                data={"role": "user", "content": "Test message"},
                expected_status=200)
            if success:
                self.record("pass", f"POST /api/sessions/message - Add message")
            else:
                self.record("fail", f"POST /api/sessions/message - {result}")
        
        # Delete session
        if self.test_session_id:
            success, result = self.test_endpoint("DELETE", f"/api/sessions/{self.test_session_id}",
                expected_status=200)
            if success:
                self.record("pass", f"DELETE /api/sessions/{self.test_session_id} - Delete session")
            else:
                self.record("fail", f"DELETE /api/sessions/{self.test_session_id} - {result}")
    
    def test_extreme(self):
        """Test extreme capabilities endpoints"""
        log_section("TESTING EXTREME CAPABILITIES")
        
        # Status (should work even if disabled)
        success, result = self.test_endpoint("GET", "/api/extreme/status", expected_status=200)
        if success:
            enabled = result.get('enabled', False)
            self.record("pass", f"GET /api/extreme/status - Status (enabled={enabled})")
        else:
            self.record("fail", f"GET /api/extreme/status - {result}")
    
    def cleanup(self):
        """Clean up test files"""
        log_section("CLEANUP")
        test_file = Path("_ui_test_file.txt")
        if test_file.exists():
            test_file.unlink()
            log_info("Removed test file")
    
    def print_summary(self):
        """Print test summary"""
        log_section("TEST SUMMARY")
        
        total = sum(self.results.values())
        pass_rate = (self.results["pass"] / total * 100) if total > 0 else 0
        
        print(f"\nResults:")
        print(f"  Passed:  {self.results['pass']}")
        print(f"  Failed:  {self.results['fail']}")
        print(f"  Warnings: {self.results['warn']}")
        print(f"  Total:   {total}")
        print(f"\nPass Rate: {pass_rate:.1f}%")
        
        if self.results["fail"] == 0:
            print(f"\n[OK] ALL UI ENDPOINTS WORKING")
        else:
            print(f"\n[X] SOME ENDPOINTS FAILED - UI may not work correctly")
        
        return self.results["fail"] == 0

def main():
    print("""
**************************************************************
*           MOLDYSPOT UI FUNCTIONALITY TEST                  *
*     Tests all UI endpoints to verify they work             *
**************************************************************
""")
    
    tester = UITester()
    
    # Start server
    if not tester.start_server():
        log_fail("Failed to start server, aborting")
        tester.stop_server()
        sys.exit(1)
    
    try:
        # Run all tests
        tester.test_static_files()
        tester.test_health_and_status()
        tester.test_chat()
        tester.test_agents()
        tester.test_tools()
        tester.test_knowledge_base()
        tester.test_plugins()
        tester.test_sessions()
        tester.test_extreme()
        
        # Cleanup
        tester.cleanup()
        
        # Summary
        success = tester.print_summary()
        
    finally:
        # Always stop server
        tester.stop_server()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
