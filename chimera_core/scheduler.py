"""
CHIMERA SCHEDULER
=================
Cron-like task scheduler for automated nightly/daily/weekly tasks.
"""

import json
import asyncio
import threading
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import time


@dataclass
class ScheduledTask:
    """A scheduled task"""
    id: str
    name: str
    schedule: str  # cron-like: "0 3 * * *" or interval: "every 5 minutes"
    function: str  # Name of function to call
    params: Dict[str, Any]
    last_run: str = None
    next_run: str = None
    run_count: int = 0
    enabled: bool = True
    last_result: str = None
    last_error: str = None


class TaskScheduler:
    """
    Cron-like task scheduler.
    Supports cron expressions and simple intervals.
    """
    
    def __init__(self):
        self.tasks: Dict[str, ScheduledTask] = {}
        self.functions: Dict[str, Callable] = {}
        self.running = False
        self.thread = None
        self.scheduler_dir = Path("./chimera_data/scheduler")
        self.scheduler_dir.mkdir(parents=True, exist_ok=True)
        self.tasks_file = self.scheduler_dir / "tasks.json"
        
        # Register built-in tasks
        self._register_builtin_tasks()
        
        # Load saved tasks
        self._load_tasks()
    
    def _register_builtin_tasks(self):
        """Register built-in task functions"""
        self.functions['memory_synthesis'] = self._task_memory_synthesis
        self.functions['crm_health_update'] = self._task_crm_health_update
        self.functions['business_council'] = self._task_business_council
        self.functions['daily_briefing'] = self._task_daily_briefing
        self.functions['backup_databases'] = self._task_backup_databases
        self.functions['log_rotation'] = self._task_log_rotation
        self.functions['stale_contact_check'] = self._task_stale_contact_check
        self.functions['knowledge_digest'] = self._task_knowledge_digest
    
    def register_function(self, name: str, func: Callable):
        """Register a custom task function"""
        self.functions[name] = func
    
    def add_task(self, name: str, schedule: str, function: str, 
                 params: Dict = None, enabled: bool = True) -> str:
        """
        Add a scheduled task.
        
        Schedule formats:
        - Cron: "0 3 * * *" (3 AM daily)
        - Interval: "every 5 minutes", "every 1 hour"
        - Specific: "daily at 9:00", "weekly on sunday at 10:00"
        """
        import hashlib
        task_id = hashlib.md5(f"{name}:{schedule}".encode()).hexdigest()[:12]
        
        task = ScheduledTask(
            id=task_id,
            name=name,
            schedule=schedule,
            function=function,
            params=params or {},
            enabled=enabled
        )
        
        # Calculate next run
        task.next_run = self._calculate_next_run(schedule)
        
        self.tasks[task_id] = task
        self._save_tasks()
        
        return task_id
    
    def remove_task(self, task_id: str):
        """Remove a scheduled task"""
        if task_id in self.tasks:
            del self.tasks[task_id]
            self._save_tasks()
    
    def enable_task(self, task_id: str):
        """Enable a task"""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = True
            self._save_tasks()
    
    def disable_task(self, task_id: str):
        """Disable a task"""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = False
            self._save_tasks()
    
    def _calculate_next_run(self, schedule: str) -> str:
        """Calculate next run time from schedule string"""
        now = datetime.now()
        schedule = schedule.lower().strip()
        
        # Parse schedule
        if schedule.startswith("every "):
            # Interval format: "every 5 minutes"
            parts = schedule.replace("every ", "").split()
            if len(parts) >= 2:
                amount = int(parts[0])
                unit = parts[1].rstrip('s')  # Remove plural 's'
                
                if unit == "minute":
                    next_time = now + timedelta(minutes=amount)
                elif unit == "hour":
                    next_time = now + timedelta(hours=amount)
                elif unit == "day":
                    next_time = now + timedelta(days=amount)
                else:
                    next_time = now + timedelta(hours=1)
            else:
                next_time = now + timedelta(hours=1)
        
        elif "daily at" in schedule:
            # Daily at specific time: "daily at 9:00"
            time_str = schedule.replace("daily at ", "").strip()
            try:
                hour, minute = map(int, time_str.split(':'))
                next_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if next_time <= now:
                    next_time += timedelta(days=1)
            except:
                next_time = now + timedelta(days=1)
        
        elif "weekly on" in schedule:
            # Weekly: "weekly on sunday at 10:00"
            days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
            try:
                parts = schedule.replace("weekly on ", "").split(" at ")
                day_name = parts[0].strip()
                time_str = parts[1].strip() if len(parts) > 1 else "9:00"
                
                target_day = days.index(day_name)
                hour, minute = map(int, time_str.split(':'))
                
                # Find next occurrence
                days_ahead = target_day - now.weekday()
                if days_ahead <= 0:
                    days_ahead += 7
                
                next_time = now + timedelta(days=days_ahead)
                next_time = next_time.replace(hour=hour, minute=minute, second=0, microsecond=0)
            except:
                next_time = now + timedelta(days=7)
        
        else:
            # Try to parse as simple cron-like: "0 3 * * *"
            try:
                parts = schedule.split()
                if len(parts) >= 2:
                    minute = int(parts[0])
                    hour = int(parts[1])
                    next_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    if next_time <= now:
                        next_time += timedelta(days=1)
                else:
                    next_time = now + timedelta(hours=1)
            except:
                next_time = now + timedelta(hours=1)
        
        return next_time.isoformat()
    
    def _should_run(self, task: ScheduledTask) -> bool:
        """Check if task should run now"""
        if not task.enabled:
            return False
        
        if not task.next_run:
            task.next_run = self._calculate_next_run(task.schedule)
            return False
        
        next_run = datetime.fromisoformat(task.next_run)
        return datetime.now() >= next_run
    
    def _run_task(self, task: ScheduledTask):
        """Execute a task"""
        print(f"[SCHEDULER] Running task: {task.name}")
        
        func = self.functions.get(task.function)
        if not func:
            task.last_error = f"Function '{task.function}' not found"
            return
        
        try:
            # Run the function
            result = func(**task.params)
            
            task.last_run = datetime.now().isoformat()
            task.run_count += 1
            task.last_result = str(result)[:200] if result else "OK"
            task.last_error = None
            
            # Calculate next run
            task.next_run = self._calculate_next_run(task.schedule)
            
            print(f"[SCHEDULER] Task '{task.name}' completed successfully")
            
        except Exception as e:
            task.last_error = str(e)[:200]
            task.last_run = datetime.now().isoformat()
            print(f"[SCHEDULER] Task '{task.name}' failed: {e}")
    
    def run_pending(self):
        """Run all pending tasks"""
        for task in self.tasks.values():
            if self._should_run(task):
                self._run_task(task)
        
        self._save_tasks()
    
    def start(self):
        """Start the scheduler in background thread"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.thread.start()
        print("[SCHEDULER] Started background scheduler")
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("[SCHEDULER] Stopped")
    
    def _scheduler_loop(self):
        """Main scheduler loop"""
        while self.running:
            try:
                self.run_pending()
            except Exception as e:
                print(f"[SCHEDULER] Error in loop: {e}")
            
            # Sleep for 1 minute between checks
            time.sleep(60)
    
    def _save_tasks(self):
        """Save tasks to file"""
        tasks_data = {}
        for task_id, task in self.tasks.items():
            tasks_data[task_id] = {
                'id': task.id,
                'name': task.name,
                'schedule': task.schedule,
                'function': task.function,
                'params': task.params,
                'last_run': task.last_run,
                'next_run': task.next_run,
                'run_count': task.run_count,
                'enabled': task.enabled,
                'last_result': task.last_result,
                'last_error': task.last_error
            }
        
        self.tasks_file.write_text(json.dumps(tasks_data, indent=2))
    
    def _load_tasks(self):
        """Load tasks from file"""
        if not self.tasks_file.exists():
            self._setup_default_tasks()
            return
        
        try:
            tasks_data = json.loads(self.tasks_file.read_text())
            for task_id, data in tasks_data.items():
                task = ScheduledTask(
                    id=data['id'],
                    name=data['name'],
                    schedule=data['schedule'],
                    function=data['function'],
                    params=data.get('params', {}),
                    last_run=data.get('last_run'),
                    next_run=data.get('next_run'),
                    run_count=data.get('run_count', 0),
                    enabled=data.get('enabled', True),
                    last_result=data.get('last_result'),
                    last_error=data.get('last_error')
                )
                self.tasks[task_id] = task
        except Exception as e:
            print(f"[SCHEDULER] Error loading tasks: {e}")
            self._setup_default_tasks()
    
    def _setup_default_tasks(self):
        """Set up default scheduled tasks"""
        defaults = [
            ("Memory Synthesis", "weekly on sunday at 2:00", "memory_synthesis", {}),
            ("CRM Health Update", "daily at 3:00", "crm_health_update", {}),
            ("Business Council", "daily at 4:00", "business_council", {}),
            ("Daily Briefing", "daily at 8:00", "daily_briefing", {}),
            ("Database Backup", "every 6 hours", "backup_databases", {}),
            ("Log Rotation", "weekly on monday at 1:00", "log_rotation", {}),
            ("Stale Contact Check", "weekly on wednesday at 10:00", "stale_contact_check", {}),
            ("Knowledge Digest", "daily at 21:00", "knowledge_digest", {}),
        ]
        
        for name, schedule, func, params in defaults:
            self.add_task(name, schedule, func, params)
        
        print(f"[SCHEDULER] Set up {len(defaults)} default tasks")
    
    def get_status(self) -> Dict:
        """Get scheduler status"""
        return {
            'running': self.running,
            'total_tasks': len(self.tasks),
            'enabled_tasks': len([t for t in self.tasks.values() if t.enabled]),
            'tasks': [
                {
                    'id': t.id,
                    'name': t.name,
                    'schedule': t.schedule,
                    'enabled': t.enabled,
                    'last_run': t.last_run,
                    'next_run': t.next_run,
                    'run_count': t.run_count,
                    'last_error': t.last_error
                }
                for t in self.tasks.values()
            ]
        }
    
    # ===================================================================
    # BUILT-IN TASK FUNCTIONS
    # ===================================================================
    
    def _task_memory_synthesis(self):
        """Weekly memory synthesis"""
        from chimera_core.memory import get_memory_manager
        memory = get_memory_manager()
        summary = memory.weekly_synthesis()
        return f"Processed {summary['total_conversations']} conversations"
    
    def _task_crm_health_update(self):
        """Update CRM health scores"""
        from chimera_core.crm import get_crm
        crm = get_crm()
        crm.update_health_scores()
        return "Health scores updated"
    
    def _task_business_council(self):
        """Run business council analysis"""
        from chimera_core.councils.business_council import get_business_council
        council = get_business_council()
        report = council.run_council()
        return f"Generated {len(report.merged_recommendations)} recommendations"
    
    def _task_daily_briefing(self):
        """Generate and send daily briefing"""
        from chimera_core.briefing import get_briefing_generator
        briefing = get_briefing_generator()
        return briefing.generate_and_send()
    
    def _task_backup_databases(self):
        """Backup all databases"""
        from chimera_core.backup import get_backup_manager
        backup = get_backup_manager()
        return backup.run_backup()
    
    def _task_log_rotation(self):
        """Rotate old logs"""
        from chimera_core.database import get_database
        db = get_database()
        # Keep only last 30 days of logs
        with sqlite3.connect(str(db.db_path)) as conn:
            conn.execute("""
                DELETE FROM system_logs 
                WHERE julianday('now') - julianday(created_at) > 30
            """)
            conn.commit()
        return "Old logs cleaned up"
    
    def _task_stale_contact_check(self):
        """Check for stale contacts"""
        from chimera_core.crm import get_crm
        crm = get_crm()
        stale = crm.get_stale_contacts(days=30)
        return f"Found {len(stale)} stale contacts"
    
    def _task_knowledge_digest(self):
        """Generate knowledge digest"""
        from chimera_core.knowledge import get_knowledge
        knowledge = get_knowledge()
        stats = knowledge.get_stats()
        return f"Knowledge base: {stats['total_items']} items"


# Singleton
_scheduler = None

def get_scheduler() -> TaskScheduler:
    """Get scheduler singleton"""
    global _scheduler
    if _scheduler is None:
        _scheduler = TaskScheduler()
    return _scheduler
