#!/usr/bin/env python3
"""
MOLDYSPOT UI COMPREHENSIVE TEST
Tests all UI functionality with data validation
"""
import sys
import os
import time
import json
import threading
import requests
from pathlib import Path

# Set env vars before importing
os.environ['MOLDYSPOT_API_KEY'] = 'test-key-123'
os.environ['OPENROUTER_API_KEY'] = 'test-key'

sys.path.insert(0, '.')

from gateway.main import app
import uvicorn

BASE_URL = "http://127.0.0.1:7347"  # Different port
API_KEY = "test-key-123"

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

def start_server():
    """Start the uvicorn server"""
    import asyncio
    from uvicorn import Config, Server
    
    config = Config(app, host="127.0.0.1", port=7347, log_level="warning")
    server = Server(config)
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(server.serve())

def api_call(method, endpoint, data=None):
    """Make an API call"""
    url = f"{BASE_URL}{endpoint}"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    
    try:
        if method == "GET":
            r = requests.get(url, headers=headers, timeout=5)
        elif method == "POST":
            headers["Content-Type"] = "application/json"
            r = requests.post(url, json=data, headers=headers, timeout=5)
        elif method == "DELETE":
            r = requests.delete(url, headers=headers, timeout=5)
        else:
            return None, f"Unknown method {method}"
        
        if r.status_code == 200:
            return r.json() if r.text else {}, None
        else:
            return None, f"HTTP {r.status_code}"
    except Exception as e:
        return None, str(e)

