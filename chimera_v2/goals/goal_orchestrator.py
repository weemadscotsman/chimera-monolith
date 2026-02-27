#!/usr/bin/env python3
"""
GOAL ORCHESTRATOR - Hierarchical Goal Management
=================================================
Manages agent goals from high-level mission to atomic tasks.
Supports goal decomposition, dependency tracking, and adaptive replanning.
"""

import json
import hashlib
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto
import asyncio
from collections import defaultdict

class GoalStatus(Enum):
    """Goal lifecycle states"""
    PENDING = auto()      # Created but not started
    ACTIVE = auto()       # Currently being worked on
    BLOCKED = auto()      # Waiting for dependencies
    PAUSED = auto()       # Intentionally paused
    COMPLETED = auto()    # Successfully done
    FAILED = auto()       # Failed to complete
    ABANDONED = auto()    # Deliberately dropped

class GoalPriority(Enum):
    """Priority levels"""
    CRITICAL = 100      # Must do immediately
    HIGH = 75
    MEDIUM = 50
    LOW = 25
    BACKBURNER = 10     # Do when nothing else

@dataclass
class Goal:
    """
    A goal represents something the agent wants to achieve.
    Goals form a hierarchy: Mission -> Objective -> Task -> Action
    """
    goal_id: str
    description: str
    goal_type: str  # 'mission', 'objective', 'task', 'action'
    
    # Hierarchy
    parent_id: Optional[str] = None
    subgoals: List[str] = field(default_factory=list)
    
    # Status
    status: GoalStatus = GoalStatus.PENDING
    priority: GoalPriority = GoalPriority.MEDIUM
    
    # Timing
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    deadline: Optional[float] = None
    estimated_duration: Optional[float] = None  # seconds
    
    # Content
    success_criteria: List[str] = field(default_factory=list)
    failure_conditions: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Dependencies
    depends_on: List[str] = field(default_factory=list)  # Goal IDs that must complete first
    blocks: List[str] = field(default_factory=list)      # Goals this blocks
    
    # Progress tracking
    progress: float = 0.0  # 0.0-1.0
    progress_notes: List[str] = field(default_factory=list)
    
    # Meta
    tags: List[str] = field(default_factory=list)
    source: str = "user"  # Who/what created this goal
    
    def is_completable(self) -> bool:
        """Check if goal can be completed (dependencies met)"""
        return self.status not in [GoalStatus.BLOCKED, GoalStatus.ABANDONED]
    
    def time_remaining(self) -> Optional[float]:
        """Seconds until deadline"""
        if self.deadline is None:
            return None
        return self.deadline - time.time()
    
    def is_overdue(self) -> bool:
        """Check if past deadline"""
        remaining = self.time_remaining()
        return remaining is not None and remaining < 0

class GoalTree:
    """
    Represents the complete goal hierarchy
    """
    def __init__(self, root_goal_id: str):
        self.root_id = root_goal_id
        self.goals: Dict[str, Goal] = {}
        self._depth_cache: Dict[str, int] = {}
    
    def add(self, goal: Goal):
        """Add goal to tree"""
        self.goals[goal.goal_id] = goal
        self._depth_cache.clear()  # Invalidate cache
    
    def get_depth(self, goal_id: str) -> int:
        """Calculate depth in hierarchy (root = 0)"""
        if goal_id in self._depth_cache:
            return self._depth_cache[goal_id]
        
        goal = self.goals.get(goal_id)
        if not goal or goal.parent_id is None:
            depth = 0
        else:
            depth = self.get_depth(goal.parent_id) + 1
        
        self._depth_cache[goal_id] = depth
        return depth
    
    def get_children(self, goal_id: str) -> List[Goal]:
        """Get direct subgoals"""
        return [self.goals[gid] for gid in self.goals.get(goal_id, Goal(goal_id, "", "")).subgoals
                if gid in self.goals]
    
    def get_path(self, goal_id: str) -> List[Goal]:
        """Get path from root to this goal"""
        path = []
        current = self.goals.get(goal_id)
        while current:
            path.append(current)
            current = self.goals.get(current.parent_id) if current.parent_id else None
        return list(reversed(path))
    
    def calculate_progress(self, goal_id: str) -> float:
        """Calculate progress including subgoals"""
        goal = self.goals.get(goal_id)
        if not goal:
            return 0.0
        
        if goal.status == GoalStatus.COMPLETED:
            return 1.0
        
        if not goal.subgoals:
            return goal.progress
        
        # Weighted average of subgoals
        subgoal_progress = [
            self.calculate_progress(sid) 
            for sid in goal.subgoals
        ]
        return sum(subgoal_progress) / len(subgoal_progress) if subgoal_progress else goal.progress

