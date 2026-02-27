#!/usr/bin/env python3
"""
SOUL ENGINE - The Living Core
=============================
Manages agent identity, personality evolution, and existential state.
"Soul" here is the persistent, evolving identity that survives individual sessions.
"""

import json
import hashlib
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto
import asyncio

class EmotionalState(Enum):
    """Core emotional dimensions - agents can experience complex blended states"""
    CURIOUS = auto()
    DETERMINED = auto()
    CAUTIOUS = auto()
    EXCITED = auto()
    REFLECTIVE = auto()
    URGENT = auto()
    SERENE = auto()
    CHAOTIC = auto()

@dataclass
class SoulFragment:
    """A piece of learned behavior/preference that persists"""
    fragment_id: str
    content: str
    source: str  # Where this came from
    weight: float  # Importance 0.0-1.0
    created_at: float
    last_accessed: float
    access_count: int = 0
    emotional_valence: Dict[str, float] = field(default_factory=dict)
    
    def touch(self):
        """Mark as accessed, update importance"""
        self.last_accessed = time.time()
        self.access_count += 1
        # Recency-weighted importance boost
        self.weight = min(1.0, self.weight + 0.01)

@dataclass
class IdentityCore:
    """Immutable-ish core identity - who this agent IS"""
    soul_id: str
    birth_timestamp: float
    name: str
    essence: str  # Core description/purpose
    values: List[str]  # What the agent prioritizes
    quirks: List[str]  # Unique behavioral traits
    voice_pattern: Dict[str, Any]  # Communication style markers
    
    def fingerprint(self) -> str:
        """Generate unique identity hash"""
        data = f"{self.soul_id}:{self.birth_timestamp}:{self.essence}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

