#!/usr/bin/env python3
"""
NMD - Neural Memory Dump System
===============================
Long-context memory with relevance-based retrieval.
.nmd files store compressed, vector-indexed memory states.
"""

import json
import hashlib
import time
import zlib
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Any, Iterator, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto
import asyncio
from collections import deque
try:
    import numpy as np
except ImportError:
    np = None  # Will use fallback implementations

class MemoryType(Enum):
    """Types of memory storage"""
    EPHEMERAL = auto()      # Short-term, high detail
    WORKING = auto()        # Current context window
    LONG_TERM = auto()      # Consolidated knowledge
    PROCEDURAL = auto()     # How-to knowledge
    EMOTIONAL = auto()      # Affective associations
    
class RelevanceScore:
    """Multi-factor relevance scoring"""
    def __init__(self):
        self.semantic: float = 0.0      # Content similarity
        self.recency: float = 0.0       # Time-based decay
        self.importance: float = 0.0    # Explicit importance
        self.frequency: float = 0.0     # Access patterns
        self.emotional: float = 0.0     # Affective relevance
    
    def composite(self, weights: Optional[Dict[str, float]] = None) -> float:
        """Calculate weighted composite score"""
        w = weights or {
            'semantic': 0.3,
            'recency': 0.2,
            'importance': 0.25,
            'frequency': 0.15,
            'emotional': 0.1
        }
        return (
            self.semantic * w['semantic'] +
            self.recency * w['recency'] +
            self.importance * w['importance'] +
            self.frequency * w['frequency'] +
            self.emotional * w['emotional']
        )

@dataclass
class MemoryNode:
    """Single memory unit - the atomic element of recall"""
    node_id: str
    content: str
    memory_type: MemoryType
    created_at: float
    last_accessed: float
    access_count: int
    importance: float  # 0.0-1.0, explicit importance
    context: Dict[str, Any]  # Surrounding context
    tags: List[str]
    emotional_markers: Dict[str, float]  # Affective state at creation
    associations: List[str]  # IDs of related memories
    source: str  # Where this came from
    
    # Vector embedding (compressed storage)
    embedding_hash: Optional[str] = None  # Hash of embedding for dedup
    
    def touch(self):
        """Mark as accessed"""
        self.last_accessed = time.time()
        self.access_count += 1

@dataclass  
class NMDSnapshot:
    """A point-in-time memory state - savable/loadable"""
    snapshot_id: str
    timestamp: float
    description: str
    memory_count: int
    compressed_data: bytes  # zlib compressed memory graph
    metadata: Dict[str, Any]
    
    def size_bytes(self) -> int:
        return len(self.compressed_data)
    
    def save(self, path: Path):
        """Save to .nmd file"""
        data = {
            'snapshot_id': self.snapshot_id,
            'timestamp': self.timestamp,
            'description': self.description,
            'memory_count': self.memory_count,
            'metadata': self.metadata,
            'compressed_data': self.compressed_data.hex()
        }
        path.write_text(json.dumps(data, indent=2))
    
    @classmethod
    def load(cls, path: Path) -> 'NMDSnapshot':
        """Load from .nmd file"""
        data = json.loads(path.read_text())
        return cls(
            snapshot_id=data['snapshot_id'],
            timestamp=data['timestamp'],
            description=data['description'],
            memory_count=data['memory_count'],
            compressed_data=bytes.fromhex(data['compressed_data']),
            metadata=data['metadata']
        )

