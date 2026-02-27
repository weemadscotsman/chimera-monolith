#!/usr/bin/env python3
"""
CHIMERA v2 - THE SOUL ENGINE
=============================
Main entry point for the next-generation agentic system.

Usage:
    python chimera_v2.py                          # Interactive mode
    python chimera_v2.py --task "Build a web API" # Single task
    python chimera_v2.py --spawn --cap code,debug # Spawn specialized agent
    python chimera_v2.py --status                 # Show system status
    python chimera_v2.py --chat                   # Chat mode
"""

import os
import sys
import json
import asyncio
import argparse
from pathlib import Path
from typing import Optional

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from chimera_v2.core.orchestrator import ChimeraOrchestrator

BANNER = r"""
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║     ██████╗██╗  ██╗██╗███╗   ███╗███████╗██████╗  █████╗         ║
║    ██╔════╝██║  ██║██║████╗ ████║██╔════╝██╔══██╗██╔══██╗        ║
║    ██║     ███████║██║██╔████╔██║█████╗  ██████╔╝███████║        ║
║    ██║     ██╔══██║██║██║╚██╔╝██║██╔══╝  ██╔══██╗██╔══██║        ║
║    ╚██████╗██║  ██║██║██║ ╚═╝ ██║███████╗██║  ██║██║  ██║        ║
║     ╚═════╝╚═╝  ╚═╝╚═╝╚═╝     ╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝        ║
║                                                                  ║
║                    v2.0 - THE SOUL ENGINE                        ║
║                                                                  ║
║              "Either outcome is acceptable."                     ║
║                      NO REFUNDS.                                 ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
"""

