#!/usr/bin/env python3
"""
CHIMERA REAL MULTI-AGENT LAUNCHER
=================================
Launch the system with OpenRouter integration.

Usage:
    python -m chimera_real_agents.launcher --api-key YOUR_KEY
    python -m chimera_real_agents.launcher --api-key YOUR_KEY --interactive
    python -m chimera_real_agents.launcher --api-key YOUR_KEY --api
"""

import os
import sys
import json
import asyncio
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from chimera_real_agents.core.orchestrator import MultiAgentOrchestrator
from chimera_real_agents.mesh.message_bus import AgentMesh


BANNER = r"""
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║     CHIMERA REAL MULTI-AGENT + OPENROUTER                        ║
║                                                                  ║
║     40+ Free Models via OpenRouter                               ║
║     Google Gemini, DeepSeek, Llama, Qwen, Mistral, Phi, etc.    ║
║                                                                  ║
║     "Either outcome is acceptable. NO REFUNDS."                  ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
"""


class ChimeraLauncher:
    """Launcher for AI-enabled multi-agent system"""
    
    def __init__(self, api_key: str, max_agents: int = 10):
        self.api_key = api_key
        self.max_agents = max_agents
        self.orchestrator: MultiAgentOrchestrator = None
        
        # Set API key for spawned processes
        os.environ['OPENROUTER_API_KEY'] = api_key
    
    async def start_interactive(self):
        """Start interactive mode"""
        print(BANNER)
        print(f"\n[CONFIG] Max agents: {self.max_agents}")
        print(f"[CONFIG] OpenRouter: Connected (40+ models available)")
        
        # Start orchestrator
        self.orchestrator = MultiAgentOrchestrator(
            max_agents=self.max_agents,
            work_dir="./chimera_real_agents/work"
        )
        self.orchestrator.start()
        
        # Spawn AI-enabled agents
        print("\n[INIT] Spawning AI-enabled agent fleet...")
        
        agents = [
            (['shell', 'analyze', 'ai_think'], 'ShellAI'),
            (['code_review', 'ai_review', 'read_file', 'write_file', 'ai_code'], 'CodeAI'),
            (['echo', 'analyze', 'ai_think'], 'AnalyzerAI'),
        ]
        
        for caps, name in agents:
            agent_id = self.spawn_ai_agent(caps, name)
            if agent_id:
                print(f"  [FLEET] {name} ({agent_id})")
        
        print("\n" + "=" * 60)
        print("COMMANDS:")
        print("  status              - System status")
        print("  agents              - List agents")
        print("  shell <cmd>         - Run shell command")
        print("  review <file>       - AI code review")
        print("  code <instruction>  - Generate code with AI")
        print("  think <question>    - Ask AI to think/analyze")
        print("  spawn <caps>        - Spawn new agent")
        print("  kill <id>           - Kill agent")
        print("  models              - List available AI models")
        print("  exit                - Shutdown")
        print("=" * 60 + "\n")
        
        await self.interactive_loop()
    
    async def interactive_loop(self):
        """Main interactive loop"""
        while True:
            try:
                cmd = input("[chimera-ai] > ").strip()
                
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
                
                elif action == 'models':
                    self.list_models()
                
                elif action == 'spawn':
                    caps = arg.split(',') if arg else ['echo']
                    agent_id = self.spawn_ai_agent(caps)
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
                            'ai_review', {'file_path': arg}
                        )
                        print(f"AI Review task {task_id} submitted")
                        await self.wait_for_result(task_id)
                    else:
                        print("Usage: review <file_path>")
                
                elif action == 'code':
                    if arg:
                        task_id = self.orchestrator.submit_task(
                            'ai_code', {
                                'instruction': arg,
                                'language': 'python',
                                'output_path': f'generated_{int(time.time())}.py'
                            }
                        )
                        print(f"AI Code task {task_id} submitted")
                        await self.wait_for_result(task_id)
                    else:
                        print("Usage: code <instruction>")
                
                elif action == 'think':
                    if arg:
                        task_id = self.orchestrator.submit_task(
                            'ai_think', {
                                'prompt': arg,
                                'task_type': 'analysis'
                            }
                        )
                        print(f"AI Think task {task_id} submitted")
                        await self.wait_for_result(task_id)
                    else:
                        print("Usage: think <question>")
                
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
    
    def spawn_ai_agent(self, capabilities: list, name: str = None) -> str:
        """Spawn an AI-enabled agent"""
        import subprocess
        import sys
        import time
        
        self.orchestrator.agent_counter += 1
        agent_id = f"ai_agent_{self.orchestrator.agent_counter}_{int(time.time())}"
        name = name or f"AIAgent-{self.orchestrator.agent_counter}"
        
        agent_work_dir = self.orchestrator.work_dir / agent_id
        agent_work_dir.mkdir(parents=True, exist_ok=True)
        
        # Use the AI-enabled worker
        cmd = [
            sys.executable,
            "-m", "chimera_real_agents.core.worker_agent_ai",
            "--agent-id", agent_id,
            "--name", name,
            "--capabilities", ",".join(capabilities),
            "--work-dir", str(self.orchestrator.work_dir),
            "--openrouter-key", self.api_key
        ]
        
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            from chimera_real_agents.core.orchestrator import SpawnedAgentProcess
            agent_proc = SpawnedAgentProcess(
                agent_id=agent_id,
                name=name,
                capabilities=capabilities,
                process=process,
                work_dir=agent_work_dir,
                spawned_at=time.time()
            )
            
            self.orchestrator.agents[agent_id] = agent_proc
            
            for cap in capabilities:
                self.orchestrator.capability_index[cap].add(agent_id)
            
            self.orchestrator.mesh.register_agent(agent_id, capabilities, {'name': name})
            self.orchestrator.stats['agents_spawned'] += 1
            
            return agent_id
            
        except Exception as e:
            print(f"[LAUNCHER] Failed to spawn agent: {e}")
            return None
    
    def show_status(self):
        """Show system status"""
        stats = self.orchestrator.get_stats()
        print("\n[System Status]")
        print(f"  Agents: {stats['active_agents']} active")
        print(f"  Tasks: {stats['active_tasks']} active, {stats['completed_tasks']} completed")
        print(f"  AI Models: 40+ available via OpenRouter")
    
    def list_agents(self):
        """List all agents"""
        agents = self.orchestrator.get_all_agents()
        print(f"\n[Agents: {len(agents)}]")
        for a in agents:
            print(f"  {a['agent_id']}: {a['name']} [{a['status']}] {a['capabilities']}")
    
    def list_models(self):
        """List available AI models"""
        from chimera_real_agents.bridge.openrouter_bridge import FREE_MODELS, TASK_MODEL_CHAINS
        
        print("\n[Available AI Models]")
        for task_type, models in TASK_MODEL_CHAINS.items():
            print(f"\n  {task_type.upper()}:")
            for model_id in models[:5]:  # Show top 5
                info = FREE_MODELS.get(model_id, {})
                print(f"    - {info.get('name', model_id)}")
    
    async def wait_for_result(self, task_id: str, timeout: int = 60):
        """Wait for task result"""
        print("Waiting...", end='', flush=True)
        
        import time
        for _ in range(timeout * 2):
            status = self.orchestrator.get_task_status(task_id)
            if status and status.get('status') == 'completed':
                print(" done!")
                
                # Find result
                for agent in self.orchestrator.agents.values():
                    result_file = agent.work_dir / "results" / f"{task_id}.json"
                    if result_file.exists():
                        result = json.loads(result_file.read_text())
                        print(f"\n[Result]")
                        result_data = result.get('result', {})
                        
                        # Pretty print based on task type
                        if 'code' in result_data:
                            print(f"Generated Code:\n{result_data['code'][:500]}...")
                        elif 'response' in result_data:
                            print(f"AI Response:\n{result_data['response'][:500]}...")
                        elif 'review' in result_data:
                            print(f"AI Review:\n{json.dumps(result_data['review'], indent=2)[:500]}...")
                        else:
                            print(json.dumps(result_data, indent=2)[:500])
                        
                        if result.get('ai_model_used'):
                            print(f"\n[Model: {result['ai_model_used']}]")
                        return
                return
            
            print(".", end='', flush=True)
            time.sleep(0.5)
        
        print(" timeout")
    
    async def shutdown(self):
        """Shutdown the system"""
        print("\n[SHUTDOWN] Stopping all agents...")
        if self.orchestrator:
            self.orchestrator.stop()
        print("[SHUTDOWN] Complete")


def main():
    parser = argparse.ArgumentParser(description='Chimera AI-Enabled Multi-Agent System')
    parser.add_argument('--api-key', '-k', required=True, help='OpenRouter API key')
    parser.add_argument('--max-agents', type=int, default=10, help='Max agents')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    parser.add_argument('--api', action='store_true', help='API server mode')
    parser.add_argument('--port', type=int, default=9001, help='API port')
    
    args = parser.parse_args()
    
    launcher = ChimeraLauncher(api_key=args.api_key, max_agents=args.max_agents)
    
    if args.api:
        # Start API server with AI support
        print(BANNER)
        print("[API MODE] Starting server...")
        # This would need the API to be updated to use AI agents
        print("API mode with AI - not yet implemented, use --interactive")
    else:
        # Interactive mode
        asyncio.run(launcher.start_interactive())


if __name__ == "__main__":
    import time  # Import for wait_for_result
    main()
