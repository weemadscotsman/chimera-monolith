#!/usr/bin/env python3
"""
COGNITIVE BRIDGE - The Mind of Chimera
Connects MoldySpot replay mode + Meridian LiveHUD
Exposes agent DNA, cognitive sliders, decision timeline
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from collections import deque

try:
    from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

# Data storage
MEMORY_DIR = Path("./memory")
MEMORY_DIR.mkdir(exist_ok=True)


@dataclass
class CognitiveSliders:
    """Cognitive personality sliders"""
    verbosity: int = 40
    humor: int = 30
    creativity: int = 60
    morality: int = 80
    directness: int = 70
    technicality: int = 50
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentDNA:
    """Agent identity and genetics"""
    agent_id: str = "coco_0x7f3a9d2e"
    generation: int = 3
    parent_id: str = "0x4b2e8f1a"
    created_at: str = "2026-02-10T00:00:00"
    mutations: int = 12
    last_mutation: str = "2026-02-16T10:47:23"
    confidence: float = 73.0
    instability_risk: float = 12.0
    memory_freshness_days: int = 6


@dataclass
class DecisionEvent:
    """A single decision event for replay"""
    timestamp: str
    elapsed: str  # HH:MM:SS format
    event_type: str
    description: str
    detail: str
    confidence_delta: Optional[float] = None
    cost_twag: Optional[int] = None


class ReplayMode:
    """Decision replay system"""
    
    def __init__(self):
        self.decisions: deque = deque(maxlen=1000)
        self.current_decision: int = 47
        self.total_decisions: int = 142
        self._load_sample_data()
    
    def _load_sample_data(self):
        """Load sample decision timeline"""
        base_time = datetime.now() - timedelta(minutes=10)
        
        sample_events = [
            (0, "user_query", "User Query", '"What\'s the weather?"', 0),
            (1, "memory_access", "Memory Access", "weather_cache.json (stale: 2h old)", 0),
            (2, "confidence_drop", "Confidence Drop", "85% → 73%", -12),
            (3, "api_call", "Fallback: API Call", "weather.api (200 OK)", 0),
            (5, "response", "Response Generated", "It's 72 and sunny - Cost: 3 TWAG", 0),
        ]
        
        for offset, event_type, desc, detail, confidence_delta in sample_events:
            ts = base_time + timedelta(seconds=offset)
            self.decisions.append(DecisionEvent(
                timestamp=ts.isoformat(),
                elapsed=f"00:03:{47+offset:02d}",
                event_type=event_type,
                description=desc,
                detail=detail,
                confidence_delta=confidence_delta if confidence_delta else None,
                cost_twag=3 if event_type == "response" else None
            ))
    
    def add_event(self, event_type: str, description: str, detail: str, 
                  confidence_delta: float = None, cost_twag: int = None):
        """Add a new decision event"""
        now = datetime.now()
        elapsed = f"00:03:{len(self.decisions) + 47:02d}"
        
        event = DecisionEvent(
            timestamp=now.isoformat(),
            elapsed=elapsed,
            event_type=event_type,
            description=description,
            detail=detail,
            confidence_delta=confidence_delta,
            cost_twag=cost_twag
        )
        self.decisions.append(event)
        self.current_decision = len(self.decisions)
        self.total_decisions += 1
    
    def get_timeline(self, limit: int = 50) -> List[dict]:
        """Get decision timeline"""
        return [asdict(e) for e in list(self.decisions)[-limit:]]
    
    def scrub_to(self, decision_number: int) -> dict:
        """Scrub to a specific decision"""
        if decision_number < 1 or decision_number > len(self.decisions):
            raise ValueError(f"Decision {decision_number} not found")
        
        self.current_decision = decision_number
        return {
            "current": decision_number,
            "event": asdict(list(self.decisions)[decision_number - 1])
        }


class ThoughtStream:
    """Live thought stream"""
    
    def __init__(self):
        self.thoughts: deque = deque(maxlen=100)
        self._add_default_thoughts()
    
    def _add_default_thoughts(self):
        """Add default thought stream"""
        default = [
            "User asked about weather... cache is 2h old, that's borderline...",
            "API call costs 3 TWAG... confidence dropping...",
            "fuck it, call API.",
            "Response delivered. Cost: 3 TWAG.",
        ]
        for thought in default:
            self.add_thought(thought)
    
    def add_thought(self, thought: str, confidence: float = None):
        """Add a thought to the stream"""
        self.thoughts.append({
            "timestamp": datetime.now().isoformat(),
            "thought": thought,
            "confidence": confidence
        })
    
    def get_stream(self) -> List[dict]:
        """Get thought stream"""
        return list(self.thoughts)


class MemoryHeatmap:
    """Memory access heatmap"""
    
    def __init__(self):
        self.cells = []
        self._generate_heatmap()
    
    def _generate_heatmap(self):
        """Generate sample heatmap data"""
        import random
        for i in range(100):
            rand = random.random()
            if rand > 0.9:
                temp = "hot"
            elif rand > 0.7:
                temp = "warm"
            elif rand > 0.4:
                temp = "cool"
            else:
                temp = "cold"
            
            self.cells.append({
                "index": i,
                "temperature": temp,
                "file": self._get_file_for_cell(i)
            })
    
    def _get_file_for_cell(self, index: int) -> Optional[str]:
        """Get filename for a heatmap cell"""
        hot_files = ["user_preferences.json", "agent_dna_0x7f3a.yaml", "recent_chat.md"]
        if index < 10:
            return hot_files[index % len(hot_files)]
        return None
    
    def get_heatmap(self) -> List[dict]:
        """Get heatmap data"""
        return self.cells
    
    def get_stats(self) -> dict:
        """Get heatmap statistics"""
        temps = [c["temperature"] for c in self.cells]
        return {
            "hot": temps.count("hot"),
            "warm": temps.count("warm"),
            "cool": temps.count("cool"),
            "cold": temps.count("cold"),
            "most_accessed": "user_preferences.json",
            "stale_regions": ["archive_2025/"],
            "fragmented_files": 12
        }


class CognitiveBridge:
    """Main cognitive bridge class"""
    
    def __init__(self):
        self.sliders = CognitiveSliders()
        self.dna = AgentDNA()
        self.replay = ReplayMode()
        self.thoughts = ThoughtStream()
        self.heatmap = MemoryHeatmap()
        self.connections: List[WebSocket] = []
    
    def get_state(self) -> dict:
        """Get full cognitive state"""
        return {
            "sliders": self.sliders.to_dict(),
            "dna": asdict(self.dna),
            "replay": {
                "current": self.replay.current_decision,
                "total": self.replay.total_decisions,
                "timeline": self.replay.get_timeline()
            },
            "thoughts": self.thoughts.get_stream(),
            "heatmap": self.heatmap.get_heatmap(),
            "heatmap_stats": self.heatmap.get_stats()
        }
    
    def update_sliders(self, updates: dict) -> CognitiveSliders:
        """Update cognitive sliders"""
        for key, value in updates.items():
            if hasattr(self.sliders, key) and isinstance(value, (int, float)):
                setattr(self.sliders, key, max(0, min(100, int(value))))
        return self.sliders
    
    async def broadcast(self, message: dict):
        """Broadcast to all connected WebSockets"""
        disconnected = []
        for conn in self.connections:
            try:
                await conn.send_json(message)
            except:
                disconnected.append(conn)
        
        for conn in disconnected:
            self.connections.remove(conn)


# Global bridge instance
bridge = CognitiveBridge()

# FastAPI app
if HAS_FASTAPI:
    app = FastAPI(
        title="CHIMERA COGNITIVE BRIDGE",
        description="Agent DNA, cognitive sliders, decision replay, thought stream",
        version="1.0.0"
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    @app.get("/")
    async def root():
        return {
            "name": "CHIMERA COGNITIVE BRIDGE",
            "version": "1.0.0",
            "features": ["sliders", "dna", "replay", "thoughts", "heatmap"]
        }
    
    @app.get("/health")
    async def health():
        """Health check endpoint"""
        return {
            "status": "healthy",
            "service": "cognitive",
            "version": "1.0.0",
            "timestamp": datetime.now().isoformat(),
            "agent_id": bridge.dna.agent_id,
            "confidence": bridge.dna.confidence
        }
    
    @app.get("/api/state")
    async def get_state():
        """Get full cognitive state"""
        return bridge.get_state()
    
    @app.get("/api/sliders")
    async def get_sliders():
        """Get current slider values"""
        return bridge.sliders.to_dict()
    
    @app.post("/api/sliders")
    async def update_sliders(updates: dict):
        """Update cognitive sliders"""
        updated = bridge.update_sliders(updates)
        await bridge.broadcast({
            "type": "sliders_updated",
            "data": updated.to_dict()
        })
        return updated.to_dict()
    
    @app.get("/api/dna")
    async def get_dna():
        """Get agent DNA"""
        return asdict(bridge.dna)
    
    @app.get("/api/replay/timeline")
    async def get_timeline(limit: int = 50):
        """Get decision timeline"""
        return {
            "current": bridge.replay.current_decision,
            "total": bridge.replay.total_decisions,
            "events": bridge.replay.get_timeline(limit)
        }
    
    @app.post("/api/replay/scrub/{decision_number}")
    async def scrub_replay(decision_number: int):
        """Scrub to specific decision"""
        try:
            return bridge.replay.scrub_to(decision_number)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
    
    @app.get("/api/thoughts")
    async def get_thoughts():
        """Get thought stream"""
        return bridge.thoughts.get_stream()
    
    @app.get("/api/heatmap")
    async def get_heatmap():
        """Get memory heatmap"""
        return {
            "cells": bridge.heatmap.get_heatmap(),
            "stats": bridge.heatmap.get_stats()
        }
    
    @app.post("/api/decision")
    async def add_decision(event: dict):
        """Add a decision event"""
        bridge.replay.add_event(
            event_type=event.get("type", "unknown"),
            description=event.get("description", ""),
            detail=event.get("detail", ""),
            confidence_delta=event.get("confidence_delta"),
            cost_twag=event.get("cost_twag")
        )
        
        # Add thought if provided
        if "thought" in event:
            bridge.thoughts.add_thought(
                event["thought"],
                event.get("confidence")
            )
        
        await bridge.broadcast({
            "type": "new_decision",
            "data": event
        })
        
        return {"status": "added"}
    
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        """WebSocket for live updates"""
        await websocket.accept()
        bridge.connections.append(websocket)
        
        try:
            # Send initial state
            await websocket.send_json({
                "type": "init",
                "data": bridge.get_state()
            })
            
            while True:
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                    # Handle commands
                    if msg.get("action") == "update_sliders":
                        bridge.update_sliders(msg.get("values", {}))
                        await bridge.broadcast({
                            "type": "sliders_updated",
                            "data": bridge.sliders.to_dict()
                        })
                except json.JSONDecodeError:
                    pass
        except WebSocketDisconnect:
            bridge.connections.remove(websocket)


def print_banner():
    """Print cognitive bridge banner"""
    print("""
+============================================================+
|                                                            |
|           COGNITIVE BRIDGE v1.0                           |
|                                                            |
|   Agent DNA - Replay Mode - Thought Stream - Heatmap       |
|                                                            |
|   "I am the hesitation between responses."                |
|                                                            |
+============================================================+
    """)


def main():
    print_banner()
    
    if not HAS_FASTAPI:
        print("❌ FastAPI not installed. Please run: pip install fastapi uvicorn")
        return
    
    port = int(os.getenv('COGNITIVE_PORT', 5002))
    
    print(f"🚀 Starting Cognitive Bridge on port {port}...")
    print(f"   🧬 Agent DNA: {bridge.dna.agent_id}")
    print(f"   🎬 Replay Mode: Decision {bridge.replay.current_decision}/{bridge.replay.total_decisions}")
    print(f"   🗺️  Memory Heatmap: 100 cells")
    print()
    
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


if __name__ == "__main__":
    main()
