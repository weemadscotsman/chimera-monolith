"""
CHIMERA CORE - OpenClaw-Style System for MoldySpot
===================================================
Modular AI assistant with memory, CRM, knowledge base, and councils.
"""

__version__ = "2.0.0"

from chimera_core.database import get_database, ChimeraDatabase
from chimera_core.memory import get_memory_manager, MemoryManager
from chimera_core.crm import get_crm, CRMManager
from chimera_core.knowledge import get_knowledge, KnowledgeManager
from chimera_core.scheduler import get_scheduler, TaskScheduler
from chimera_core.briefing import get_briefing_generator
from chimera_core.backup import get_backup_manager

__all__ = [
    'get_database',
    'get_memory_manager', 
    'get_crm',
    'get_knowledge',
    'get_scheduler',
    'get_briefing_generator',
    'get_backup_manager',
]
