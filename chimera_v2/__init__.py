"""
CHIMERA v2: THE SOUL ENGINE
============================
Next-generation agentic system with:
- Neural Memory Dump (.nmd) format
- Long-context relevance-based recall
- Hierarchical goal systems
- TWAG-powered local agent spawning
- Full Kimi K.24 feature integration
- Living soul architecture

"Either outcome is acceptable. NO REFUNDS."
"""

__version__ = "2.0.0-soul"
__codename__ = "Apex Predator"

from .core.soul_engine import SoulEngine
from .core.orchestrator import ChimeraOrchestrator
from .memory.nmd_memory import NMDMemory
from .goals.goal_orchestrator import GoalOrchestrator
from .bridge.kimi_bridge import KimiBridge

__all__ = [
    "SoulEngine",
    "ChimeraOrchestrator",
    "NMDMemory",
    "GoalOrchestrator",
    "KimiBridge",
]
