#!/usr/bin/env python3
"""
Live UI Test - Starts server and tests endpoints
"""
import sys
import os
import time
import json
import threading
import requests

# Set env vars before importing
os.environ['MOLDYSPOT_API_KEY'] = 'test-key-123'
os.environ['OPENROUTER_API_KEY'] = 'test-key'

sys.path.insert(0, '.')

from gateway.main import app
import uvicorn

BASE_URL = "http://127.0.0.1:7346"  # Use different port to avoid conflicts
API_KEY = "test-key-123"

def start_server():
    """Start the uvicorn server in a thread"""
    import asyncio
    from uvicorn import Config, Server
    
    config = Config(app, host="127.0.0.1", port=7346, log_level="warning")
    server = Server(config)
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(server.serve())

def test_endpoint(method, endpoint, data=None, headers=None):
    """Test a single endpoint"""
    url = f"{BASE_URL}{endpoint}"
    default_headers = {"Authorization": f"Bearer {API_KEY}"}
    if headers:
        default_headers.update(headers)
    
    try:
        if method == "GET":
            r = requests.get(url, headers=default_headers, timeout=5)
        elif method == "POST":
            default_headers["Content-Type"] = "application/json"
            r = requests.post(url, json=data, headers=default_headers, timeout=5)
        elif method == "DELETE":
            r = requests.delete(url, headers=default_headers, timeout=5)
        else:
            return False, f"Unknown method {method}"
        
        return r.status_code == 200, f"Status {r.status_code}"
    except Exception as e:
        return False, str(e)

def main():
    print("="*60)
    print("MOLDYSPOT UI LIVE TEST")
    print("="*60)
    
    # Start server in background thread
    print("\n[1] Starting server...")
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()
    
    # Wait for server
    print("[2] Waiting for server to start (3s)...")
    time.sleep(3)
    
    # Test connectivity
    print("\n[3] Testing endpoints...")
    results = []
    
    tests = [
        ("GET", "/", None, "Root (index.html)"),
        ("GET", "/app.js", None, "JavaScript file"),
        ("GET", "/health", None, "Health check"),
        ("GET", "/api/status", None, "System status"),
        ("GET", "/api/agents", None, "List agents"),
        ("POST", "/api/agents/create", {"name": "Test", "type": "test"}, "Create agent"),
        ("POST", "/api/tools/list_dir", {"path": "."}, "List directory"),
        ("POST", "/api/tools/read_file", {"path": "main.py", "limit": 10}, "Read file"),
        ("GET", "/api/kb", None, "List KBs"),
        ("POST", "/api/kb/create", {"name": "TestKB"}, "Create KB"),
        ("GET", "/api/plugins", None, "List plugins"),
        ("GET", "/api/sessions", None, "List sessions"),
        ("POST", "/api/sessions/create", {"title": "Test"}, "Create session"),
        ("GET", "/api/extreme/status", None, "Extreme status"),
    ]
    
    for method, endpoint, data, name in tests:
        success, msg = test_endpoint(method, endpoint, data)
        status = "PASS" if success else "FAIL"
        results.append((status, name, msg))
        print(f"  [{status}] {name}: {msg}")
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    passed = sum(1 for r in results if r[0] == "PASS")
    failed = sum(1 for r in results if r[0] == "FAIL")
    
    print(f"Passed: {passed}/{len(results)}")
    print(f"Failed: {failed}/{len(results)}")
    
    if failed == 0:
        print("\n[OK] ALL UI ENDPOINTS WORKING!")
    else:
        print(f"\n[X] {failed} ENDPOINTS FAILED")
    
    print("\n[4] Server will shut down on exit")
    return failed == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
