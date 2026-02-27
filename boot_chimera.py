#!/usr/bin/env python3
"""
BOOT CHIMERA REAL MULTI-AGENT SYSTEM
====================================
Full system boot with agent fleet deployment.
"""

import os
import sys
import time
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator

def main():
    print("""
+==============================================================+
|                                                              |
|     CHIMERA REAL MULTI-AGENT SYSTEM v3.0                     |
|                                                              |
|              *** NO EDEMOO - THIS IS REAL ***                |
|                                                              |
+==============================================================+
""")
    
    # Check for OpenRouter key
    api_key = os.getenv('OPENROUTER_API_KEY')
    if api_key:
        print("[OK] OpenRouter API key detected - AI features ENABLED")
        print("[OK] 40+ free models available")
    else:
        print("[WARN] No OpenRouter key - running in BASIC mode")
        print("[WARN] Set OPENROUTER_API_KEY for AI features")
    
    print("\n[BOOT] Starting orchestrator...")
    
    # Start the orchestrator
    orch = MultiAgentOrchestrator(max_agents=20)
    orch.start()
    
    print("[BOOT] Spawning initial agent fleet...")
    
    # Spawn the fleet
    agents_spawned = []
    
    # Shell agents
    agent1 = orch.spawn_agent(['shell', 'analyze'], 'ShellMaster-Alpha')
    if agent1:
        agents_spawned.append(('ShellMaster-Alpha', agent1))
        
    agent2 = orch.spawn_agent(['shell', 'read_file'], 'FileScanner-Beta')
    if agent2:
        agents_spawned.append(('FileScanner-Beta', agent2))
    
    # Code agents
    agent3 = orch.spawn_agent(['code_review', 'read_file', 'write_file'], 'CodeMaster-Gamma')
    if agent3:
        agents_spawned.append(('CodeMaster-Gamma', agent3))
        
    # Test agent
    agent4 = orch.spawn_agent(['echo', 'analyze'], 'TestBot-Delta')
    if agent4:
        agents_spawned.append(('TestBot-Delta', agent4))
    
    print(f"\n[OK] FLEET DEPLOYED: {len(agents_spawned)} agents active")
    for name, aid in agents_spawned:
        print(f"    • {name} ({aid})")
    
    # Show status
    print("\n" + "=" * 60)
    print("SYSTEM STATUS")
    print("=" * 60)
    
    stats = orch.get_stats()
    print(f"Active Agents:    {stats['active_agents']}")
    print(f"Total Spawned:    {stats['agents_spawned']}")
    print(f"Active Tasks:     {stats['active_tasks']}")
    print(f"Completed Tasks:  {stats['completed_tasks']}")
    
    print("\n" + "=" * 60)
    print("COMMANDS")
    print("=" * 60)
    print("  status       - System status")
    print("  agents       - List all agents")
    print("  shell <cmd>  - Execute shell command")
    print("  review <f>   - Review code file")
    print("  analyze <p>  - Analyze directory")
    print("  spawn <caps> - Spawn new agent")
    print("  kill <id>    - Kill agent")
    print("  exit         - Shutdown")
    print("=" * 60)
    
    # Interactive loop
    print("\n[READY] Awaiting commands...\n")
    
    try:
        while True:
            try:
                cmd = input("[chimera] > ").strip()
                
                if not cmd:
                    continue
                
                parts = cmd.split(maxsplit=1)
                action = parts[0].lower()
                arg = parts[1] if len(parts) > 1 else ""
                
                if action == 'exit':
                    break
                
                elif action == 'status':
                    stats = orch.get_stats()
                    print(f"\nAgents: {stats['active_agents']} | Tasks: {stats['active_tasks']} active, {stats['completed_tasks']} done\n")
                
                elif action == 'agents':
                    agents = orch.get_all_agents()
                    print(f"\n[{len(agents)} AGENTS]")
                    for a in agents:
                        print(f"  {a['agent_id'][:20]}... | {a['name'][:15]:15} | {a['status']}")
                    print()
                
                elif action == 'shell':
                    if arg:
                        task_id = orch.submit_task('shell', {'command': arg})
                        print(f"[TASK {task_id[:16]}...] Executing shell command...")
                        # Wait briefly for result
                        time.sleep(2)
                        # Try to get result
                        for agent in orch.agents.values():
                            result_file = agent.work_dir / "results" / f"{task_id}.json"
                            if result_file.exists():
                                result = json.loads(result_file.read_text())
                                if result.get('success'):
                                    stdout = result.get('result', {}).get('stdout', '')
                                    if stdout:
                                        print(f"[OUTPUT]\n{stdout[:500]}")
                                break
                    else:
                        print("Usage: shell <command>")
                
                elif action == 'review':
                    if arg:
                        task_id = orch.submit_task('code_review', {'file_path': arg})
                        print(f"[TASK {task_id[:16]}...] Reviewing {arg}...")
                        time.sleep(2)
                        # Show result
                        for agent in orch.agents.values():
                            result_file = agent.work_dir / "results" / f"{task_id}.json"
                            if result_file.exists():
                                result = json.loads(result_file.read_text())
                                if result.get('success'):
                                    issues = result.get('result', {}).get('issues', [])
                                    print(f"[REVIEW] {len(issues)} issues found")
                                    for issue in issues[:5]:
                                        print(f"  Line {issue.get('line')}: {issue.get('msg')[:60]}")
                                break
                    else:
                        print("Usage: review <file_path>")
                
                elif action == 'analyze':
                    path = arg or '.'
                    task_id = orch.submit_task('analyze', {'path': path})
                    print(f"[TASK {task_id[:16]}...] Analyzing {path}...")
                    time.sleep(2)
                    for agent in orch.agents.values():
                        result_file = agent.work_dir / "results" / f"{task_id}.json"
                        if result_file.exists():
                            result = json.loads(result_file.read_text())
                            if result.get('success'):
                                files = result.get('result', {}).get('files', [])
                                print(f"[ANALYSIS] {len(files)} files found")
                                for f in files[:10]:
                                    print(f"  {f}")
                            break
                
                elif action == 'spawn':
                    caps = arg.split(',') if arg else ['echo']
                    agent_id = orch.spawn_agent(caps)
                    if agent_id:
                        print(f"[SPAWNED] {agent_id}")
                    else:
                        print("[ERROR] Failed to spawn agent")
                
                elif action == 'kill':
                    if arg:
                        success = orch.kill_agent(arg)
                        print("[KILLED]" if success else "[NOT FOUND]")
                    else:
                        print("Usage: kill <agent_id>")
                
                elif action == 'help':
                    print("\nCommands: status, agents, shell <cmd>, review <f>, analyze <p>, spawn <caps>, kill <id>, exit\n")
                
                else:
                    print(f"Unknown command: {action}")
                    
            except KeyboardInterrupt:
                print("\nUse 'exit' to quit")
            except Exception as e:
                print(f"[ERROR] {e}")
    
    finally:
        print("\n[SHUTDOWN] Stopping all agents...")
        orch.stop()
        print("[SHUTDOWN] Complete. NO REFUNDS.")


if __name__ == "__main__":
    main()
