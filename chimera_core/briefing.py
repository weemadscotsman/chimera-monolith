"""
CHIMERA DAILY BRIEFING
======================
Morning digest compiling CRM, tasks, calendar, and knowledge.
"""

from datetime import datetime, timedelta
from typing import Dict, List

from chimera_core.database import get_database
from chimera_core.crm import get_crm
from chimera_core.knowledge import get_knowledge


class BriefingGenerator:
    """Generates daily morning briefings"""
    
    def __init__(self):
        self.db = get_database()
        self.crm = get_crm()
        self.knowledge = get_knowledge()
    
    def generate(self) -> str:
        """Generate daily briefing"""
        today = datetime.now()
        yesterday = today - timedelta(days=1)
        
        sections = []
        
        # Header
        sections.append(f"📅 *DAILY BRIEFING - {today.strftime('%A, %B %d')}*\n")
        
        # 1. Overnight Activity
        sections.append("*🌙 OVERNIGHT ACTIVITY*")
        stats = self.db.get_stats()
        sections.append(f"• {stats.get('contacts', 0)} total contacts")
        sections.append(f"• {stats.get('knowledge', 0)} knowledge items")
        sections.append(f"• {stats.get('pending_tasks', 0)} pending tasks\n")
        
        # 2. Today's Schedule (placeholder)
        sections.append("*📆 TODAY'S SCHEDULE*")
        sections.append("• Check your calendar for meetings")
        sections.append("• Review pending action items\n")
        
        # 3. Action Items
        sections.append("*⚡ PRIORITY ACTIONS*")
        pending = self.db.get_action_items(status='pending', limit=5)
        if pending:
            for i, task in enumerate(pending[:3], 1):
                sections.append(f"{i}. {task.get('title', 'Task')}")
        else:
            sections.append("No urgent actions - you're caught up! 🎉")
        sections.append("")
        
        # 4. Stale Contacts
        stale = self.crm.get_stale_contacts(days=14)
        if stale:
            sections.append(f"*👥 FOLLOW-UP REMINDER*")
            sections.append(f"You have {len(stale)} contacts needing attention\n")
        
        # 5. Knowledge Summary
        recent_kb = self.knowledge.get_recent(days=1)
        if recent_kb:
            sections.append(f"*📚 KNOWLEDGE ({len(recent_kb)} new items)*")
            for item in recent_kb[:3]:
                title = item.get('title', 'Untitled')[:50]
                sections.append(f"• {title}...")
            sections.append("")
        
        # 6. Business Council Summary
        sections.append("*💡 BUSINESS INSIGHT*")
        sections.append("Run /council for latest recommendations\n")
        
        return "\n".join(sections)
    
    def generate_and_send(self) -> str:
        """Generate and 'send' briefing (returns for now)"""
        briefing = self.generate()
        # In production, this would send to Telegram/Slack
        return briefing


# Singleton
_briefing = None

def get_briefing_generator():
    global _briefing
    if _briefing is None:
        _briefing = BriefingGenerator()
    return _briefing