class StrategyPattern:
    """
    A reusable strategy for achieving certain types of goals
    """
    def __init__(self, name: str, applicable_types: List[str],
                 decomposition_template: List[Dict]):
        self.name = name
        self.applicable_types = applicable_types
        self.decomposition_template = decomposition_template
    
    def can_apply(self, goal: Goal) -> bool:
        return goal.goal_type in self.applicable_types
    
    def decompose(self, parent_goal: Goal) -> List[Goal]:
        """Generate subgoals from template"""
        subgoals = []
        for i, template in enumerate(self.decomposition_template):
            # Map priority value to nearest GoalPriority
            priority_val = template.get('priority', 50)
            nearest_priority = GoalPriority.MEDIUM
            for p in GoalPriority:
                if abs(p.value - priority_val) < abs(nearest_priority.value - priority_val):
                    nearest_priority = p
            
            subgoal = Goal(
                goal_id=f"{parent_goal.goal_id}_sub_{i}",
                description=template['description'].format(**parent_goal.context),
                goal_type=template.get('type', 'task'),
                parent_id=parent_goal.goal_id,
                priority=nearest_priority,
                success_criteria=template.get('success_criteria', []),
                context={**parent_goal.context, **template.get('context', {})}
            )
            subgoals.append(subgoal)
        return subgoals

