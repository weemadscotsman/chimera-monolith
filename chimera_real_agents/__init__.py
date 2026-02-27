"""
CHIMERA REAL MULTI-AGENT SYSTEM
===============================
No more edemoo. No more mocks. This is the real thing.

Core Components:
- AgentMesh: Inter-agent communication bus
- AgentWorker: Real independent agent processes
- MultiAgentOrchestrator: Coordinates the swarm
- CapabilityRouter: Routes tasks to agents by skill
"""

__version__ = "3.0.0"
__status__ = "REAL"

from .core.orchestrator import MultiAgentOrchestrator
from .core.worker_agent import AgentWorker
from .mesh.message_bus import AgentMesh
from .spawner.process_spawner import RealAgentSpawner

__all__ = [
    "MultiAgentOrchestrator",
    "AgentWorker", 
    "AgentMesh",
    "RealAgentSpawner",
]