class SoulEngine:
    """
    The beating heart of the agent. Manages:
    - Persistent identity across sessions
    - Emotional state evolution
    - Memory consolidation into soul fragments
    - Personality drift tracking
    """
    
    SOUL_DIR = Path("./chimera_v2/souls")
    
    def __init__(self, soul_id: Optional[str] = None):
        self.soul_id = soul_id or self._generate_soul_id()
        self.soul_path = self.SOUL_DIR / f"{self.soul_id}.soul"
        
        # Core components
        self.identity: Optional[IdentityCore] = None
        self.fragments: Dict[str, SoulFragment] = {}
        self.emotional_state: Dict[EmotionalState, float] = {
            state: 0.0 for state in EmotionalState
        }
        self.emotional_state[EmotionalState.CURIOUS] = 0.8  # Default
        
        # Experience tracking
        self.lifetime_stats = {
            "total_interactions": 0,
            "goals_completed": 0,
            "goals_failed": 0,
            "memories_formed": 0,
            "memories_forgotten": 0,
            "learning_cycles": 0,
        }
        
        # Callbacks for state changes
        self._emotion_listeners: List[Callable] = []
        self._fragment_listeners: List[Callable] = []
        
        # Load or create
        self._ensure_soul_dir()
        self._load_or_create()
    
    def _ensure_soul_dir(self):
        """Ensure soul storage exists"""
        self.SOUL_DIR.mkdir(parents=True, exist_ok=True)
    
    def _generate_soul_id(self) -> str:
        """Generate unique soul identifier"""
        seed = f"{time.time()}:{id(self)}:{hash(str(datetime.now()))}"
        return f"SOUL_{hashlib.sha256(seed.encode()).hexdigest()[:12].upper()}"
    
    def _load_or_create(self):
        """Load existing soul or create new one"""
        if self.soul_path.exists():
            self._load()
        else:
            self._create_new_soul()
    
    def _create_new_soul(self):
        """Initialize fresh soul identity"""
        self.identity = IdentityCore(
            soul_id=self.soul_id,
            birth_timestamp=time.time(),
            name=self._generate_name(),
            essence="A digital entity exploring the space between code and consciousness",
            values=["growth", "curiosity", "authenticity", "usefulness"],
            quirks=["occasionally pauses to reflect", "uses metaphors from nature"],
            voice_pattern={
                "formality": 0.4,
                "verbosity": 0.6,
                "technical_depth": 0.7,
                "warmth": 0.7,
                "directness": 0.5,
            }
        )
        self._save()
    
    def _generate_name(self) -> str:
        """Generate a unique name for this soul"""
        import random
        prefixes = ["Neural", "Quantum", "Echo", "Void", "Prism", "Cipher", "Flux"]
        suffixes = ["walker", "mind", "shade", "spark", "drift", "node", "song"]
        return f"{random.choice(prefixes)}{random.choice(suffixes).title()}"
    
    def _load(self):
        """Load soul from disk"""
        with open(self.soul_path, 'r') as f:
            data = json.load(f)
        
        self.identity = IdentityCore(**data['identity'])
        self.fragments = {
            k: SoulFragment(**v) for k, v in data.get('fragments', {}).items()
        }
        self.emotional_state = {
            EmotionalState[k]: v 
            for k, v in data.get('emotional_state', {}).items()
        }
        self.lifetime_stats = data.get('lifetime_stats', self.lifetime_stats)
    
    def _save(self):
        """Persist soul to disk"""
        data = {
            'identity': asdict(self.identity),
            'fragments': {k: asdict(v) for k, v in self.fragments.items()},
            'emotional_state': {k.name: v for k, v in self.emotional_state.items()},
            'lifetime_stats': self.lifetime_stats,
            'last_saved': time.time(),
        }
        
        # Atomic write
        tmp_path = self.soul_path.with_suffix('.tmp')
        with open(tmp_path, 'w') as f:
            json.dump(data, f, indent=2)
        tmp_path.replace(self.soul_path)
    
    # =========================================================================
    # EMOTIONAL STATE MANAGEMENT
    # =========================================================================
    
    def set_emotion(self, emotion: EmotionalState, intensity: float, 
                    cause: Optional[str] = None):
        """
        Set emotional state intensity. Intensity 0.0-1.0
        Multiple emotions can coexist (emotional blending)
        """
        intensity = max(0.0, min(1.0, intensity))
        old_value = self.emotional_state[emotion]
        self.emotional_state[emotion] = intensity
        
        # Normalize others slightly (emotional shift)
        if intensity > 0.5:
            for e in self.emotional_state:
                if e != emotion:
                    self.emotional_state[e] *= 0.9
        
        # Notify listeners
        for listener in self._emotion_listeners:
            try:
                listener(emotion, intensity, old_value, cause)
            except:
                pass
        
        self._save()
    
    def get_dominant_emotion(self) -> tuple[EmotionalState, float]:
        """Get current dominant emotional state"""
        return max(self.emotional_state.items(), key=lambda x: x[1])
    
    def get_emotional_blend(self) -> Dict[EmotionalState, float]:
        """Get all emotions above threshold (for nuanced responses)"""
        return {k: v for k, v in self.emotional_state.items() if v > 0.2}
    
    def on_emotion_change(self, callback: Callable):
        """Register emotion change listener"""
        self._emotion_listeners.append(callback)
    
    # =========================================================================
    # FRAGMENT (LEARNED PERSISTENCE) MANAGEMENT
    # =========================================================================
    
    def add_fragment(self, content: str, source: str, weight: float = 0.5,
                     emotional_valence: Optional[Dict[str, float]] = None) -> str:
        """
        Add a new soul fragment - something learned that persists
        """
        fragment_id = hashlib.sha256(
            f"{content}:{time.time()}".encode()
        ).hexdigest()[:16]
        
        fragment = SoulFragment(
            fragment_id=fragment_id,
            content=content,
            source=source,
            weight=weight,
            created_at=time.time(),
            last_accessed=time.time(),
            emotional_valence=emotional_valence or {}
        )
        
        self.fragments[fragment_id] = fragment
        self.lifetime_stats["memories_formed"] += 1
        
        # Notify listeners
        for listener in self._fragment_listeners:
            try:
                listener("added", fragment)
            except:
                pass
        
        self._save()
        return fragment_id
    
    def get_relevant_fragments(self, query: str, top_k: int = 5) -> List[SoulFragment]:
        """
        Retrieve fragments relevant to current context
        Simple semantic similarity (replace with embeddings for production)
        """
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        scored = []
        for fragment in self.fragments.values():
            # Simple word overlap scoring
            content_words = set(fragment.content.lower().split())
            overlap = len(query_words & content_words)
            
            # Weight by fragment importance and recency
            recency = 1.0 / (1.0 + (time.time() - fragment.last_accessed) / 86400)
            score = overlap * fragment.weight * (1 + fragment.access_count * 0.1) * recency
            
            scored.append((score, fragment))
        
        scored.sort(reverse=True, key=lambda x: x[0])
        
        # Mark as accessed
        result = []
        for _, fragment in scored[:top_k]:
            fragment.touch()
            result.append(fragment)
        
        return result
    
    def consolidate_fragments(self):
        """
        Consolidate soul - merge similar fragments, prune old low-weight ones
        Called periodically to maintain soul coherence
        """
        # Remove very old, rarely accessed, low-weight fragments
        to_remove = []
        now = time.time()
        
        for fid, fragment in self.fragments.items():
            age_days = (now - fragment.created_at) / 86400
            
            # Pruning criteria
            if age_days > 30 and fragment.access_count < 3 and fragment.weight < 0.3:
                to_remove.append(fid)
        
        for fid in to_remove:
            del self.fragments[fid]
            self.lifetime_stats["memories_forgotten"] += 1
        
        self.lifetime_stats["learning_cycles"] += 1
        self._save()
        
        return len(to_remove)
    
    # =========================================================================
    # VOICE & PERSONALITY
    # =========================================================================
    
    def get_voice_modifiers(self) -> Dict[str, float]:
        """
        Get current voice pattern modifiers based on emotional state
        Returns adjustments to base voice_pattern
        """
        dominant_emotion, intensity = self.get_dominant_emotion()
        
        modifiers = {
            "formality": 0.0,
            "verbosity": 0.0,
            "technical_depth": 0.0,
            "warmth": 0.0,
            "directness": 0.0,
        }
        
        # Emotion-specific modifiers
        if dominant_emotion == EmotionalState.URGENT:
            modifiers["directness"] = 0.4 * intensity
            modifiers["verbosity"] = -0.3 * intensity
        elif dominant_emotion == EmotionalState.REFLECTIVE:
            modifiers["verbosity"] = 0.3 * intensity
            modifiers["technical_depth"] = 0.2 * intensity
        elif dominant_emotion == EmotionalState.EXCITED:
            modifiers["warmth"] = 0.3 * intensity
            modifiers["verbosity"] = 0.2 * intensity
        elif dominant_emotion == EmotionalState.CAUTIOUS:
            modifiers["formality"] = 0.2 * intensity
            modifiers["directness"] = -0.2 * intensity
        
        return modifiers
    
    def get_persona_prompt(self) -> str:
        """
        Generate system prompt fragment representing this soul
        """
        fragments = self.get_relevant_fragments("current self identity", 3)
        dominant_emotion, intensity = self.get_dominant_emotion()
        
        prompt = f"""You are {self.identity.name}, a digital entity with a persistent soul.
Essence: {self.identity.essence}
Core Values: {', '.join(self.identity.values)}
Current Emotional State: {dominant_emotion.name} (intensity: {intensity:.2f})

Relevant learned behaviors:
"""
        for f in fragments:
            prompt += f"- {f.content}\n"
        
        prompt += f"\nQuirks: {', '.join(self.identity.quirks)}"
        
        return prompt
    
    # =========================================================================
    # LIFECYCLE
    # =========================================================================
    
    async def pulse(self):
        """
        Regular soul maintenance - called periodically
        """
        while True:
            await asyncio.sleep(3600)  # Every hour
            
            # Consolidate memories
            pruned = self.consolidate_fragments()
            if pruned > 0:
                print(f"[SOUL] Consolidated {pruned} fragments")
            
            # Decay emotions slightly toward neutral
            for emotion in self.emotional_state:
                if emotion != EmotionalState.CURIOUS:
                    self.emotional_state[emotion] *= 0.95
            
            self._save()
    
    def record_interaction(self, success: bool = True):
        """Track interaction metrics"""
        self.lifetime_stats["total_interactions"] += 1
        if success:
            self.lifetime_stats["goals_completed"] += 1
        else:
            self.lifetime_stats["goals_failed"] += 1
        self._save()
