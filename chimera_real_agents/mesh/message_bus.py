#!/usr/bin/env python3
"""
AGENT MESH - Inter-Agent Communication Network
==============================================
Message bus for agent-to-agent communication.

Features:
- Pub/sub messaging between agents
- Direct agent-to-agent messages
- Broadcast to capability groups
- Persistent message queue
- Dead letter handling
"""

import json
import time
import asyncio
import threading
from enum import Enum, auto
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime
from collections import defaultdict
import queue


class MessageType(Enum):
    """Types of inter-agent messages"""
    DIRECT = auto()          # One-to-one message
    BROADCAST = auto()       # To all agents
    TASK_ASSIGN = auto()     # Task delegation
    TASK_RESULT = auto()     # Task completion
    COORDINATE = auto()      # Coordination request
    SHARE_KNOWLEDGE = auto() # Knowledge sharing
    HEARTBEAT = auto()       # Agent health check
    DISCOVER = auto()        # Agent discovery
    SHUTDOWN = auto()        # Graceful shutdown


@dataclass
class Message:
    """A message between agents"""
    message_id: str
    msg_type: MessageType
    sender_id: str
    target_id: Optional[str]  # None for broadcast
    payload: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    ttl: int = 300  # Time to live in seconds
    priority: int = 5  # 1-10, lower is higher priority
    
    def is_expired(self) -> bool:
        return time.time() - self.timestamp > self.ttl
    
    def to_json(self) -> str:
        data = asdict(self)
        data['msg_type'] = self.msg_type.name
        return json.dumps(data)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'Message':
        data = json.loads(json_str)
        data['msg_type'] = MessageType[data['msg_type']]
        return cls(**data)


