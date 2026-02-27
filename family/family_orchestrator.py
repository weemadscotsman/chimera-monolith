"""
Family Orchestrator - Managing the AI Family Compound
Coordinates multiple agents working together on tasks
Handles task delegation, family meetings, and conflict resolution
"""
import os
import json
import asyncio
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path

from family.agent_registry import AgentRegistry, AgentProfile


@dataclass
class FamilyTask:
    """A task that can involve multiple family members"""
    id: str
    title: str
    description: str
    created_by: str  # user or agent_id
    assigned_to: List[str]  # agent IDs
    status: str  # 'pending', 'in_progress', 'review', 'completed', 'blocked'
    priority: int  # 1-5
    created_at: datetime
    updated_at: datetime
    subtasks: List[Dict] = field(default_factory=list)
    deliverables: List[str] = field(default_factory=list)
    family_meeting_notes: List[str] = field(default_factory=list)


class FamilyOrchestrator:
    """
    The family head of household
    - Delegates tasks to best-suited agents
    - Holds family meetings for complex tasks
    - Manages agent conflicts
    - Tracks overall family productivity
    """
    
    def __init__(self, db_path: str = "./memory/moltbot.db"):
        self.registry = AgentRegistry(db_path)
        self.active_tasks: Dict[str, FamilyTask] = {}
        self.db_path = Path(db_path)
        self._init_task_table()
        
    def _init_task_table(self):
        """Initialize family task tracking"""
        import sqlite3
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS family_tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT,
                created_by TEXT,
                assigned_to TEXT, -- JSON array of agent IDs
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 3,
                created_at TEXT,
                updated_at TEXT,
                subtasks TEXT, -- JSON
                deliverables TEXT, -- JSON array
                meeting_notes TEXT, -- JSON array
                metadata TEXT -- JSON
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def summon_family(self, task_description: str, priority: int = 3) -> FamilyTask:
        """
        Call a family meeting for a new task
        All agents discuss and divide the work
        """
        task_id = str(uuid.uuid4())
        now = datetime.now()
        
        # Create the task
        task = FamilyTask(
            id=task_id,
            title=task_description[:50] + "..." if len(task_description) > 50 else task_description,
            description=task_description,
            created_by='user',
            assigned_to=[],  # Will be filled after family meeting
            status='pending',
            priority=priority,
            created_at=now,
            updated_at=now
        )
        
        # Hold family meeting
        self._hold_family_meeting(task)
        
        # Store task
        self._save_task(task)
        self.active_tasks[task_id] = task
        
        return task
    
    def _hold_family_meeting(self, task: FamilyTask):
        """
        Simulate a family meeting where agents discuss the task
        Each agent suggests their role based on their specialties
        """
        family = self.registry.list_agents()
        meeting_log = []
        
        meeting_log.append(f"=== FAMILY MEETING: {task.title} ===")
        meeting_log.append(f"Called by: {task.created_by}")
        meeting_log.append(f"Priority: {task.priority}/5")
        meeting_log.append("")
        
        # Each agent proposes their contribution
        assignments = []
        
        for agent in family:
            contribution = self._agent_contribution_proposal(agent, task)
            meeting_log.append(f"[{agent.name}] {contribution}")
            
            # Nexus decides if this agent should be assigned
            if agent.role in ['diplomat']:
                meeting_log.append(f"[{agent.name}] I'll coordinate and document this project.")
                assignments.append(agent.id)
            elif agent.role in ['coder'] and 'code' in task.description.lower():
                meeting_log.append(f"[{agent.name}] This needs implementation - I'm in!")
                assignments.append(agent.id)
            elif agent.role in ['architect'] and any(x in task.description.lower() for x in ['design', 'architecture', 'system']):
                meeting_log.append(f"[{agent.name}] The structure must be sound. I'll design it.")
                assignments.append(agent.id)
            elif agent.role in ['analyst']:
                meeting_log.append(f"[{agent.name}] I'll verify requirements and test the solution.")
                assignments.append(agent.id)
            elif agent.role in ['creative']:
                meeting_log.append(f"[{agent.name}] I got some WILD ideas for this!")
                assignments.append(agent.id)
        
        meeting_log.append("")
        meeting_log.append(f"=== DECISION ===")
        meeting_log.append(f"Assigned agents: {len(assignments)}")
        meeting_log.append("Family meeting adjourned!")
        
        task.assigned_to = assignments
        task.family_meeting_notes = meeting_log
        task.status = 'in_progress'
        
        # Send summary to family chat
        self.registry.send_message(
            'nexus',
            f"Family meeting complete! Task '{task.title}' assigned to {len(assignments)} agents. Let's work together!",
            msg_type='task'
        )
    
    def _agent_contribution_proposal(self, agent: AgentProfile, task: FamilyTask) -> str:
        """Generate what each agent would say about a task"""
        proposals = {
            'kimi': [
                "I can code this up quick! What stack we using?",
                "Python time? You know I'm ready!",
                "Point me at the keyboard, fam!"
            ],
            'arcane': [
                "Before we begin, we must consider the patterns...",
                "The foundations determine everything. Let me architect this.",
                "A system is only as strong as its design."
            ],
            'sparks': [
                "WAIT what if we did it COMPLETELY DIFFERENT?!",
                "I have 47 ideas already! Hear me out...",
                "Boring solutions are for boring people! Let's get WEIRD!"
            ],
            'cipher': [
                "Have we defined the requirements? What are the constraints?",
                "I need to analyze the edge cases before we proceed.",
                "What's our success metric? How do we measure done?"
            ],
            'nexus': [
                "Let's make sure we're all aligned on the goal.",
                "Communication is key - I'll keep us organized.",
                "Every voice matters. What's everyone's take?"
            ]
        }
        
        import random
        return random.choice(proposals.get(agent.id, ["I'm ready to help!"]))
    
    def _save_task(self, task: FamilyTask):
        """Save task to database"""
        import sqlite3
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO family_tasks
            (id, title, description, created_by, assigned_to, status, priority,
             created_at, updated_at, subtasks, deliverables, meeting_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            task.id, task.title, task.description, task.created_by,
            json.dumps(task.assigned_to), task.status, task.priority,
            task.created_at.isoformat(), task.updated_at.isoformat(),
            json.dumps(task.subtasks), json.dumps(task.deliverables),
            json.dumps(task.family_meeting_notes)
        ))
        
        conn.commit()
        conn.close()
    
    def get_family_status(self) -> Dict:
        """Get overall family status"""
        family = self.registry.list_agents()
        
        return {
            'active_agents': len(family),
            'agent_names': [a.name for a in family],
            'active_tasks': len(self.active_tasks),
            'family_chat_messages': len(self.registry.get_chat_history(limit=1000)),
            'status': 'The family is thriving' if len(family) >= 4 else 'Family needs more members'
        }
    
    def print_family_status(self):
        """Print a nice family status report"""
        status = self.get_family_status()
        
        print("=" * 60)
        print("      MOLTBOT FAMILY COMPOUND - STATUS REPORT")
        print("=" * 60)
        print()
        print(f"Active Residents: {status['active_agents']}")
        print(f"Family Members: {', '.join(status['agent_names'])}")
        print(f"Active Tasks: {status['active_tasks']}")
        print(f"Family Chat Messages: {status['family_chat_messages']}")
        print()
        print(f"Status: {status['status']}")
        print()
        print("Recent Family Chat:")
        for msg in self.registry.get_chat_history(limit=3):
            print(f"  [{msg['sender_name']}] {msg['content'][:50]}...")
        print()
        print("=" * 60)


if __name__ == "__main__":
    print("[FAMILY] Initializing Family Orchestrator...")
    orchestrator = FamilyOrchestrator()
    
    # Print current status
    orchestrator.print_family_status()
    
    # Summon family for a task
    print("\n[FAMILY] Summoning family for new task...")
    print()
    
    task = orchestrator.summon_family(
        "Build a web scraper that extracts product prices from e-commerce sites",
        priority=4
    )
    
    print("\n[FAMILY] Meeting Transcript:")
    for note in task.family_meeting_notes:
        print(note)
    
    print(f"\n[FAMILY] Task '{task.title}' created!")
    print(f"  ID: {task.id}")
    print(f"  Status: {task.status}")
    print(f"  Assigned agents: {len(task.assigned_to)}")
    print(f"  Priority: {task.priority}/5")
    
    print("\n[DONE] Family orchestration system operational!")
