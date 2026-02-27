#!/usr/bin/env python3
"""
BOOT & TEST - Start MoldySpot and run live tests
"""
import sys
import os
import time
import subprocess
import requests
from pathlib import Path

BASE_URL = "http://localhost:7345"
API_KEY = "moldy-local-dev-key-12345"

def log(msg): 
    print(f"[BOOT] {msg}", flush=True)

def test_endpoint(method, endpoint, data=None, expected_status=200):
    """Test a single endpoint"""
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
            return False, f"Unknown method {method}"
        
        return r.status_code == expected_status, f"Status {r.status_code}"
    except Exception as e:
        return False, str(e)

def main():
    log("="*60)
    log("MOLDYSPOT BOOT & TEST")
    log("="*60)
    
    # Check if server is already running
    log("Checking if server is already running...")
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=2)
        if r.status_code == 200:
            log("Server already running!")
            server_running = True
        else:
            server_running = False
    except:
        server_running = False
    
    server_process = None
    
    if not server_running:
        log("Starting server...")
        # Start server in subprocess
        server_process = subprocess.Popen(
            [sys.executable, "start.py", "gateway"],
            cwd=os.getcwd(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait for server to start
        log("Waiting for server to start...")
        max_wait = 30
        for i in range(max_wait):
            try:
                r = requests.get(f"{BASE_URL}/health", timeout=2)
                if r.status_code == 200:
                    log(f"Server started after {i+1} seconds!")
                    server_running = True
                    break
            except:
                pass
            time.sleep(1)
        
        if not server_running:
            log("ERROR: Server failed to start!")
            if server_process:
                server_process.terminate()
            return 1
    
    # Run tests
    log("")
    log("="*60)
    log("RUNNING LIVE TESTS")
    log("="*60)
    
    tests = [
        ("GET", "/", None, "200", "Root (HTML)"),
        ("GET", "/app.js", None, "200", "JavaScript"),
        ("GET", "/health", None, "200", "Health Check"),
        ("GET", "/api/status", None, "200", "System Status"),
        ("GET", "/api/agents", None, "200", "List Agents"),
        ("POST", "/api/agents/create", {"name": "BootTest", "type": "test"}, "200", "Create Agent"),
        ("POST", "/api/tools/list_dir", {"path": "."}, "200", "List Directory"),
        ("POST", "/api/tools/read_file", {"path": "main.py", "limit": 10}, "200", "Read File"),
        ("POST", "/api/tools/write_file", {"path": "_boot_test.txt", "content": "Hello!"}, "200", "Write File"),
        ("POST", "/api/tools/shell", {"command": "echo test"}, "200", "Shell Command"),
        ("GET", "/api/kb", None, "200", "List Knowledge Bases"),
        ("POST", "/api/kb/create", {"name": "BootTestKB"}, "200", "Create KB"),
        ("GET", "/api/plugins", None, "200", "List Plugins"),
        ("GET", "/api/sessions", None, "200", "List Sessions"),
        ("POST", "/api/sessions/create", {"title": "Boot Test"}, "200", "Create Session"),
        ("GET", "/api/extreme/status", None, "200", "Extreme Status"),
    ]
    
    passed = 0
    failed = 0
    created_ids = {}
    
    for method, endpoint, data, expected, name in tests:
        success, msg = test_endpoint(method, endpoint, data, int(expected))
        status = "PASS" if success else "FAIL"
        
        if success:
            passed += 1
            log(f"[PASS] {name}")
            # Save IDs for cleanup
            if endpoint == "/api/agents/create":
                try:
                    r = requests.post(f"{BASE_URL}{endpoint}", json=data, headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}, timeout=5)
                    created_ids["agent"] = r.json().get("agent_id")
                except:
                    pass
            elif endpoint == "/api/kb/create":
                try:
                    r = requests.post(f"{BASE_URL}{endpoint}", json=data, headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}, timeout=5)
                    created_ids["kb"] = r.json().get("kb_id")
                except:
                    pass
            elif endpoint == "/api/sessions/create":
                try:
                    r = requests.post(f"{BASE_URL}{endpoint}", json=data, headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}, timeout=5)
                    created_ids["session"] = r.json().get("session_id")
                except:
                    pass
        else:
            failed += 1
            log(f"[FAIL] {name}: {msg}")
    
    # Cleanup
    log("")
    log("Cleaning up test data...")
    if "agent" in created_ids:
        test_endpoint("DELETE", f"/api/agents/{created_ids['agent']}")
    if "kb" in created_ids:
        test_endpoint("DELETE", f"/api/kb/{created_ids['kb']}")
    if "session" in created_ids:
        test_endpoint("DELETE", f"/api/sessions/{created_ids['session']}")
    
    # Remove test file
    try:
        Path("_boot_test.txt").unlink(missing_ok=True)
    except:
        pass
    
    # Summary
    log("")
    log("="*60)
    log("TEST SUMMARY")
    log("="*60)
    log(f"Passed: {passed}/{len(tests)}")
    log(f"Failed: {failed}/{len(tests)}")
    log(f"Success Rate: {passed/len(tests)*100:.1f}%")
    
    if failed == 0:
        log("")
        log("[OK] ALL TESTS PASSED!")
        log("")
        log("MoldySpot is running at:")
        log(f"  🌐 http://localhost:7345")
        log(f"  📚 API Docs: http://localhost:7345/docs")
        log("")
        log("Press Ctrl+C to stop the server")
    else:
        log("")
        log(f"[!] {failed} tests failed")
    
    # Keep server running if we started it
    if server_process:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            log("")
            log("Shutting down server...")
            server_process.terminate()
            server_process.wait(timeout=5)
            log("Server stopped.")
    
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
