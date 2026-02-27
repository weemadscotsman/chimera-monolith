#!/usr/bin/env python3
"""
CHIMERA LIVE CLI - Interactive Multi-Agent Console
==================================================
Real-time interaction with the multi-agent system.

This is your command center for the real multi-agent system.
"""

import os
import sys
import time
import json
import requests
from pathlib import Path

API_BASE = "http://localhost:8080"

class ChimeraCLI:
    def __init__(self):
        self.check_connection()
    
    def check_connection(self):
        try:
            resp = requests.get(f"{API_BASE}/api/status", timeout=3)
            if resp.status_code == 200:
                data = resp.json()
                print(f"""
+==============================================================+
|  CHIMERA REAL MULTI-AGENT SYSTEM v3.0 - LIVE                 |
+==============================================================+
|  Status: OPERATIONAL                                         |
|  Agents: {data['agents']['active']} active                                                    |
|  Tasks:  {data['tasks']['active']} active, {data['tasks']['completed']} completed                                       |
+==============================================================+
""")
                return True
        except:
            pass
        
        print("""
+==============================================================+
|  ERROR: Cannot connect to Chimera server                     |
|                                                              |
|  Make sure the server is running:                            |
|  python BOOT_CHIMERA_UI.py                                   |
+==============================================================+
""")
        return False
    
    def run(self):
        if not self.check_connection():
            return
        
        print("Commands:")
        print("  status           - System status")
        print("  agents           - List all agents")
        print("  shell <cmd>      - Execute shell command")
        print("  review <file>    - Review code file")
        print("  analyze [path]   - Analyze directory")
        print("  spawn <caps>     - Spawn new agent (e.g., shell,analyze)")
        print("  kill <id>        - Kill agent")
        print("  tasks            - List tasks")
        print("  result <id>      - Get task result")
        print("  exit             - Quit")
        print()
        
        while True:
            try:
                cmd = input("[chimera-live] > ").strip()
                if not cmd:
                    continue
                
                parts = cmd.split(maxsplit=1)
                action = parts[0].lower()
                arg = parts[1] if len(parts) > 1 else ""
                
                if action == 'exit':
                    break
                elif action == 'status':
                    self.show_status()
                elif action == 'agents':
                    self.list_agents()
                elif action == 'shell':
                    self.run_shell(arg)
                elif action == 'review':
                    self.review_code(arg)
                elif action == 'analyze':
                    self.analyze(arg or '.')
                elif action == 'spawn':
                    self.spawn_agent(arg)
                elif action == 'kill':
                    self.kill_agent(arg)
                elif action == 'tasks':
                    self.list_tasks()
                elif action == 'result':
                    self.get_result(arg)
                else:
                    print(f"Unknown command: {action}")
                    
            except KeyboardInterrupt:
                print("\nUse 'exit' to quit")
            except Exception as e:
                print(f"Error: {e}")
        
        print("\nGoodbye. NO REFUNDS.")
    
    def show_status(self):
        try:
            resp = requests.get(f"{API_BASE}/api/status", timeout=5)
            data = resp.json()
            print(f"\nStatus: {data['status']}")
            print(f"Agents: {data['agents']['active']} active")
            print(f"Tasks:  {data['tasks']['active']} active, {data['tasks']['completed']} completed")
            print(f"Time:   {data['timestamp']}\n")
        except Exception as e:
            print(f"Error: {e}")
    
    def list_agents(self):
        try:
            resp = requests.get(f"{API_BASE}/api/agents", timeout=5)
            data = resp.json()
            print(f"\n[AGENTS]")
            for a in data['agents']:
                print(f"  {a['agent_id'][:25]:25} | {a['name'][:15]:15} | {a['status']}")
            print()
        except Exception as e:
            print(f"Error: {e}")
    
    def run_shell(self, command):
        if not command:
            print("Usage: shell <command>")
            return
        try:
            resp = requests.post(f"{API_BASE}/api/command", json={"command": f"shell {command}"}, timeout=10)
            data = resp.json()
            if data.get('success'):
                print(f"[TASK {data.get('task_id', 'unknown')[:16]}...] Submitted")
                time.sleep(2)
                self.get_result(data.get('task_id'))
            else:
                print(f"Error: {data.get('message')}")
        except Exception as e:
            print(f"Error: {e}")
    
    def review_code(self, file_path):
        if not file_path:
            print("Usage: review <file_path>")
            return
        try:
            resp = requests.post(f"{API_BASE}/api/command", json={"command": f"review {file_path}"}, timeout=10)
            data = resp.json()
            if data.get('success'):
                print(f"[REVIEW TASK {data.get('task_id', 'unknown')[:16]}...] Submitted")
                time.sleep(2)
                self.get_result(data.get('task_id'))
            else:
                print(f"Error: {data.get('message')}")
        except Exception as e:
            print(f"Error: {e}")
    
    def analyze(self, path):
        try:
            resp = requests.post(f"{API_BASE}/api/command", json={"command": f"analyze {path}"}, timeout=10)
            data = resp.json()
            if data.get('success'):
                print(f"[ANALYZE TASK {data.get('task_id', 'unknown')[:16]}...] Submitted")
                time.sleep(2)
                self.get_result(data.get('task_id'))
            else:
                print(f"Error: {data.get('message')}")
        except Exception as e:
            print(f"Error: {e}")
    
    def spawn_agent(self, capabilities):
        if not capabilities:
            print("Usage: spawn <cap1,cap2,...>")
            return
        try:
            caps = capabilities.split(',')
            resp = requests.post(f"{API_BASE}/api/agents/spawn", json={"capabilities": caps}, timeout=10)
            data = resp.json()
            if data.get('success'):
                print(f"Spawned: {data.get('agent_id')}")
            else:
                print(f"Error: {data.get('message')}")
        except Exception as e:
            print(f"Error: {e}")
    
    def kill_agent(self, agent_id):
        if not agent_id:
            print("Usage: kill <agent_id>")
            return
        try:
            resp = requests.delete(f"{API_BASE}/api/agents/{agent_id}", timeout=10)
            if resp.status_code == 200:
                print(f"Agent {agent_id} killed")
            else:
                print(f"Error: {resp.json().get('detail', 'Unknown')}")
        except Exception as e:
            print(f"Error: {e}")
    
    def list_tasks(self):
        try:
            resp = requests.get(f"{API_BASE}/api/tasks", timeout=5)
            data = resp.json()
            print(f"\n[TASKS]")
            print(f"Active: {len(data.get('active', []))}")
            for t in data.get('active', []):
                print(f"  {t.get('id', 'unknown')[:25]:25} | {t.get('type', 'unknown'):12} | {t.get('status', 'unknown')}")
            print(f"Completed: {data.get('completed_count', 0)}\n")
        except Exception as e:
            print(f"Error: {e}")
    
    def get_result(self, task_id):
        if not task_id:
            print("Usage: result <task_id>")
            return
        try:
            resp = requests.get(f"{API_BASE}/api/tasks/{task_id}/result", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                result = data.get('result', {})
                print(f"\n[RESULT]")
                if 'stdout' in result:
                    print(result['stdout'][:500])
                elif 'echo' in result:
                    print(f"Echo: {result['echo']}")
                elif 'files_found' in result:
                    print(f"Files found: {result['files_found']}")
                    for f in result.get('files', [])[:10]:
                        print(f"  {f}")
                elif 'issues' in result:
                    print(f"Issues: {len(result['issues'])}")
                else:
                    print(json.dumps(result, indent=2)[:500])
                print()
            else:
                print(f"Result not ready or not found")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    cli = ChimeraCLI()
    cli.run()