class SemanticIndex:
    """
    Simple semantic indexing using word vectors.
    In production, replace with proper embeddings (OpenAI, sentence-transformers, etc)
    """
    
    def __init__(self, dimension: int = 128):
        self.dimension = dimension
        self.vectors: Dict[str, Any] = {}  # np.ndarray or List[float]
        self.word_index: Dict[str, int] = {}
    
    def _text_to_vector(self, text: str) -> Any:
        """Convert text to simple bag-of-words vector"""
        words = text.lower().split()
        if np:
            vec = np.zeros(self.dimension)
            for word in words:
                if word not in self.word_index:
                    self.word_index[word] = len(self.word_index) % self.dimension
                idx = self.word_index[word]
                vec[idx] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec /= norm
            return vec
        else:
            # Pure Python fallback
            vec = [0.0] * self.dimension
            for word in words:
                if word not in self.word_index:
                    self.word_index[word] = len(self.word_index) % self.dimension
                idx = self.word_index[word]
                vec[idx] += 1.0
            # Normalize
            norm = sum(x*x for x in vec) ** 0.5
            if norm > 0:
                vec = [x/norm for x in vec]
            return vec
    
    def add(self, node_id: str, text: str):
        """Index a memory node"""
        self.vectors[node_id] = self._text_to_vector(text)
    
    def search(self, query: str, top_k: int = 10) -> List[Tuple[str, float]]:
        """Find most similar nodes"""
        query_vec = self._text_to_vector(query)
        
        scores = []
        for node_id, vec in self.vectors.items():
            if np:
                similarity = np.dot(query_vec, vec)
            else:
                similarity = sum(a*b for a,b in zip(query_vec, vec))
            scores.append((node_id, float(similarity)))
        
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

