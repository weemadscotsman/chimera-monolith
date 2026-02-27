#!/usr/bin/env python3
"""
CHIMERA REAL MULTI-AGENT SYSTEM - Main Entry Point
==================================================
No edemoo. This is the real thing.

Usage:
    python -m chimera_real_agents                    # Interactive mode
    python -m chimera_real_agents --api              # Start API server
    python -m chimera_real_agents --task "shell:ls"  # Run single task
    python -m chimera_real_agents --status           # Show status
"""

import os
import sys
import json
import asyncio
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from .core.orchestrator import MultiAgentOrchestrator
from .core.worker_agent import AgentWorker, AgentConfig
from .mesh.message_bus import AgentMesh


BANNER = r"""
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║     CHIMERA REAL MULTI-AGENT SYSTEM v3.0                         ║
║                                                                  ║
║              *** NO EDEMOO - THIS IS REAL ***                    ║
║                                                                  ║
║     Real agents. Real processes. Real work.                      ║
║                                                                  ║
║     "Either outcome is acceptable. NO REFUNDS."                  ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
"""


class ChimeraRealCLI:
    """Interactive CLI for the real multi-agent system"""
    
    def __init__(self):
        self.orchestrator: MultiAgentOrchestrator = None
    
    async def start(self):
        """Start the CLI"""
        print(BANNER)
        
        # Start orchestrator
        self.orchestrator = MultiAgentOrchestrator(max_agents=10)
        self.orchestrator.start()
        
        # Spawn initial fleet
        print("\n[INIT] Spawning initial agent fleet...")
        self.orchestrator.spawn_agent(["shell", "analyze"], "ShellMaster")
        self.orchestrator.spawn_agent(["code_review", "write_file", "read_file"], "CodeMaster")
        self.orchestrator.spawn_agent(["echo"], "TestBot")
        
        print("\n[COMMANDS]")
        print("  status        - Show system status")
        print("  agents        - List all agents")
        print("  spawn <caps>  - Spawn new agent (e.g., spawn shell,analyze)")
        print("  kill <id>     - Kill an agent")
        print("  task <type>   - Submit task (e.g., task echo)")
        print("  shell <cmd>   - Run shell command via agent")
        print("  review <file> - Review a file")
        print("  exit          - Shutdown")
        print()
        
        await self.interactive_loop()
    
    async def interactive_loop(self):
        """Main interactive loop"""
        while True:
            try:
                cmd = input("[chimera-real] > ").strip()
                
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
                
                elif action == 'spawn':
                    caps = arg.split(',') if arg else ['echo']
                    agent_id = self.orchestrator.spawn_agent(caps)
                    if agent_id:
                        print(f"Spawned: {agent_id}")
                    else:
                        print("Failed to spawn agent")
                
                elif action == 'kill':
                    if arg:
                        success = self.orchestrator.kill_agent(arg)
                        print("Killed" if success else "Not found")
                    else:
                        print("Usage: kill <agent_id>")
                
                elif action == 'task':
                    await self.submit_task(arg)
                
                elif action == 'shell':
                    if arg:
                        task_id = self.orchestrator.submit_task(
                            'shell', {'command': arg}
                        )
                        print(f"Task {task_id} submitted")
                        await self.wait_for_result(task_id)
                    else:
                        print("Usage: shell <command>")
                
                elif action == 'review':
                    if arg:
                        task_id = self.orchestrator.submit_task(
                            'code_review', {'file_path': arg}
                        )
                        print(f"Task {task_id} submitted")
                        await self.wait_for_result(task_id)
                    else:
                        print("Usage: review <file_path>")
                
                elif action == 'analyze':
                    task_id = self.orchestrator.submit_task(
                        'analyze', {'path': arg or '.'}
                    )
                    print(f"Task {task_id} submitted")
                    await self.wait_for_result(task_id)
                
                else:
                    print(f"Unknown command: {action}")
                    
            except KeyboardInterrupt:
                print("\nUse 'exit' to quit")
            except Exception as e:
                print(f"Error: {e}")
        
        await self.shutdown()
    
    def show_status(self):
        """Show system status"""
        stats = self.orchestrator.get_stats()
        print("\n[System Status]")
        print(f"  Agents: {stats['active_agents']} active")
        print(f"  Tasks: {stats['active_tasks']} active, {stats['completed_tasks']} completed")
        print(f"  Total spawned: {stats['agents_spawned']}")
        print(f"  Total killed: {stats['agents_killed']}")
    
    def list_agents(self):
        """List all agents"""
        agents = self.orchestrator.get_all_agents()
        print(f"\n[Agents: {len(agents)}]")
        for a in agents:
            print(f"  {a['agent_id']}: {a['name']} [{a['status']}] {a['capabilities']}")
    
    async def submit_task(self, arg: str):
        """Submit a task"""
        if not arg:
            print("Usage: task <type> [payload_json]")
            return
        
        parts = arg.split(maxsplit=1)
        task_type = parts[0]
        payload = json.loads(parts[1]) if len(parts) > 1 else {}
        
        task_id = self.orchestrator.submit_task(task_type, payload)
        print(f"Task {task_id} submitted")
        await self.wait_for_result(task_id)
    
    async def wait_for_result(self, task_id: str, timeout: int = 30):
        """Wait for task result"""
        print("Waiting for result...", end='', flush=True)
        
        for _ in range(timeout * 2):
            status = self.orchestrator.get_task_status(task_id)
            if status and status['status'] == 'completed':
                print(" done!")
                
                # Find result
                for agent in self.orchestrator.agents.values():
                    result_file = agent.work_dir / "results" / f"{task_id}.json"
                    if result_file.exists():
                        result = json.loads(result_file.read_text())
                        print(f"\n[Result]")
                        print(json.dumps(result, indent=2)[:2000])
                        return
                return
            
            print(".", end='', flush=True)
            await asyncio.sleep(0.5)
        
        print(" timeout")
    
    async def shutdown(self):
        """Shutdown the system"""
        print("\n[SHUTDOWN] Stopping all agents...")
        if self.orchestrator:
            self.orchestrator.stop()
        print("[SHUTDOWN] Complete")


def main():
    parser = argparse.ArgumentParser(description='Chimera Real Multi-Agent System')
    parser.add_argument('--api', action='store_true', help='Start API server')
    parser.add_argument('--task', help='Run single task (format: type:payload)')
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--port', type=int, default=9001, help='API port')
    
    args = parser.parse_args()
    
    if args.api:
        # Start API server
        from .api.server import app
        import uvicorn
        print(BANNER)
        uvicorn.run(app, host="0.0.0.0", port=args.port)
    
    elif args.task:
        # Run single task
        orch = MultiAgentOrchestrator()
        orch.start()
        
        parts = args.task.split(':', 1)
        task_type = parts[0]
        payload = json.loads(parts[1]) if len(parts) > 1 else {}
        
        task_id = orch.submit_task(task_type, payload)
        print(f"Task {task_id} submitted")
        
        # Wait for result
        import time
        for _ in range(60):
            status = orch.get_task_status(task_id)
            if status and status['status'] == 'completed':
                print("Completed!")
                break
            time.sleep(0.5)
        
        orch.stop()
    
    elif args.status:
        # Quick status
        orch = MultiAgentOrchestrator()
        print(json.dumps(orch.get_stats(), indent=2))
    
    else:
        # Interactive mode
        cli = ChimeraRealCLI()
        asyncio.run(cli.start())


if __name__ == "__main__":
    main()
