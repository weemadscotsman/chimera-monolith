#!/usr/bin/env python3
"""LIVE TEST - Test against running server"""
import requests
import json
import sys

BASE = "http://localhost:7350"
API_KEY = "live-test-key-123"
HEADERS = {"Authorization": f"Bearer {API_KEY}"}

results = {"pass": 0, "fail": 0}

def test(name, method, endpoint, data=None, check_fn=None):
    url = f"{BASE}{endpoint}"
    try:
        if method == "GET":
            r = requests.get(url, headers=HEADERS, timeout=10)
        else:
            r = requests.post(url, json=data, headers=HEADERS, timeout=10)
        
        if check_fn:
            ok = check_fn(r)
        else:
            ok = r.status_code == 200
        
        status = "PASS" if ok else "FAIL"
        results["pass" if ok else "fail"] += 1
        print(f"[{status}] {name}: {r.status_code}")
        return r
    except Exception as e:
        print(f"[FAIL] {name}: {e}")
        results["fail"] += 1
        return None

print("="*60)
print("LIVE SERVER TEST - http://localhost:7350")
print("="*60)

# 1. Health
test("Health", "GET", "/health", check_fn=lambda r: r.json().get("status") == "healthy")

# 2. Static files
test("Static index", "GET", "/", check_fn=lambda r: "html" in r.headers.get("content-type", ""))
test("Static app.js", "GET", "/app.js", check_fn=lambda r: "javascript" in r.headers.get("content-type", ""))

# 3. Agents
r = test("Agent create", "POST", "/api/agents/create", {"name": "LiveAgent", "type": "code"})
agent_id = r.json().get("agent_id") if r else None
test("Agent list", "GET", "/api/agents", check_fn=lambda r: len(r.json().get("agents", [])) > 0)
if agent_id:
    test("Agent run", "POST", f"/api/agents/{agent_id}/run", {"task": "test"})
    test("Agent chat", "POST", f"/api/agents/{agent_id}/chat", {"message": "hi"})

# 4. Sessions
r = test("Session create", "POST", "/api/sessions/create", {"title": "LiveTest"})
session_id = r.json().get("session_id") if r else None
test("Session list", "GET", "/api/sessions")
if session_id:
    test("Session get", "GET", f"/api/sessions/{session_id}")
    test("Session message", "POST", f"/api/sessions/{session_id}/message", {"role": "user", "content": "test"})

# 5. Files
test("File list", "POST", "/api/tools/list_dir", {"path": "."}, lambda r: "items" in r.json())
test("File read", "POST", "/api/tools/read_file", {"path": "main.py", "limit": 10}, lambda r: "content" in r.json())
test("File write", "POST", "/api/tools/write_file", {"path": "_test.txt", "content": "hello"})
test("File search", "POST", "/api/tools/search_files", {"pattern": "def", "path": ".", "file_pattern": "*.py"})

# 6. Shell
test("Shell echo", "POST", "/api/tools/shell", {"command": "echo test"}, lambda r: "test" in r.json().get("stdout", ""))
test("Shell blocked", "POST", "/api/tools/shell", {"command": "rm -rf /"}, lambda r: r.status_code == 403)

# 7. Knowledge Base
r = test("KB create", "POST", "/api/kb/create", {"name": "LiveKB"})
kb_id = r.json().get("kb_id") if r else None
test("KB list", "GET", "/api/kb")
if kb_id:
    with open("_kb_test.txt", "w") as f:
        f.write("MoldySpot is an AI platform.")
    test("KB ingest", "POST", f"/api/kb/{kb_id}/ingest", {"sources": ["_kb_test.txt"]})
    test("KB query", "POST", f"/api/kb/{kb_id}/query", {"query": "AI", "top_k": 3})
    import os
    os.remove("_kb_test.txt")

# 8. Plugins
test("Plugins list", "GET", "/api/plugins")

# 9. Extreme
test("Extreme status", "GET", "/api/extreme/status", check_fn=lambda r: r.json().get("enabled") == True)
test("Extreme processes", "GET", "/api/extreme/processes", check_fn=lambda r: len(r.json().get("processes", [])) > 0)
test("Extreme system", "GET", "/api/extreme/system")

# 10. Status
test("API Status", "GET", "/api/status")

# Cleanup
import os
if os.path.exists("_test.txt"):
    os.remove("_test.txt")

print()
print("="*60)
print(f"RESULTS: {results['pass']} PASS, {results['fail']} FAIL")
print("="*60)
if results['fail'] == 0:
    print("SERVER FULLY OPERATIONAL - ZERO BLOCKERS")
else:
    print(f"{results['fail']} TESTS FAILED")
print("="*60)

sys.exit(0 if results['fail'] == 0 else 1)