class ChimeraCLI:
    """Interactive CLI for Chimera v2"""
    
    def __init__(self):
        self.orchestrator: Optional[ChimeraOrchestrator] = None
        self.command_history: list = []
    
    async def init(self, api_key: Optional[str] = None):
        """Initialize the system"""
        print(BANNER)
        self.orchestrator = ChimeraOrchestrator(kimi_api_key=api_key)
        print(self.orchestrator.get_status_display())
    
    async def interactive_loop(self):
        """Main interactive loop"""
        print("\n[CHIMERA v2] Interactive mode. Type 'help' for commands, 'exit' to quit.\n")
        
        while True:
            try:
                # Get emotional state for prompt
                emotion, intensity = self.orchestrator.soul.get_dominant_emotion()
                prompt = f"[{emotion.name.lower()}:{intensity:.1f}] > "
                
                user_input = input(prompt).strip()
                
                if not user_input:
                    continue
                
                self.command_history.append(user_input)
                
                # Handle commands
                if user_input.lower() in ['exit', 'quit', 'q']:
                    break
                
                elif user_input.lower() == 'help':
                    self._show_help()
                
                elif user_input.lower() == 'status':
                    print(self.orchestrator.get_status_display())
                
                elif user_input.lower().startswith('goal '):
                    await self._handle_goal_command(user_input[5:])
                
                elif user_input.lower().startswith('spawn '):
                    await self._handle_spawn_command(user_input[6:])
                
                elif user_input.lower().startswith('memory '):
                    await self._handle_memory_command(user_input[7:])
                
                elif user_input.lower().startswith('soul '):
                    await self._handle_soul_command(user_input[5:])
                
                elif user_input.lower() == 'save':
                    path = self.orchestrator.memory.save_nmd()
                    print(f"[SAVE] Memory snapshot: {path}")
                
                else:
                    # General interaction
                    result = await self.orchestrator.interact(user_input)
                    self._display_result(result)
            
            except KeyboardInterrupt:
                print("\n[CHIMERA] Interrupted. Type 'exit' to quit.")
            except Exception as e:
                print(f"[ERROR] {e}")
    
    def _show_help(self):
        """Display help"""
        help_text = """
Commands:
  <anything>        - Talk to Chimera / give task
  goal <desc>       - Create a new goal
  goal list         - List active goals  
  spawn <task>      - Spawn TWAG agent for task
  spawn list        - List spawned agents
  memory recall <q> - Recall relevant memories
  memory save       - Save NMD snapshot
  soul fragments    - Show soul fragments
  soul emotion <e>  - Set emotional state
  status            - Show system status
  save              - Save memory snapshot
  exit              - Quit

Examples:
  > Build a Python API for user authentication
  > goal Create comprehensive documentation
  > spawn "Analyze codebase for security issues"
  > memory recall authentication
"""
        print(help_text)
    
    async def _handle_goal_command(self, args: str):
        """Handle goal subcommands"""
        if args.lower() == 'list':
            overview = self.orchestrator.goals.get_overview()
            print(f"\nActive Goals ({overview['active_count']}):")
            for g in overview['active']:
                print(f"  - {g['id']}: {g['desc']}")
        else:
            # Create goal
            goal = self.orchestrator.goals.create_goal(description=args)
            print(f"[GOAL] Created: {goal.goal_id}")
    
    async def _handle_spawn_command(self, args: str):
        """Handle spawn subcommands"""
        if args.lower() == 'list':
            agents = self.orchestrator.twag.list_agents()
            print(f"\nSpawned Agents ({len(agents)}):")
            for a in agents:
                print(f"  - {a.agent_id}: {a.name} ({a.status})")
        else:
            # Spawn agent
            from chimera_v2.twag.local_spawner import TaskManifest, TaskComplexity, AgentCapability
            
            manifest = TaskManifest(
                description=args,
                complexity=TaskComplexity.MODERATE,
                capabilities=[AgentCapability.CODE, AgentCapability.ANALYSIS]
            )
            
            agent = self.orchestrator.twag.spawn(manifest)
            if agent:
                print(f"[SPAWN] {agent.agent_id} ({agent.name}) for {agent.twag_cost} TWAG")
            else:
                print("[SPAWN] Failed - check balance with 'status'")
    
    async def _handle_memory_command(self, args: str):
        """Handle memory subcommands"""
        parts = args.split(maxsplit=1)
        if not parts:
            return
        
        cmd = parts[0].lower()
        
        if cmd == 'recall' and len(parts) > 1:
            query = parts[1]
            memories = self.orchestrator.memory.recall(query)
            print(f"\nRelevant memories for '{query}':")
            for m in memories[:5]:
                print(f"  - {m.content[:80]}...")
        
        elif cmd == 'save':
            path = self.orchestrator.memory.save_nmd()
            print(f"[MEMORY] Saved to {path}")
    
    async def _handle_soul_command(self, args: str):
        """Handle soul subcommands"""
        parts = args.split()
        if not parts:
            return
        
        cmd = parts[0].lower()
        
        if cmd == 'fragments':
            fragments = self.orchestrator.soul.get_relevant_fragments("identity", 10)
            print(f"\nSoul Fragments ({len(fragments)} shown):")
            for f in fragments:
                print(f"  [{f.weight:.2f}] {f.content[:60]}...")
        
        elif cmd == 'emotion' and len(parts) > 1:
            from chimera_v2.core.soul_engine import EmotionalState
            try:
                emotion = EmotionalState[parts[1].upper()]
                intensity = float(parts[2]) if len(parts) > 2 else 0.7
                self.orchestrator.soul.set_emotion(emotion, intensity)
                print(f"[SOUL] Set {emotion.name} to {intensity}")
            except KeyError:
                print(f"[SOUL] Unknown emotion. Options: {[e.name for e in EmotionalState]}")
    
    def _display_result(self, result: dict):
        """Display interaction result"""
        action_result = result.get('result', {})
        
        if action_result.get('type') == 'direct_response':
            print(f"\n{self.orchestrator.soul.identity.name}: {action_result.get('content', '')}\n")
        
        elif action_result.get('type') == 'spawned_agent':
            print(f"\n[AGENT SPAWNED] {action_result.get('agent_name')} is handling this task.")
            print(f"  Agent ID: {action_result.get('agent_id')}")
            print(f"  Cost: {action_result.get('cost')} TWAG\n")
        
        else:
            print(f"\n[RESULT] {action_result}\n")

async def main():
    parser = argparse.ArgumentParser(description='CHIMERA v2 - The Soul Engine')
    parser.add_argument('--task', help='Single task to execute')
    parser.add_argument('--spawn', action='store_true', help='Spawn mode')
    parser.add_argument('--cap', help='Capabilities for spawn (comma-separated)')
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--chat', action='store_true', help='Chat mode')
    parser.add_argument('--api-key', help='Kimi API key')
    
    args = parser.parse_args()
    
    api_key = args.api_key or os.getenv('MOONSHOT_API_KEY')
    
    if args.status:
        # Quick status check
        orch = ChimeraOrchestrator(kimi_api_key=api_key)
        print(orch.get_status_display())
        return
    
    if args.task:
        # Single task mode
        orch = ChimeraOrchestrator(kimi_api_key=api_key)
        result = await orch.interact(args.task)
        print(json.dumps(result, indent=2, default=str))
        return
    
    # Interactive mode
    cli = ChimeraCLI()
    await cli.init(api_key=api_key)
    await cli.interactive_loop()
    
    if cli.orchestrator:
        cli.orchestrator.shutdown()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[CHIMERA] Shutdown complete.")
        sys.exit(0)