class GoalOrchestrator:
    """
    Central goal management system
    
    Features:
    - Hierarchical goal decomposition
    - Dependency resolution
    - Dynamic replanning
    - Strategy pattern matching
    - Resource allocation hints
    """
    
    GOAL_DIR = Path("./chimera_v2/goals/state")
    
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.goal_dir = self.GOAL_DIR / agent_id
        self.goal_dir.mkdir(parents=True, exist_ok=True)
        
        # Goal storage
        self.goals: Dict[str, Goal] = {}
        self.trees: Dict[str, GoalTree] = {}  # root_id -> tree
        
        # Strategy patterns for decomposition
        self.strategies: List[StrategyPattern] = []
        self._register_default_strategies()
        
        # Active execution tracking
        self.active_goals: Set[str] = set()
        self.goal_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        
        # Callbacks
        self._status_listeners: List[Callable] = []
        self._completion_listeners: List[Callable] = []
        
        # Load persisted goals
        self._load_goals()
    
    def _register_default_strategies(self):
        """Register built-in decomposition strategies"""
        # Code task strategy
        self.strategies.append(StrategyPattern(
            name="code_task",
            applicable_types=["objective"],
            decomposition_template=[
                {
                    'description': "Analyze requirements and existing code",
                    'type': 'task',
                    'priority': 75,
                    'success_criteria': ['Requirements understood', 'Code context loaded']
                },
                {
                    'description': "Design solution approach",
                    'type': 'task',
                    'priority': 70,
                    'success_criteria': ['Approach documented', 'Edge cases considered']
                },
                {
                    'description': "Implement solution",
                    'type': 'task',
                    'priority': 75,
                    'success_criteria': ['Code written', 'Tests pass']
                },
                {
                    'description': "Verify and refine",
                    'type': 'task',
                    'priority': 60,
                    'success_criteria': ['Solution verified', 'Code reviewed']
                }
            ]
        ))
        
        # Research task strategy
        self.strategies.append(StrategyPattern(
            name="research_task",
            applicable_types=["objective"],
            decomposition_template=[
                {
                    'description': "Define research questions",
                    'type': 'task',
                    'priority': 80,
                },
                {
                    'description': "Gather sources and data",
                    'type': 'task',
                    'priority': 75,
                },
                {
                    'description': "Synthesize findings",
                    'type': 'task',
                    'priority': 70,
                },
                {
                    'description': "Document conclusions",
                    'type': 'task',
                    'priority': 65,
                }
            ]
        ))
    
    # =========================================================================
    # GOAL CREATION
    # =========================================================================
    
    def create_goal(self, description: str, goal_type: str = "objective",
                    parent_id: Optional[str] = None,
                    priority: GoalPriority = GoalPriority.MEDIUM,
                    context: Optional[Dict] = None,
                    deadline: Optional[float] = None) -> Goal:
        """
        Create a new goal
        """
        goal_id = hashlib.sha256(
            f"{description}:{time.time()}".encode()
        ).hexdigest()[:16]
        
        goal = Goal(
            goal_id=goal_id,
            description=description,
            goal_type=goal_type,
            parent_id=parent_id,
            priority=priority,
            context=context or {},
            deadline=deadline
        )
        
        self.goals[goal_id] = goal
        
        # Add to parent's subgoals
        if parent_id and parent_id in self.goals:
            self.goals[parent_id].subgoals.append(goal_id)
        else:
            # New root goal
            self.trees[goal_id] = GoalTree(goal_id)
        
        # Add to tree
        for tree in self.trees.values():
            if parent_id in tree.goals or goal_id == tree.root_id:
                tree.add(goal)
        
        self._save_goal(goal)
        return goal
    
    def create_mission(self, description: str, 
                       priority: GoalPriority = GoalPriority.HIGH) -> Goal:
        """Create top-level mission"""
        return self.create_goal(
            description=description,
            goal_type="mission",
            priority=priority
        )
    
    def decompose_goal(self, goal_id: str, 
                       strategy_name: Optional[str] = None) -> List[Goal]:
        """
        Break down a goal into subgoals using strategy
        """
        goal = self.goals.get(goal_id)
        if not goal:
            return []
        
        # Find applicable strategy
        strategy = None
        for s in self.strategies:
            if s.can_apply(goal):
                if strategy_name is None or s.name == strategy_name:
                    strategy = s
                    break
        
        if not strategy:
            return []
        
        # Generate subgoals
        subgoals = strategy.decompose(goal)
        
        # Store and link
        for subgoal in subgoals:
            self.goals[subgoal.goal_id] = subgoal
            goal.subgoals.append(subgoal.goal_id)
            
            # Add to tree
            for tree in self.trees.values():
                if goal_id in tree.goals:
                    tree.add(subgoal)
            
            self._save_goal(subgoal)
        
        self._save_goal(goal)
        return subgoals
    
    # =========================================================================
    # GOAL EXECUTION
    # =========================================================================
    
    def start_goal(self, goal_id: str) -> bool:
        """
        Mark goal as started, check dependencies
        """
        goal = self.goals.get(goal_id)
        if not goal:
            return False
        
        # Check dependencies
        blocked = False
        for dep_id in goal.depends_on:
            dep = self.goals.get(dep_id)
            if not dep or dep.status != GoalStatus.COMPLETED:
                blocked = True
                break
        
        if blocked:
            goal.status = GoalStatus.BLOCKED
            self._notify_status_change(goal)
            return False
        
        goal.status = GoalStatus.ACTIVE
        goal.started_at = time.time()
        self.active_goals.add(goal_id)
        
        self._save_goal(goal)
        self._notify_status_change(goal)
        
        return True
    
    def update_progress(self, goal_id: str, progress: float, 
                        note: Optional[str] = None):
        """Update goal progress (0.0-1.0)"""
        goal = self.goals.get(goal_id)
        if not goal:
            return
        
        goal.progress = max(0.0, min(1.0, progress))
        if note:
            goal.progress_notes.append(f"[{datetime.now().isoformat()}] {note}")
        
        # Auto-complete at 100%
        if goal.progress >= 1.0:
            self.complete_goal(goal_id)
        else:
            self._save_goal(goal)
    
    def complete_goal(self, goal_id: str, 
                      success_criteria_met: Optional[List[str]] = None) -> bool:
        """Mark goal as completed"""
        goal = self.goals.get(goal_id)
        if not goal:
            return False
        
        goal.status = GoalStatus.COMPLETED
        goal.progress = 1.0
        goal.completed_at = time.time()
        
        if success_criteria_met:
            goal.success_criteria = success_criteria_met
        
        self.active_goals.discard(goal_id)
        
        # Unblock dependent goals
        for blocked_id in goal.blocks:
            blocked = self.goals.get(blocked_id)
            if blocked and blocked.status == GoalStatus.BLOCKED:
                # Check if all dependencies now complete
                all_complete = all(
                    self.goals.get(dep_id, Goal(dep_id, "", "")).status == GoalStatus.COMPLETED
                    for dep_id in blocked.depends_on
                )
                if all_complete:
                    blocked.status = GoalStatus.PENDING
                    self._notify_status_change(blocked)
                    self._save_goal(blocked)
        
        self._save_goal(goal)
        self._notify_completion(goal)
        
        # Complete parent if all subgoals done
        if goal.parent_id:
            parent = self.goals.get(goal.parent_id)
            if parent:
                all_complete = all(
                    self.goals.get(sid, Goal(sid, "", "")).status == GoalStatus.COMPLETED
                    for sid in parent.subgoals
                )
                if all_complete:
                    self.complete_goal(parent.goal_id)
        
        return True
    
    def fail_goal(self, goal_id: str, reason: str):
        """Mark goal as failed"""
        goal = self.goals.get(goal_id)
        if not goal:
            return
        
        goal.status = GoalStatus.FAILED
        goal.progress_notes.append(f"[FAILED] {reason}")
        self.active_goals.discard(goal_id)
        
        self._save_goal(goal)
        self._notify_status_change(goal)
    
    def abandon_goal(self, goal_id: str, reason: str):
        """Deliberately drop a goal"""
        goal = self.goals.get(goal_id)
        if not goal:
            return
        
        goal.status = GoalStatus.ABANDONED
        goal.progress_notes.append(f"[ABANDONED] {reason}")
        self.active_goals.discard(goal_id)
        
        self._save_goal(goal)
        self._notify_status_change(goal)
    
    # =========================================================================
    # QUERY & NAVIGATION
    # =========================================================================
    
    def get_next_actionable(self) -> Optional[Goal]:
        """
        Get the highest priority goal ready for execution
        """
        candidates = [
            g for g in self.goals.values()
            if g.status in [GoalStatus.PENDING, GoalStatus.ACTIVE]
            and g.goal_type in ['task', 'action']
        ]
        
        if not candidates:
            return None
        
        # Sort by priority, then by deadline proximity
        def priority_key(g: Goal):
            deadline_score = 0
            if g.deadline:
                time_left = g.time_remaining() or 0
                if time_left < 0:
                    deadline_score = 1000  # Overdue!
                else:
                    deadline_score = max(0, 100 - time_left / 3600)
            return (-g.priority.value, deadline_score)
        
        candidates.sort(key=priority_key)
        return candidates[0] if candidates else None
    
    def get_active_tree(self) -> Optional[GoalTree]:
        """Get the tree containing current active goals"""
        for root_id, tree in self.trees.items():
            if any(gid in self.active_goals for gid in tree.goals):
                return tree
        return None
    
    def get_overview(self) -> Dict:
        """Get comprehensive goal status overview"""
        status_counts = defaultdict(int)
        for g in self.goals.values():
            status_counts[g.status.name] += 1
        
        active = [self.goals[gid] for gid in self.active_goals]
        overdue = [g for g in self.goals.values() if g.is_overdue()]
        
        return {
            'total_goals': len(self.goals),
            'by_status': dict(status_counts),
            'active_count': len(active),
            'active': [{'id': g.goal_id, 'desc': g.description[:50]} for g in active],
            'overdue_count': len(overdue),
            'next_action': self.get_next_actionable()
        }
    
    # =========================================================================
    # PERSISTENCE
    # =========================================================================
    
    def _save_goal(self, goal: Goal):
        """Persist goal to disk"""
        path = self.goal_dir / f"{goal.goal_id}.json"
        with open(path, 'w') as f:
            json.dump(asdict(goal), f, indent=2, default=str)
    
    def _load_goals(self):
        """Load persisted goals"""
        for path in self.goal_dir.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                goal = Goal(**data)
                goal.status = GoalStatus[goal.status] if isinstance(goal.status, str) else goal.status
                goal.priority = GoalPriority(goal.priority) if isinstance(goal.priority, int) else goal.priority
                self.goals[goal.goal_id] = goal
            except Exception as e:
                print(f"[GOAL] Failed to load {path}: {e}")
        
        # Rebuild trees
        for goal in self.goals.values():
            if goal.parent_id is None:
                self.trees[goal.goal_id] = GoalTree(goal.goal_id)
        
        for tree in self.trees.values():
            for goal in self.goals.values():
                if goal.goal_id == tree.root_id or goal.parent_id in tree.goals:
                    tree.add(goal)
    
    # =========================================================================
    # EVENTS
    # =========================================================================
    
    def on_status_change(self, callback: Callable):
        """Register status change listener"""
        self._status_listeners.append(callback)
    
    def on_completion(self, callback: Callable):
        """Register completion listener"""
        self._completion_listeners.append(callback)
    
    def _notify_status_change(self, goal: Goal):
        for listener in self._status_listeners:
            try:
                listener(goal)
            except:
                pass
    
    def _notify_completion(self, goal: Goal):
        for listener in self._completion_listeners:
            try:
                listener(goal)
            except:
                pass