def main():
    print("""
**************************************************************
*        MOLDYSPOT UI COMPREHENSIVE FUNCTIONALITY TEST       *
**************************************************************
""")
    
    results = {"pass": 0, "fail": 0, "warn": 0}
    created_ids = {"agent": None, "kb": None, "session": None}
    
    # Start server
    log_section("STARTING SERVER")
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()
    time.sleep(3)
    log_info("Server started")
    
    # ==================== STATIC FILES ====================
    log_section("TESTING STATIC FILES")
    
    # Test root serves HTML (not JSON)
    try:
        url = f"{BASE_URL}/"
        r = requests.get(url, timeout=5)
        if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
            log_pass("GET / - Returns HTML")
            results["pass"] += 1
        else:
            log_fail(f"GET / - Wrong content type: {r.headers.get('content-type')}")
            results["fail"] += 1
    except Exception as e:
        log_fail(f"GET / - {e}")
        results["fail"] += 1
    
    # Test app.js
    url = f"{BASE_URL}/app.js"
    r = requests.get(url, timeout=5)
    if r.status_code == 200 and "MoldySpot" in r.text:
        log_pass("GET /app.js - Returns JavaScript with MoldySpot")
        results["pass"] += 1
    else:
        log_fail("GET /app.js - Invalid content")
        results["fail"] += 1
    
    # ==================== HEALTH & STATUS ====================
    log_section("TESTING HEALTH & STATUS")
    
    data, err = api_call("GET", "/health")
    if err:
        log_fail(f"GET /health - {err}")
        results["fail"] += 1
    else:
        if data.get("status") == "healthy":
            log_pass(f"GET /health - Status: {data.get('status')}, Version: {data.get('version')}")
            results["pass"] += 1
        else:
            log_fail("GET /health - Invalid status")
            results["fail"] += 1
    
    data, err = api_call("GET", "/api/status")
    if err:
        log_fail(f"GET /api/status - {err}")
        results["fail"] += 1
    else:
        if "system" in data:
            log_pass("GET /api/status - Returns system info")
            results["pass"] += 1
        else:
            log_fail("GET /api/status - Invalid response")
            results["fail"] += 1
    
    # ==================== AGENTS ====================
    log_section("TESTING AGENTS")
    
    # List agents (should be empty initially)
    data, err = api_call("GET", "/api/agents")
    if err:
        log_fail(f"GET /api/agents - {err}")
        results["fail"] += 1
    else:
        agents = data.get("agents", [])
        log_pass(f"GET /api/agents - Found {len(agents)} agents")
        results["pass"] += 1
    
    # Create agent
    data, err = api_call("POST", "/api/agents/create", {
        "name": "TestAgent",
        "type": "assistant",
        "system_prompt": "You are a test agent"
    })
    if err:
        log_fail(f"POST /api/agents/create - {err}")
        results["fail"] += 1
    else:
        created_ids["agent"] = data.get("agent_id")
        log_pass(f"POST /api/agents/create - Created: {created_ids['agent'][:20]}...")
        results["pass"] += 1
    
    # List agents again (should have 1)
    data, err = api_call("GET", "/api/agents")
    if err:
        log_fail(f"GET /api/agents (after create) - {err}")
        results["fail"] += 1
    else:
        agents = data.get("agents", [])
        if len(agents) == 1:
            log_pass(f"GET /api/agents - Now has {len(agents)} agent")
            results["pass"] += 1
        else:
            log_fail(f"GET /api/agents - Expected 1 agent, got {len(agents)}")
            results["fail"] += 1
    
    # Run agent task
    if created_ids["agent"]:
        data, err = api_call("POST", f"/api/agents/{created_ids['agent']}/run", {
            "task": "Say hello"
        })
        if err:
            log_warn(f"POST /api/agents/run - {err} (may need API keys)")
            results["warn"] += 1
        else:
            log_pass("POST /api/agents/run - Task executed")
            results["pass"] += 1
    
    # ==================== TOOLS ====================
    log_section("TESTING TOOLS")
    
    # List directory
    data, err = api_call("POST", "/api/tools/list_dir", {"path": "."})
    if err:
        log_fail(f"POST /api/tools/list_dir - {err}")
        results["fail"] += 1
    else:
        items = data.get("items", [])
        if len(items) > 0:
            log_pass(f"POST /api/tools/list_dir - Found {len(items)} items")
            results["pass"] += 1
        else:
            log_fail("POST /api/tools/list_dir - No items found")
            results["fail"] += 1
    
    # Read file
    data, err = api_call("POST", "/api/tools/read_file", {"path": "main.py", "limit": 5})
    if err:
        log_fail(f"POST /api/tools/read_file - {err}")
        results["fail"] += 1
    else:
        content = data.get("content", "")
        if "python" in content.lower() or "def " in content or "import" in content:
            log_pass("POST /api/tools/read_file - Read main.py successfully")
            results["pass"] += 1
        else:
            log_fail("POST /api/tools/read_file - Invalid content")
            results["fail"] += 1
    
    # Write file
    test_content = "Hello from UI test at " + str(time.time())
    data, err = api_call("POST", "/api/tools/write_file", {
        "path": "_ui_test.txt",
        "content": test_content
    })
    if err:
        log_fail(f"POST /api/tools/write_file - {err}")
        results["fail"] += 1
    else:
        log_pass("POST /api/tools/write_file - File written")
        results["pass"] += 1
        
        # Verify write
        data, err = api_call("POST", "/api/tools/read_file", {"path": "_ui_test.txt"})
        if err:
            log_fail(f"Verify write - {err}")
            results["fail"] += 1
        else:
            if data.get("content") == test_content:
                log_pass("POST /api/tools/read_file - Verified written content")
                results["pass"] += 1
            else:
                log_fail("Verify write - Content mismatch")
                results["fail"] += 1
        
        # Cleanup
        Path("_ui_test.txt").unlink(missing_ok=True)
    
    # Shell command
    data, err = api_call("POST", "/api/tools/shell", {"command": "echo MoldySpotWorks"})
    if err:
        log_fail(f"POST /api/tools/shell - {err}")
        results["fail"] += 1
    else:
        stdout = data.get("stdout", "")
        if "MoldySpotWorks" in stdout:
            log_pass("POST /api/tools/shell - Echo command works")
            results["pass"] += 1
        else:
            log_fail("POST /api/tools/shell - Unexpected output")
            results["fail"] += 1
    
    # Search files
    data, err = api_call("POST", "/api/tools/search_files", {
        "pattern": "def ",
        "path": ".",
        "file_pattern": "*.py"
    })
    if err:
        log_fail(f"POST /api/tools/search_files - {err}")
        results["fail"] += 1
    else:
        matches = data.get("matches", [])
        if len(matches) > 0:
            log_pass(f"POST /api/tools/search_files - Found {len(matches)} matches")
            results["pass"] += 1
        else:
            log_warn("POST /api/tools/search_files - No matches found")
            results["warn"] += 1
    
    # ==================== KNOWLEDGE BASE ====================
    log_section("TESTING KNOWLEDGE BASE")
    
    data, err = api_call("GET", "/api/kb")
    if err:
        log_fail(f"GET /api/kb - {err}")
        results["fail"] += 1
    else:
        kbs = data.get("knowledge_bases", [])
        log_pass(f"GET /api/kb - Found {len(kbs)} KBs")
        results["pass"] += 1
    
    data, err = api_call("POST", "/api/kb/create", {
        "name": "TestKB",
        "description": "Test knowledge base"
    })
    if err:
        log_fail(f"POST /api/kb/create - {err}")
        results["fail"] += 1
    else:
        created_ids["kb"] = data.get("kb_id")
        log_pass(f"POST /api/kb/create - Created: {created_ids['kb']}")
        results["pass"] += 1
    
    # ==================== SESSIONS ====================
    log_section("TESTING SESSIONS")
    
    data, err = api_call("GET", "/api/sessions")
    if err:
        log_fail(f"GET /api/sessions - {err}")
        results["fail"] += 1
    else:
        sessions = data.get("sessions", [])
        log_pass(f"GET /api/sessions - Found {len(sessions)} sessions")
        results["pass"] += 1
    
    data, err = api_call("POST", "/api/sessions/create", {
        "title": "Test Session"
    })
    if err:
        log_fail(f"POST /api/sessions/create - {err}")
        results["fail"] += 1
    else:
        created_ids["session"] = data.get("session_id")
        log_pass(f"POST /api/sessions/create - Created: {created_ids['session'][:20]}...")
        results["pass"] += 1
    
    # Add message to session
    if created_ids["session"]:
        data, err = api_call("POST", f"/api/sessions/{created_ids['session']}/message", {
            "role": "user",
            "content": "Test message"
        })
        if err:
            log_fail(f"POST /api/sessions/message - {err}")
            results["fail"] += 1
        else:
            log_pass("POST /api/sessions/message - Message added")
            results["pass"] += 1
        
        # Get session
        data, err = api_call("GET", f"/api/sessions/{created_ids['session']}")
        if err:
            log_fail(f"GET /api/sessions/{{id}} - {err}")
            results["fail"] += 1
        else:
            msgs = data.get("messages", [])
            if len(msgs) > 0:
                log_pass(f"GET /api/sessions/{{id}} - Has {len(msgs)} messages")
                results["pass"] += 1
            else:
                log_fail("GET /api/sessions/{id} - No messages found")
                results["fail"] += 1
    
    # ==================== PLUGINS ====================
    log_section("TESTING PLUGINS")
    
    data, err = api_call("GET", "/api/plugins")
    if err:
        log_fail(f"GET /api/plugins - {err}")
        results["fail"] += 1
    else:
        plugins = data.get("plugins", [])
        log_pass(f"GET /api/plugins - Found {len(plugins)} plugins")
        results["pass"] += 1
    
    # ==================== EXTREME ====================
    log_section("TESTING EXTREME CAPABILITIES")
    
    data, err = api_call("GET", "/api/extreme/status")
    if err:
        log_fail(f"GET /api/extreme/status - {err}")
        results["fail"] += 1
    else:
        enabled = data.get("enabled", False)
        log_pass(f"GET /api/extreme/status - Enabled: {enabled}")
        results["pass"] += 1
    
    # ==================== CLEANUP ====================
    log_section("CLEANUP")
    
    if created_ids["agent"]:
        _, err = api_call("DELETE", f"/api/agents/{created_ids['agent']}")
        if not err:
            log_info(f"Deleted agent {created_ids['agent'][:15]}...")
    
    if created_ids["kb"]:
        _, err = api_call("DELETE", f"/api/kb/{created_ids['kb']}")
        if not err:
            log_info(f"Deleted KB {created_ids['kb']}")
    
    if created_ids["session"]:
        _, err = api_call("DELETE", f"/api/sessions/{created_ids['session']}")
        if not err:
            log_info(f"Deleted session {created_ids['session'][:15]}...")
    
    # ==================== SUMMARY ====================
    log_section("FINAL SUMMARY")
    
    total = sum(results.values())
    pass_rate = (results["pass"] / total * 100) if total > 0 else 0
    
    print(f"\nResults:")
    print(f"  Passed:   {results['pass']}")
    print(f"  Failed:   {results['fail']}")
    print(f"  Warnings: {results['warn']}")
    print(f"  Total:    {total}")
    print(f"\nPass Rate: {pass_rate:.1f}%")
    
    if results["fail"] == 0:
        print(f"\n{Colors.GREEN}[OK] ALL UI FUNCTIONALITY WORKING!{Colors.END}")
    elif results["fail"] <= 2:
        print(f"\n{Colors.YELLOW}[!] UI MOSTLY WORKING ({results['fail']} minor issues){Colors.END}")
    else:
        print(f"\n{Colors.RED}[X] UI HAS ISSUES - {results['fail']} tests failed{Colors.END}")
    
    return results["fail"] == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
