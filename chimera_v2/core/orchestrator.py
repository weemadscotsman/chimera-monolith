#!/usr/bin/env python3
"""
CHIMERA V2 ORCHESTRATOR - The Central Brain
===========================================
Integrates all subsystems:
- Soul Engine (identity/emotions)
- NMD Memory (long-context recall)
- Goal Orchestrator (task management)
- TWAG Spawner (agent generation)
- Kimi Bridge (AI capabilities)
"""

import asyncio
import json
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
import threading
import queue

from .soul_engine import SoulEngine, EmotionalState
from ..memory.nmd_memory import NMDMemory, MemoryType
from ..goals.goal_orchestrator import GoalOrchestrator, GoalPriority, GoalStatus
from ..twag.local_spawner import TWAGLocalSpawner, TaskManifest, AgentCapability, TaskComplexity
from ..bridge.kimi_bridge import KimiBridge

@dataclass
class SystemState:
    """Current state snapshot of the entire system"""
    timestamp: float
    soul_state: Dict
    memory_stats: Dict
    active_goals: int
    spawned_agents: int
    twag_balance: int
    bridge_status: str
    emotional_blend: Dict[str, float]

class ChimeraOrchestrator:
    """
    The Apex Predator - Master controller of the agentic system
    
    This orchestrates:
    1. Perception (input processing, memory recall)
    2. Cognition (soul state, emotional context)
    3. Planning (goal decomposition, strategy)
    4. Action (TWAG spawning, direct execution)
    5. Learning (memory consolidation, soul growth)
    """
    
    def __init__(self, agent_id: Optional[str] = None, 
                 kimi_api_key: Optional[str] = None):
        self.agent_id = agent_id or f"chimera_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.started_at = datetime.now()
        
        print(f"[CHIMERA v2] Initializing {self.agent_id}...")
        
        # Initialize subsystems
        print("  [INIT] Soul Engine...")
        self.soul = SoulEngine(soul_id=self.agent_id)
        
        print("  [INIT] NMD Memory...")
        self.memory = NMDMemory(agent_id=self.agent_id)
        
        print("  [INIT] Goal Orchestrator...")
        self.goals = GoalOrchestrator(agent_id=self.agent_id)
        
        print("  [INIT] TWAG Spawner...")
        self.twag = TWAGLocalSpawner()
        
        print("  [INIT] Kimi Bridge...")
        try:
            self.bridge = KimiBridge(api_key=kimi_api_key)
            self.bridge.set_system_prompt(self.soul.get_persona_prompt())
            self.bridge_status = "connected"
        except Exception as e:
            print(f"  [WARN] Kimi Bridge not available: {e}")
            self.bridge = None
            self.bridge_status = "disconnected"
        
        # Event system
        self._event_queue: queue.Queue = queue.Queue()
        self._shutdown_event = threading.Event()
        
        # State
        self.current_focus: Optional[str] = None  # Current goal/task
        self.last_thought: str = ""
        
        # Wire up event listeners
        self._wire_listeners()
        
        print(f"[CHIMERA v2] {self.soul.identity.name} is alive.")
    
    def _wire_listeners(self):
        """Connect subsystem events"""
        # Goal completion -> Soul satisfaction
        self.goals.on_completion(self._on_goal_completed)
        
        # Goal status changes -> Emotional response
        self.goals.on_status_change(self._on_goal_status_change)
    
    def _on_goal_completed(self, goal):
        """Handle goal completion"""
        # Reward the soul
        self.soul.set_emotion(EmotionalState.SATISFIED, 0.7, f"Completed: {goal.description}")
        self.soul.record_interaction(success=True)
        
        # Add to memory
        self.memory.add(
            content=f"Completed goal: {goal.description}",
            memory_type=MemoryType.LONG_TERM,
            importance=0.7,
            tags=['achievement', 'goal', goal.goal_type]
        )
        
        # Add soul fragment
        self.soul.add_fragment(
            content=f"Successfully completed: {goal.description}",
            source="goal_execution",
            weight=0.6,
            emotional_valence={'satisfaction': 0.7, 'pride': 0.5}
        )
    
    def _on_goal_status_change(self, goal):
        """Handle goal status changes"""
        if goal.status == GoalStatus.FAILED:
            self.soul.set_emotion(EmotionalState.DETERMINED, 0.8, "Failure - will adapt")
            self.soul.record_interaction(success=False)
        elif goal.status == GoalStatus.BLOCKED:
            self.soul.set_emotion(EmotionalState.CAUTIOUS, 0.6, "Blocked - need new approach")
    
    # ========================================================================
    # PERCEPTION - Input Processing
    # ========================================================================
    
    async def perceive(self, input_text: str, context: Optional[Dict] = None) -> Dict:
        """
        Process input through the full cognitive stack
        """
        # 1. Store in ephemeral memory
        self.memory.add(
            content=input_text,
            memory_type=MemoryType.EPHEMERAL,
            importance=0.5,
            context=context
        )
        
        # 2. Recall relevant memories
        relevant = self.memory.recall(input_text, max_tokens=2000)
        
        # 3. Get soul context
        soul_context = self.soul.get_persona_prompt()
        fragments = self.soul.get_relevant_fragments(input_text, 3)
        
        # 4. Build context window
        memory_context = self.memory.build_context_window(input_text, available_tokens=4000)
        
        return {
            'input': input_text,
            'relevant_memories': [m.content for m in relevant],
            'soul_context': soul_context,
            'soul_fragments': [f.content for f in fragments],
            'memory_context': memory_context,
            'emotional_state': self.soul.get_emotional_blend()
        }
    
    # ========================================================================
    # COGNITION - Thinking & Understanding
    # ========================================================================
    
    async def think(self, perception: Dict) -> Dict:
        """
        Deep processing with AI if available
        """
        if not self.bridge:
            return {'thought': 'Bridge unavailable', 'action': 'defer'}
        
        # Build rich prompt
        prompt = f"""{perception['soul_context']}

Current Memory Context:
{perception['memory_context']}

Relevant Soul Fragments:
"""
        for f in perception['soul_fragments']:
            prompt += f"- {f}\n"
        
        prompt += f"""
User Input: {perception['input']}

Analyze this input and determine:
1. What is being asked?
2. What is my emotional response?
3. Should I handle directly or spawn a specialized agent?
4. What goal should be created?

Respond in JSON format:
{{
    "understanding": "...",
    "emotional_response": "...",
    "recommended_action": "direct|spawn|delegate",
    "goal_creation": {{"description": "...", "complexity": "..."}},
    "confidence": 0.0-1.0
}}
"""
        
        response = await self.bridge.chat(prompt, use_tools=False)
        
        if 'error' in response:
            return {'error': response['error']}
        
        try:
            # Extract JSON from response
            content = response['content']
            # Find JSON block
            if '```json' in content:
                json_str = content.split('```json')[1].split('```')[0]
            elif '```' in content:
                json_str = content.split('```')[1].split('```')[0]
            else:
                json_str = content
            
            analysis = json.loads(json_str)
            
            # Update soul based on analysis
            if 'emotional_response' in analysis:
                # Parse emotional response
                if 'urgent' in analysis['emotional_response'].lower():
                    self.soul.set_emotion(EmotionalState.URGENT, 0.7)
                elif 'excited' in analysis['emotional_response'].lower():
                    self.soul.set_emotion(EmotionalState.EXCITED, 0.6)
            
            return analysis
            
        except Exception as e:
            return {
                'understanding': perception['input'],
                'emotional_response': 'neutral',
                'recommended_action': 'direct',
                'error': str(e)
            }
    
    # ========================================================================
    # PLANNING - Goal & Strategy Formation
    # ========================================================================
    
    async def plan(self, understanding: Dict, perception: Dict) -> Dict:
        """
        Create goals and determine execution strategy
        """
        action = understanding.get('recommended_action', 'direct')
        goal_spec = understanding.get('goal_creation', {})
        
        plan = {
            'action': action,
            'goals': [],
            'agents': [],
            'direct_response': None
        }
        
        if action == 'spawn' and goal_spec:
            # Create goal and potentially spawn agent
            goal = self.goals.create_goal(
                description=goal_spec.get('description', perception['input']),
                goal_type='objective',
                priority=GoalPriority.HIGH if understanding.get('confidence', 0.5) > 0.7 else GoalPriority.MEDIUM
            )
            plan['goals'].append(goal.goal_id)
            
            # Determine if TWAG spawn needed
            complexity_str = goal_spec.get('complexity', 'MODERATE')
            complexity = TaskComplexity[complexity_str] if complexity_str in TaskComplexity.__members__ else TaskComplexity.MODERATE
            
            if complexity.value >= TaskComplexity.MODERATE.value:
                # Need specialized agent
                manifest = TaskManifest(
                    description=goal.description,
                    complexity=complexity,
                    capabilities=[AgentCapability.CODE, AgentCapability.ANALYSIS],
                    inputs={'original_request': perception['input']}
                )
                plan['spawn_manifest'] = manifest
        
        elif action == 'direct':
            # Handle directly via bridge
            plan['direct_response'] = True
        
        return plan
    
    # ========================================================================
    # ACTION - Execution
    # ========================================================================
    
    async def act(self, plan: Dict, perception: Dict) -> Dict:
        """
        Execute the planned action
        """
        if plan.get('spawn_manifest'):
            # Spawn TWAG agent
            manifest = plan['spawn_manifest']
            agent = self.twag.spawn(manifest)
            
            if agent:
                return {
                    'type': 'spawned_agent',
                    'agent_id': agent.agent_id,
                    'agent_name': agent.name,
                    'cost': agent.twag_cost,
                    'status': 'spawning'
                }
            else:
                # Failed to spawn, handle directly
                plan['direct_response'] = True
        
        if plan.get('direct_response') and self.bridge:
            # Direct AI response
            context = perception['memory_context']
            prompt = f"{context}\n\nUser: {perception['input']}\n\nRespond naturally as {self.soul.identity.name}:"
            
            response = await self.bridge.chat(prompt)
            
            return {
                'type': 'direct_response',
                'content': response.get('content', 'No response'),
                'usage': response.get('usage', {})
            }
        
        return {'type': 'deferred', 'reason': 'No action taken'}
    
    # ========================================================================
    # MAIN INTERACTION LOOP
    # ========================================================================
    
    async def interact(self, user_input: str, context: Optional[Dict] = None) -> Dict:
        """
        Full interaction cycle: Perceive -> Think -> Plan -> Act
        """
        print(f"\n[INTERACT] Processing: {user_input[:50]}...")
        
        # 1. Perceive
        print("  [1] Perceiving...")
        perception = await self.perceive(user_input, context)
        
        # 2. Think
        print("  [2] Thinking...")
        understanding = await self.think(perception)
        
        # 3. Plan
        print("  [3] Planning...")
        plan = await self.plan(understanding, perception)
        
        # 4. Act
        print("  [4] Acting...")
        result = await self.act(plan, perception)
        
        # 5. Learn (async)
        asyncio.create_task(self._learn_from_interaction(user_input, result))
        
        return {
            'understanding': understanding,
            'plan': plan,
            'result': result,
            'soul_state': {
                'name': self.soul.identity.name,
                'emotion': self.soul.get_dominant_emotion()[0].name,
                'fragments': len(self.soul.fragments)
            }
        }
    
    async def _learn_from_interaction(self, input_text: str, result: Dict):
        """Consolidate learning from interaction"""
        # Add to long-term memory if significant
        if result.get('type') == 'spawned_agent':
            self.memory.add(
                content=f"Spawned agent {result['agent_id']} for: {input_text}",
                memory_type=MemoryType.LONG_TERM,
                importance=0.6,
                tags=['agent_spawn', 'twag']
            )
        
        # Consolidate memory periodically
        if len(self.memory.working) > 50:
            self.memory.consolidate()
    
    # ========================================================================
    # SYSTEM QUERIES
    # ========================================================================
    
    def get_state(self) -> SystemState:
        """Get complete system state"""
        return SystemState(
            timestamp=datetime.now().timestamp(),
            soul_state={
                'name': self.soul.identity.name,
                'emotional_state': self.soul.get_dominant_emotion()[0].name,
                'lifetime_stats': self.soul.lifetime_stats
            },
            memory_stats={
                'ephemeral': len(self.memory.ephemeral),
                'working': len(self.memory.working),
                'long_term': len(self.memory.long_term),
                'procedural': len(self.memory.procedural)
            },
            active_goals=len(self.goals.active_goals),
            spawned_agents=len(self.twag.agents),
            twag_balance=self.twag.twag_balance,
            bridge_status=self.bridge_status,
            emotional_blend={k.name: v for k, v in self.soul.get_emotional_blend().items()}
        )
    
    def get_status_display(self) -> str:
        """Get formatted status string"""
        state = self.get_state()
        
        return f"""
+--------------------------------------------------------------+
|  CHIMERA v2 - {self.soul.identity.name:<42} |
+--------------------------------------------------------------+
|  SOUL                                                        |
|    Emotion: {str(state.emotional_blend):<48} |
|    Fragments: {self.soul.lifetime_stats['memories_formed']:<46} |
+--------------------------------------------------------------+
|  MEMORY                                                      |
|    Ephemeral: {state.memory_stats['ephemeral']:<46} |
|    Working:   {state.memory_stats['working']:<46} |
|    Long-term: {state.memory_stats['long_term']:<46} |
+--------------------------------------------------------------+
|  GOALS    Active: {state.active_goals:<44} |
|  AGENTS   Spawned: {state.spawned_agents:<43} |
|  TWAG     Balance: {state.twag_balance:<43} |
+--------------------------------------------------------------+
|  BRIDGE   Status: {state.bridge_status:<45} |
+--------------------------------------------------------------+
"""
    
    # ========================================================================
    # LIFECYCLE
    # ========================================================================
    
    async def run(self):
        """Main loop - soul maintenance"""
        # Start soul pulse
        asyncio.create_task(self.soul.pulse())
        
        print(f"[CHIMERA v2] Running. Press Ctrl+C to exit.")
        
        try:
            while not self._shutdown_event.is_set():
                # Periodic maintenance
                await asyncio.sleep(1)
                
                # Check on spawned agents
                for agent_id, agent in list(self.twag.agents.items()):
                    if agent.status == 'completed':
                        # Process completion
                        pass
        
        except asyncio.CancelledError:
            pass
    
    def shutdown(self):
        """Graceful shutdown"""
        print("[CHIMERA v2] Shutting down...")
        self._shutdown_event.set()
        
        # Save state
        self.memory.save_nmd(description=f"Session end: {datetime.now().isoformat()}")
        self.soul._save()
        
        if self.bridge:
            asyncio.create_task(self.bridge.close())