class NMDMemory:
    """
    Neural Memory Dump System
    
    Features:
    - Hierarchical memory (ephemeral -> working -> long-term)
    - Relevance-based retrieval with multiple factors
    - .nmd file format for persistence
    - Long-context management with intelligent truncation
    """
    
    NMD_DIR = Path("./chimera_v2/memory/nmd")
    
    def __init__(self, agent_id: str, max_context_tokens: int = 8000):
        self.agent_id = agent_id
        self.max_context_tokens = max_context_tokens
        
        # Memory storage by type
        self.ephemeral: deque[MemoryNode] = deque(maxlen=100)  # Recent only
        self.working: Dict[str, MemoryNode] = {}  # Current session
        self.long_term: Dict[str, MemoryNode] = {}  # Persistent
        self.procedural: Dict[str, MemoryNode] = {}  # Skills/knowledge
        
        # Semantic index for retrieval
        self.index = SemanticIndex()
        
        # Access patterns for frequency scoring
        self.access_history: deque[str] = deque(maxlen=1000)
        
        # Ensure storage exists
        self.NMD_DIR.mkdir(parents=True, exist_ok=True)
        
        # Load existing if present
        self._load_latest()
    
    # =========================================================================
    # MEMORY CREATION
    # =========================================================================
    
    def add(self, content: str, memory_type: MemoryType = MemoryType.WORKING,
            importance: float = 0.5, context: Optional[Dict] = None,
            tags: Optional[List[str]] = None, source: str = "unknown") -> str:
        """
        Add new memory to the system
        """
        node_id = hashlib.sha256(
            f"{content}:{time.time()}".encode()
        ).hexdigest()[:16]
        
        node = MemoryNode(
            node_id=node_id,
            content=content,
            memory_type=memory_type,
            created_at=time.time(),
            last_accessed=time.time(),
            access_count=1,
            importance=importance,
            context=context or {},
            tags=tags or [],
            emotional_markers={},
            associations=[],
            source=source
        )
        
        # Store by type
        if memory_type == MemoryType.EPHEMERAL:
            self.ephemeral.append(node)
        elif memory_type == MemoryType.WORKING:
            self.working[node_id] = node
        elif memory_type == MemoryType.LONG_TERM:
            self.long_term[node_id] = node
        elif memory_type == MemoryType.PROCEDURAL:
            self.procedural[node_id] = node
        
        # Index for retrieval
        self.index.add(node_id, content)
        
        return node_id
    
    # =========================================================================
    # RELEVANCE-BASED RETRIEVAL
    # =========================================================================
    
    def recall(self, query: str, context: Optional[str] = None,
               max_tokens: Optional[int] = None, 
               memory_types: Optional[List[MemoryType]] = None) -> List[MemoryNode]:
        """
        Intelligent memory recall based on relevance
        
        Algorithm:
        1. Semantic similarity search
        2. Calculate multi-factor relevance scores
        3. Rank and filter by token budget
        4. Return most relevant memories
        """
        max_tokens = max_tokens or self.max_context_tokens
        memory_types = memory_types or [MemoryType.WORKING, MemoryType.LONG_TERM]
        
        # Get all candidate memories
        candidates: List[MemoryNode] = []
        if MemoryType.EPHEMERAL in memory_types:
            candidates.extend(self.ephemeral)
        if MemoryType.WORKING in memory_types:
            candidates.extend(self.working.values())
        if MemoryType.LONG_TERM in memory_types:
            candidates.extend(self.long_term.values())
        if MemoryType.PROCEDURAL in memory_types:
            candidates.extend(self.procedural.values())
        
        # Semantic search for initial ranking
        semantic_matches = self.index.search(query, top_k=50)
        semantic_scores = {node_id: score for node_id, score in semantic_matches}
        
        # Calculate full relevance for each candidate
        scored_memories: List[Tuple[float, MemoryNode]] = []
        now = time.time()
        
        for node in candidates:
            score = RelevanceScore()
            
            # Semantic similarity
            score.semantic = semantic_scores.get(node.node_id, 0.0)
            
            # Recency decay (exponential)
            import math
            age_hours = (now - node.created_at) / 3600
            score.recency = math.exp(-age_hours / 24)  # 24-hour half-life
            
            # Explicit importance
            score.importance = node.importance
            
            # Access frequency (normalized)
            score.frequency = min(1.0, node.access_count / 10)
            
            # Emotional relevance (if context provides emotional cues)
            if context and node.emotional_markers:
                # Simple matching for now
                score.emotional = 0.5
            
            composite = score.composite()
            scored_memories.append((composite, node))
        
        # Sort by relevance
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        
        # Select memories within token budget
        selected = []
        total_tokens = 0
        
        for score, node in scored_memories:
            # Rough token estimation (4 chars per token)
            node_tokens = len(node.content) // 4
            
            if total_tokens + node_tokens > max_tokens:
                break
            
            node.touch()
            selected.append(node)
            total_tokens += node_tokens
        
        # Record access
        for node in selected:
            self.access_history.append(node.node_id)
        
        return selected
    
    def recall_chain(self, seed_query: str, depth: int = 3) -> List[List[MemoryNode]]:
        """
        Recall chains of associated memories
        Returns list of memory chains, each chain is a connected sequence
        """
        chains = []
        
        # Start with initial recall
        seeds = self.recall(seed_query, max_tokens=2000)
        
        for seed in seeds[:3]:  # Top 3 seeds
            chain = [seed]
            current = seed
            
            for _ in range(depth - 1):
                # Follow associations
                if current.associations:
                    next_id = current.associations[0]
                    next_node = (self.working.get(next_id) or 
                                self.long_term.get(next_id))
                    if next_node:
                        chain.append(next_node)
                        current = next_node
                    else:
                        break
                else:
                    # Find semantically similar
                    related = self.recall(current.content, max_tokens=1000)
                    if related and related[0].node_id != current.node_id:
                        chain.append(related[0])
                        current = related[0]
                    else:
                        break
            
            chains.append(chain)
        
        return chains
    
    # =========================================================================
    # CONTEXT BUILDING
    # =========================================================================
    
    def build_context_window(self, current_query: str, 
                            available_tokens: int = 6000) -> str:
        """
        Build optimal context window for LLM
        Selects memories to maximize relevance within token budget
        """
        # Always include recent ephemeral memories
        recent = list(self.ephemeral)[-10:]
        recent_tokens = sum(len(m.content) // 4 for m in recent)
        
        # Remaining budget for relevant memories
        remaining_tokens = available_tokens - recent_tokens - 500  # 500 buffer
        
        # Recall relevant memories
        relevant = self.recall(current_query, max_tokens=remaining_tokens)
        
        # Build context string
        context_parts = []
        
        # Add system context
        context_parts.append("[SYSTEM CONTEXT]")
        context_parts.append(f"Agent ID: {self.agent_id}")
        context_parts.append(f"Current time: {datetime.now().isoformat()}")
        context_parts.append("")
        
        # Add procedural knowledge if relevant
        procedural = [m for m in self.procedural.values() 
                     if any(t in current_query.lower() for t in m.tags)]
        if procedural:
            context_parts.append("[PROCEDURAL KNOWLEDGE]")
            for m in procedural[:3]:
                context_parts.append(f"- {m.content}")
            context_parts.append("")
        
        # Add relevant long-term memories
        if relevant:
            context_parts.append("[RELEVANT MEMORIES]")
            for m in relevant[:10]:
                age = "just now" if time.time() - m.created_at < 60 else \
                      f"{(time.time() - m.created_at)/3600:.1f}h ago"
                context_parts.append(f"[{age}] {m.content}")
            context_parts.append("")
        
        # Add recent ephemeral
        if recent:
            context_parts.append("[RECENT CONTEXT]")
            for m in recent[-5:]:
                context_parts.append(f"- {m.content}")
            context_parts.append("")
        
        return "\n".join(context_parts)
    
    # =========================================================================
    # NMD FILE OPERATIONS
    # =========================================================================
    
    def create_snapshot(self, description: str = "") -> NMDSnapshot:
        """
        Create a saveable memory snapshot
        """
        snapshot_id = f"NMD_{hashlib.sha256(str(time.time()).encode()).hexdigest()[:12].upper()}"
        
        # Serialize all memories
        all_memories = {
            'ephemeral': [asdict(m) for m in self.ephemeral],
            'working': {k: asdict(v) for k, v in self.working.items()},
            'long_term': {k: asdict(v) for k, v in self.long_term.items()},
            'procedural': {k: asdict(v) for k, v in self.procedural.items()},
        }
        
        # Compress
        data = pickle.dumps(all_memories)
        compressed = zlib.compress(data, level=9)
        
        snapshot = NMDSnapshot(
            snapshot_id=snapshot_id,
            timestamp=time.time(),
            description=description or f"Snapshot at {datetime.now().isoformat()}",
            memory_count=(len(self.ephemeral) + len(self.working) + 
                         len(self.long_term) + len(self.procedural)),
            compressed_data=compressed,
            metadata={
                'agent_id': self.agent_id,
                'version': '2.0',
                'compression': 'zlib'
            }
        )
        
        return snapshot
    
    def save_nmd(self, filename: Optional[str] = None, description: str = "") -> Path:
        """
        Save memory state to .nmd file
        """
        snapshot = self.create_snapshot(description)
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{self.agent_id}_{timestamp}.nmd"
        
        if not filename.endswith('.nmd'):
            filename += '.nmd'
        
        path = self.NMD_DIR / filename
        snapshot.save(path)
        
        return path
    
    def load_nmd(self, filename: str):
        """
        Load memory state from .nmd file
        """
        path = self.NMD_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"NMD file not found: {path}")
        
        snapshot = NMDSnapshot.load(path)
        
        # Decompress
        data = zlib.decompress(snapshot.compressed_data)
        all_memories = pickle.loads(data)
        
        # Restore
        self.ephemeral = deque([MemoryNode(**m) for m in all_memories['ephemeral']], 
                              maxlen=100)
        self.working = {k: MemoryNode(**v) for k, v in all_memories['working'].items()}
        self.long_term = {k: MemoryNode(**v) for k, v in all_memories['long_term'].items()}
        self.procedural = {k: MemoryNode(**v) for k, v in all_memories['procedural'].items()}
        
        # Rebuild index
        for memory_dict in [self.working, self.long_term, self.procedural]:
            for node in memory_dict.values():
                self.index.add(node.node_id, node.content)
        
        return snapshot
    
    def _load_latest(self):
        """Auto-load most recent NMD if exists"""
        nmd_files = sorted(self.NMD_DIR.glob("*.nmd"), key=lambda p: p.stat().st_mtime)
        if nmd_files:
            try:
                self.load_nmd(nmd_files[-1].name)
                print(f"[NMD] Loaded {nmd_files[-1].name}")
            except Exception as e:
                print(f"[NMD] Failed to load latest: {e}")
    
    # =========================================================================
    # CONSOLIDATION
    # =========================================================================
    
    def consolidate(self):
        """
        Move important working memories to long-term
        Called periodically or when working memory is full
        """
        to_consolidate = []
        
        for node_id, node in list(self.working.items()):
            # Criteria for consolidation
            if (node.importance > 0.6 or 
                node.access_count > 3 or
                (time.time() - node.created_at) > 3600):
                to_consolidate.append(node_id)
        
        for node_id in to_consolidate:
            node = self.working.pop(node_id)
            node.memory_type = MemoryType.LONG_TERM
            self.long_term[node_id] = node
        
        return len(to_consolidate)
    
    def forget(self, node_id: str) -> bool:
        """
        Explicitly forget a memory
        """
        for storage in [self.working, self.long_term, self.procedural]:
            if node_id in storage:
                del storage[node_id]
                return True
        return False
