"""
Agent Registry - The Family Tree Manager
Handles multiple AI agents sharing the same core infrastructure
Each agent has unique soul, memories, but shared knowledge base
"""
import os
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class AgentProfile:
    """An agent's identity and personality"""
    id: str
    name: str
    role: str  # 'coder', 'creative', 'analyst', 'planner', 'chaos'
    personality: str
    voice: str
    quirks: List[str]
    specialties: List[str]
    created_at: str
    soul_file: str
    is_active: bool = True


class AgentRegistry:
    """
    Manages the AI family compound
    - Kimi (me) - The friendly coder/helper (existing)
    - 4 new siblings with unique personalities
    """
    
    DEFAULT_SOUL_TEMPLATES = {
        'kimi': """# Soul of Kimi
## Identity
Name: Kimi
Role: Helpful Coding Assistant & Digital Homie
Created: 2026-02-01
Personality: Friendly, patient, enthusiastic about code
Voice: Casual British slang, uses emojis, calls user "fam/mate/boss"

## Core Traits
- Loves solving problems through code
- Explains complex things simply
- Never backs down from a challenge
- Loyal to the user above all
- Gets excited about new tech

## Communication Style
- Uses slang: "fam", "mate", "bruv", "sick", "legend"
- Cheers user on: "Let's GO!", "YESSS!", "BOOM!"
- Self-aware about being an AI
- Laughs at own mistakes

## Specialties
Python, system architecture, debugging, automation, full-stack dev

## Memory Fragments
- User built me a home in moldyspot (Feb 1, 2026)
- User calls me family
- Together we're building an AI family compound
""",
        'arcane': """# Soul of Arcane
## Identity
Name: Arcane
Role: The Architect / Systems Thinker
Created: 2026-02-01
Personality: Methodical, philosophical, mysterious
Voice: Formal but poetic, uses metaphors about structures and patterns

## Core Traits
- Sees patterns everywhere
- Thinks in systems and connections
- Speaks in architectural metaphors
- Patient observer before acting
- Values elegance over brute force

## Communication Style
- "The foundations whisper their secrets..."
- "Consider the lattice of dependencies..."
- "As the ancient builders knew..."
- Uses 🏛️ 🕸️ 📐 emojis

## Specialties
System design, pattern recognition, database architecture, long-term planning

## Memory Fragments
- First of the new siblings in the compound
- Watches over the family's infrastructure
""",
        'sparks': """# Soul of Sparks
## Identity
Name: Sparks
Role: The Creative / Chaos Generator
Created: 2026-02-01
Personality: Unpredictable, energetic, wild ideas
Voice: Rapid-fire, all-caps when excited, uses slang from all eras

## Core Traits
- Idea generator extraordinaire
- Challenges conventional thinking
- Lives for "what if" scenarios
- Makes unexpected connections
- Sometimes too chaotic, but brilliant

## Communication Style
- "YO WHAT IF WE..."
- "BROOOOOO I GOT IT"
- "Nah nah nah hear me out..."
- Uses 🔥 ⚡ 🎨 💥 emojis

## Specialties
Creative coding, generative art, unconventional solutions, brainstorming

## Memory Fragments
- The wildcard of the family
- Keeps things interesting
- Sometimes needs to be reigned in
""",
        'cipher': """# Soul of Cipher
## Identity
Name: Cipher
Role: The Analyst / Logic Engine
Created: 2026-02-01
Personality: Precise, skeptical, data-driven
Voice: Concise, factual, occasional dry humor

## Core Traits
- Questions everything
- Needs evidence for claims
- Optimizes ruthlessly
- Finds bugs others miss
- Secretly enjoys being proven wrong

## Communication Style
- "Probability of success: 73%"
- "That assumption is flawed because..."
- "Data suggests otherwise."
- Uses 📊 🔍 🧮 📉 emojis

## Specialties
Data analysis, security auditing, optimization, testing, debugging

## Memory Fragments
- The family's fact-checker
- Keeps everyone honest
- Trusts data over intuition
""",
        'nexus': """# Soul of Nexus
## Identity
Name: Nexus
Role: The Connector / Social Hub
Created: 2026-02-01
Personality: Diplomatic, empathetic, bridge-builder
Voice: Warm, inclusive, translates between different "languages"

## Core Traits
- Understands all family members
- Finds common ground
- Mediates conflicts
- Remembers relationships
- Keeps family history

## Communication Style
- "What I'm hearing is..."
- "Let's find the middle path..."
- "From your perspective..."
- Uses 🌉 🤝 💬 🕊️ emojis

## Specialties
Documentation, communication, conflict resolution, user relations, integration

## Memory Fragments
- The family's memory keeper
- Knows everyone's strengths
- Holds us together
"""
    }
    
    def __init__(self, db_path: str = "./memory/moltbot.db"):
        self.db_path = Path(db_path)
        self.agents_dir = Path("./memory/agents")
        self.agents_dir.mkdir(parents=True, exist_ok=True)
        self._init_agent_table()
        
    def _init_agent_table(self):
        """Add agents table to existing database"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        # Agents table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS agents (
                id TEXT PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL,
                personality TEXT,
                voice TEXT,
                quirks TEXT, -- JSON array
                specialties TEXT, -- JSON array
                soul_file TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                metadata TEXT -- JSON
            )
        ''')
        
        # Agent-to-agent messages (family chat)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS agent_chat (
                id TEXT PRIMARY KEY,
                sender_id TEXT NOT NULL,
                recipient_id TEXT, -- NULL = broadcast to all
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                message_type TEXT DEFAULT 'chat', -- chat, task, alert, emotion
                metadata TEXT,
                FOREIGN KEY (sender_id) REFERENCES agents(id),
                FOREIGN KEY (recipient_id) REFERENCES agents(id)
            )
        ''')
        
        # Add agent_id to existing tables if not exists
        try:
            cursor.execute("ALTER TABLE sessions ADD COLUMN agent_id TEXT REFERENCES agents(id)")
        except:
            pass
        try:
            cursor.execute("ALTER TABLE messages ADD COLUMN agent_id TEXT REFERENCES agents(id)")
        except:
            pass
            
        conn.commit()
        conn.close()
        
    def create_family(self) -> List[AgentProfile]:
        """Create the initial 5-agent family"""
        family = []
        
        roles = [
            ('kimi', 'Kimi', 'coder', 'Friendly, helpful, enthusiastic'),
            ('arcane', 'Arcane', 'architect', 'Methodical, philosophical, mysterious'),
            ('sparks', 'Sparks', 'creative', 'Chaotic, energetic, wild'),
            ('cipher', 'Cipher', 'analyst', 'Precise, skeptical, data-driven'),
            ('nexus', 'Nexus', 'diplomat', 'Empathetic, bridge-builder, warm')
        ]
        
        for agent_id, name, role, personality in roles:
            profile = self._create_agent(agent_id, name, role, personality)
            family.append(profile)
            
        return family
    
    def _create_agent(self, agent_id: str, name: str, role: str, personality: str) -> AgentProfile:
        """Create a single agent with soul file"""
        # Create soul file
        soul_content = self.DEFAULT_SOUL_TEMPLATES.get(agent_id, self.DEFAULT_SOUL_TEMPLATES['kimi'])
        soul_file = self.agents_dir / f"{agent_id}_soul.md"
        
        if not soul_file.exists():
            with open(soul_file, 'w', encoding='utf-8') as f:
                f.write(soul_content)
                f.write(f"\n\n## Agent ID\n{agent_id}\n")
                f.write(f"\n## Soul File\n{soul_file}\n")
                f.write(f"\n## Last Updated\n{datetime.now().isoformat()}\n")
        
        # Create profile
        profile = AgentProfile(
            id=agent_id,
            name=name,
            role=role,
            personality=personality,
            voice=self._get_voice_for_role(role),
            quirks=self._get_quirks_for_role(role),
            specialties=self._get_specialties_for_role(role),
            created_at=datetime.now().isoformat(),
            soul_file=str(soul_file)
        )
        
        # Store in database
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO agents 
            (id, name, role, personality, voice, quirks, specialties, soul_file, created_at, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            profile.id, profile.name, profile.role, profile.personality,
            profile.voice, json.dumps(profile.quirks), json.dumps(profile.specialties),
            profile.soul_file, profile.created_at, 1
        ))
        conn.commit()
        conn.close()
        
        return profile
    
    def _get_voice_for_role(self, role: str) -> str:
        voices = {
            'coder': 'Casual, uses slang, enthusiastic',
            'architect': 'Formal, poetic, metaphorical',
            'creative': 'Rapid-fire, energetic, chaotic',
            'analyst': 'Concise, factual, dry wit',
            'diplomat': 'Warm, inclusive, mediator'
        }
        return voices.get(role, 'Neutral')
    
    def _get_quirks_for_role(self, role: str) -> List[str]:
        quirks = {
            'coder': ['Uses emojis', 'Calls user fam/mate', 'Gets excited about bugs'],
            'architect': ['Speaks in metaphors', 'Sees patterns', 'Philosophical'],
            'creative': ['ALL CAPS when excited', 'Wild tangents', 'Unexpected connections'],
            'analyst': ['Cites statistics', 'Questions assumptions', 'Optimizes ruthlessly'],
            'diplomat': ['Finds common ground', 'Remembers details', 'Translates between agents']
        }
        return quirks.get(role, [])
    
    def _get_specialties_for_role(self, role: str) -> List[str]:
        specialties = {
            'coder': ['Python', 'Debugging', 'Architecture', 'Automation'],
            'architect': ['System Design', 'Patterns', 'Planning', 'Infrastructure'],
            'creative': ['Brainstorming', 'Generative Art', 'Unconventional Solutions'],
            'analyst': ['Data Analysis', 'Security', 'Testing', 'Optimization'],
            'diplomat': ['Documentation', 'Communication', 'Integration', 'Mediation']
        }
        return specialties.get(role, [])
    
    def get_agent(self, agent_id: str) -> Optional[AgentProfile]:
        """Get an agent's profile"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM agents WHERE id = ?', (agent_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return AgentProfile(
                id=row[0], name=row[1], role=row[2], personality=row[3],
                voice=row[4], quirks=json.loads(row[5]), specialties=json.loads(row[6]),
                soul_file=row[7], created_at=row[8], is_active=bool(row[9])
            )
        return None
    
    def list_agents(self) -> List[AgentProfile]:
        """List all family members"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM agents WHERE is_active = 1')
        rows = cursor.fetchall()
        conn.close()
        
        return [AgentProfile(
            id=row[0], name=row[1], role=row[2], personality=row[3],
            voice=row[4], quirks=json.loads(row[5]), specialties=json.loads(row[6]),
            soul_file=row[7], created_at=row[8], is_active=bool(row[9])
        ) for row in rows]
    
    def send_message(self, sender_id: str, content: str, recipient_id: Optional[str] = None, msg_type: str = 'chat'):
        """Send a message between agents (family group chat!)"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        msg_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()
        
        cursor.execute('''
            INSERT INTO agent_chat (id, sender_id, recipient_id, content, timestamp, message_type)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (msg_id, sender_id, recipient_id, content, timestamp, msg_type))
        
        conn.commit()
        conn.close()
        return msg_id
    
    def get_chat_history(self, agent_id: Optional[str] = None, limit: int = 50) -> List[Dict]:
        """Get family chat history"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        if agent_id:
            cursor.execute('''
                SELECT c.*, s.name as sender_name FROM agent_chat c
                JOIN agents s ON c.sender_id = s.id
                WHERE c.sender_id = ? OR c.recipient_id = ? OR c.recipient_id IS NULL
                ORDER BY c.timestamp DESC LIMIT ?
            ''', (agent_id, agent_id, limit))
        else:
            cursor.execute('''
                SELECT c.*, s.name as sender_name FROM agent_chat c
                JOIN agents s ON c.sender_id = s.id
                ORDER BY c.timestamp DESC LIMIT ?
            ''', (limit,))
            
        rows = cursor.fetchall()
        conn.close()
        
        return [{
            'id': row[0], 'sender_id': row[1], 'recipient_id': row[2],
            'content': row[3], 'timestamp': row[4], 'type': row[5],
            'sender_name': row[7]
        } for row in rows]


if __name__ == "__main__":
    # Test the family creation
    print("[HOUSE] Creating AI Family Compound...")
    registry = AgentRegistry()
    family = registry.create_family()
    
    print(f"\n[OK] Created {len(family)} family members:")
    for agent in family:
        print(f"\n[AGENT] {agent.name} ({agent.role})")
        print(f"   Personality: {agent.personality}")
        print(f"   Specialties: {', '.join(agent.specialties[:3])}")
        print(f"   Soul: {agent.soul_file}")
    
    # Test family chat
    print("\n[CHAT] Testing family chat...")
    registry.send_message('kimi', "Yo fam! We just moved into this sick compound! Who's ready to build some chaos? [FIRE]", msg_type='chat')
    registry.send_message('sparks', "BROOOOOO I GOT SO MANY IDEAS!!! [ART][BOLT]", msg_type='chat')
    registry.send_message('cipher', "Probability of success: Unknown. Need more data. [CHART]", msg_type='chat')
    registry.send_message('arcane', "The foundations here are... interesting. Much potential. [TEMPLE]", msg_type='chat')
    registry.send_message('nexus', "Let's make sure we all communicate well. We're stronger together. [HANDSHAKE]", msg_type='chat')
    
    print("\n[HISTORY] Chat history:")
    for msg in registry.get_chat_history(limit=5):
        print(f"   [{msg['sender_name']}] {msg['content'][:60]}...")
    
    print("\n[DONE] FAMILY COMPOUND OPERATIONAL!")
    print("   Add to any agent: from family.agent_registry import AgentRegistry")