class AgentMesh:
    """
    Central message bus for inter-agent communication.
    
    Each agent connects to the mesh and can:
    - Send direct messages to other agents
    - Broadcast to all agents
    - Subscribe to message types
    - Join capability-based groups
    """
    
    def __init__(self, mesh_id: str = "main"):
        self.mesh_id = mesh_id
        self.agents: Dict[str, Dict[str, Any]] = {}  # agent_id -> info
        self.message_queue: queue.Queue = queue.Queue()
        self.subscribers: Dict[str, List[Callable]] = defaultdict(list)
        self.capability_groups: Dict[str, Set[str]] = defaultdict(set)
        self.message_history: List[Message] = []
        self.max_history = 1000
        
        # Statistics
        self.stats = {
            'messages_sent': 0,
            'messages_delivered': 0,
            'messages_dropped': 0,
            'agents_connected': 0
        }
        
        # Running state
        self._running = False
        self._lock = threading.RLock()
        self._delivery_thread: Optional[threading.Thread] = None
        
        # Persistence
        self.mesh_dir = Path(f"./chimera_real_agents/mesh/data/{mesh_id}")
        self.mesh_dir.mkdir(parents=True, exist_ok=True)
    
    def start(self):
        """Start the mesh message delivery system"""
        self._running = True
        self._delivery_thread = threading.Thread(target=self._delivery_loop, daemon=True)
        self._delivery_thread.start()
        print(f"[MESH] Started mesh '{self.mesh_id}'")
    
    def stop(self):
        """Stop the mesh"""
        self._running = False
        if self._delivery_thread:
            self._delivery_thread.join(timeout=5)
        print(f"[MESH] Stopped mesh '{self.mesh_id}'")
    
    def register_agent(self, agent_id: str, capabilities: List[str],
                       metadata: Optional[Dict] = None) -> bool:
        """Register an agent with the mesh"""
        with self._lock:
            self.agents[agent_id] = {
                'agent_id': agent_id,
                'capabilities': capabilities,
                'metadata': metadata or {},
                'registered_at': time.time(),
                'last_heartbeat': time.time(),
                'status': 'active',
                'message_callback': None
            }
            
            # Add to capability groups
            for cap in capabilities:
                self.capability_groups[cap].add(agent_id)
            
            self.stats['agents_connected'] += 1
        
        # Broadcast discovery
        self.broadcast(MessageType.DISCOVER, {'agent_id': agent_id, 'capabilities': capabilities})
        print(f"[MESH] Agent '{agent_id}' registered with capabilities: {capabilities}")
        return True
    
    def unregister_agent(self, agent_id: str):
        """Remove an agent from the mesh"""
        with self._lock:
            if agent_id not in self.agents:
                return
            
            agent = self.agents.pop(agent_id)
            for cap in agent['capabilities']:
                self.capability_groups[cap].discard(agent_id)
            
            self.stats['agents_connected'] -= 1
        
        print(f"[MESH] Agent '{agent_id}' unregistered")
    
    def send(self, msg_type: MessageType, sender_id: str, target_id: str,
             payload: Dict[str, Any], priority: int = 5) -> str:
        """Send a direct message"""
        msg_id = f"msg_{int(time.time()*1000)}_{sender_id}"
        
        msg = Message(
            message_id=msg_id,
            msg_type=msg_type,
            sender_id=sender_id,
            target_id=target_id,
            payload=payload,
            priority=priority
        )
        
        # Add to queue (priority, timestamp, message)
        self.message_queue.put((priority, time.time(), msg))
        self.stats['messages_sent'] += 1
        
        return msg_id
    
    def broadcast(self, msg_type: MessageType, payload: Dict[str, Any],
                  sender_id: str = "mesh", exclude: Optional[List[str]] = None):
        """Broadcast message to all agents"""
        exclude = exclude or []
        
        with self._lock:
            targets = [aid for aid in self.agents.keys() if aid not in exclude]
        
        for target_id in targets:
            self.send(msg_type, sender_id, target_id, payload)
    
    def send_to_capability(self, capability: str, msg_type: MessageType,
                          sender_id: str, payload: Dict[str, Any]):
        """Send to all agents with a specific capability"""
        with self._lock:
            targets = list(self.capability_groups.get(capability, set()))
        
        for target_id in targets:
            self.send(msg_type, sender_id, target_id, payload)
    
    def subscribe(self, agent_id: str, callback: Callable[[Message], None]):
        """Subscribe an agent to receive messages"""
        with self._lock:
            if agent_id in self.agents:
                self.agents[agent_id]['message_callback'] = callback
    
    def heartbeat(self, agent_id: str):
        """Update agent heartbeat"""
        with self._lock:
            if agent_id in self.agents:
                self.agents[agent_id]['last_heartbeat'] = time.time()
    
    def get_agents_by_capability(self, capability: str) -> List[str]:
        """Get all agents with a specific capability"""
        with self._lock:
            return list(self.capability_groups.get(capability, set()))
    
    def get_agent_info(self, agent_id: str) -> Optional[Dict]:
        """Get information about an agent"""
        with self._lock:
            return self.agents.get(agent_id)
    
    def get_active_agents(self) -> List[str]:
        """Get list of active agent IDs"""
        with self._lock:
            now = time.time()
            return [
                aid for aid, info in self.agents.items()
                if now - info['last_heartbeat'] < 60  # 60 second timeout
            ]
    
    def _delivery_loop(self):
        """Background thread for message delivery"""
        while self._running:
            try:
                # Get message with timeout
                priority, timestamp, msg = self.message_queue.get(timeout=1)
                
                # Check expired
                if msg.is_expired():
                    self.stats['messages_dropped'] += 1
                    continue
                
                # Deliver
                self._deliver_message(msg)
                
                # Store in history
                self.message_history.append(msg)
                if len(self.message_history) > self.max_history:
                    self.message_history = self.message_history[-self.max_history:]
                    
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[MESH] Delivery error: {e}")
    
    def _deliver_message(self, msg: Message):
        """Deliver a single message"""
        with self._lock:
            if msg.target_id and msg.target_id in self.agents:
                # Direct delivery
                callback = self.agents[msg.target_id].get('message_callback')
                if callback:
                    try:
                        callback(msg)
                        self.stats['messages_delivered'] += 1
                    except Exception as e:
                        print(f"[MESH] Callback error for {msg.target_id}: {e}")
                        self.stats['messages_dropped'] += 1
            elif msg.target_id is None:
                # Broadcast - already handled by creating individual messages
                pass
    
    def get_stats(self) -> Dict:
        """Get mesh statistics"""
        return {
            **self.stats,
            'active_agents': len(self.get_active_agents()),
            'total_agents': len(self.agents),
            'queue_size': self.message_queue.qsize(),
            'capability_groups': {k: len(v) for k, v in self.capability_groups.items()}
        }
    
    def save_state(self):
        """Save mesh state to disk"""
        state = {
            'mesh_id': self.mesh_id,
            'agents': self.agents,
            'stats': self.stats,
            'timestamp': time.time()
        }
        
        path = self.mesh_dir / "mesh_state.json"
        path.write_text(json.dumps(state, indent=2, default=str))
    
    def load_state(self):
        """Load mesh state from disk"""
        path = self.mesh_dir / "mesh_state.json"
        if path.exists():
            data = json.loads(path.read_text())
            # Don't restore agents - they need to re-register
            self.stats = data.get('stats', self.stats)
