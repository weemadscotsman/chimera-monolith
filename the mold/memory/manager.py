"""
Memory Manager - Persistent Storage for MoldySpot
SQLite for structured data + Markdown for soul/history
"""
import os
import json
import sqlite3
import asyncio
import aiofiles
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict
import markdown

@dataclass
class SessionNode:
    """Tree-based session node for branching conversations"""
    id: str
    parent_id: Optional[str]
    title: str
    created_at: datetime
    status: str  # active | archived | branch
    metadata: Dict[str, Any]

@dataclass
class MemoryEntry:
    """Individual memory fragment"""
    id: str
    session_id: str
    role: str  # user | assistant | system | tool
    content: str
    timestamp: datetime
    branch_id: Optional[str] = None
    metadata: Dict[str, Any] = None

class MemoryManager:
    def __init__(self, db_path: str = "./memory/moldyspot.db", soul_file: str = "./memory/soul.md"):
        self.db_path = Path(db_path)
        self.soul_file = Path(soul_file)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.soul_file.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._init_soul()

    def _init_db(self):
        """Initialize SQLite schema"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        # Sessions table (tree structure)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                parent_id TEXT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'active',
                metadata TEXT DEFAULT '{}',
                FOREIGN KEY (parent_id) REFERENCES sessions(id)
            )
        """)

        # Messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                branch_id TEXT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT DEFAULT '{}',
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        """)

        # Todos/tasks table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                title TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                due_date TIMESTAMP,
                metadata TEXT DEFAULT '{}'
            )
        """)

        # Skills registry
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS skills (
                id TEXT PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                code TEXT NOT NULL,
                language TEXT DEFAULT 'python',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                usage_count INTEGER DEFAULT 0,
                metadata TEXT DEFAULT '{}'
            )
        """)

        # Full-text search index
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS memory_search USING fts5(
                content, 
                session_id, 
                timestamp,
                metadata
            )
        """)

        conn.commit()
        conn.close()

    def _init_soul(self):
        """Initialize soul.md with default template if not exists"""
        if not self.soul_file.exists():
            default_soul = """# MoldySpot Soul

## User Profile
- **Name**: User
- **Preferences**: Direct, technical communication
- **Expertise**: Programming, system administration
- **Communication Style**: Concise, no fluff

## Ongoing Goals
- [ ] Optimize daily workflows
- [ ] Build reliable automations
- [ ] Maintain system security

## Session Context
- Last active: {timestamp}
- Active branches: 0
- Total sessions: 0

## Memory Fragments
<!-- Auto-populated persistent memories -->

## Preferences
- Auto-approve safe reads: true
- Auto-approve writes: false
- Show thinking process: true
- Theme: dark
""".format(timestamp=datetime.now().isoformat())

            with open(self.soul_file, 'w', encoding='utf-8') as f:
                f.write(default_soul)

    async def create_session(self, title: str, parent_id: Optional[str] = None) -> SessionNode:
        """Create new session (or branch from parent)"""
        session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(2).hex()}"

        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO sessions (id, parent_id, title, status, metadata)
            VALUES (?, ?, ?, ?, ?)
        """, (session_id, parent_id, title, 'active', json.dumps({})))

        conn.commit()
        conn.close()

        await self._update_soul_session_count()

        return SessionNode(
            id=session_id,
            parent_id=parent_id,
            title=title,
            created_at=datetime.now(),
            status='active',
            metadata={}
        )

    async def add_message(self, session_id: str, role: str, content: str, 
                         branch_id: Optional[str] = None, metadata: Dict = None) -> str:
        """Add message to session memory"""
        msg_id = f"msg_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(2).hex()}"

        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO messages (id, session_id, branch_id, role, content, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (msg_id, session_id, branch_id, role, content, json.dumps(metadata or {})))

        # Update search index
        cursor.execute("""
            INSERT INTO memory_search (content, session_id, timestamp, metadata)
            VALUES (?, ?, ?, ?)
        """, (content, session_id, datetime.now().isoformat(), json.dumps(metadata or {})))

        conn.commit()
        conn.close()

        return msg_id

    async def get_session_tree(self, root_id: Optional[str] = None) -> List[SessionNode]:
        """Get session tree structure"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        if root_id:
            cursor.execute("""
                WITH RECURSIVE tree AS (
                    SELECT * FROM sessions WHERE id = ?
                    UNION ALL
                    SELECT s.* FROM sessions s
                    JOIN tree t ON s.parent_id = t.id
                )
                SELECT * FROM tree ORDER BY created_at
            """, (root_id,))
        else:
            cursor.execute("SELECT * FROM sessions ORDER BY created_at DESC LIMIT 100")

        rows = cursor.fetchall()
        conn.close()

        return [SessionNode(
            id=row[0],
            parent_id=row[1],
            title=row[2],
            created_at=datetime.fromisoformat(row[3]),
            status=row[5],
            metadata=json.loads(row[6] or '{}')
        ) for row in rows]

    async def search_memory(self, query: str, limit: int = 10) -> List[Dict]:
        """Full-text search across all memories"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT m.*, s.title as session_title 
            FROM memory_search ms
            JOIN messages m ON ms.content = m.content
            JOIN sessions s ON m.session_id = s.id
            WHERE ms.content MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (query, limit))

        rows = cursor.fetchall()
        conn.close()

        return [{
            'id': row[0],
            'session_id': row[1],
            'role': row[3],
            'content': row[4][:200] + '...' if len(row[4]) > 200 else row[4],
            'timestamp': row[5],
            'session_title': row[7]
        } for row in rows]

    async def get_soul(self) -> str:
        """Read soul.md content"""
        async with aiofiles.open(self.soul_file, 'r', encoding='utf-8') as f:
            return await f.read()

    async def update_soul(self, section: str, content: str):
        """Update specific section in soul.md"""
        soul = await self.get_soul()
        # Simple markdown section replacement
        lines = soul.split('\n')
        section_idx = None
        for i, line in enumerate(lines):
            if line.startswith(f"## {section}"):
                section_idx = i
                break

        if section_idx is not None:
            # Find next section or end
            next_section = None
            for j in range(section_idx + 1, len(lines)):
                if lines[j].startswith('## '):
                    next_section = j
                    break

            # Replace content
            new_lines = lines[:section_idx + 1] + [content] + (lines[next_section:] if next_section else [])
            new_soul = '\n'.join(new_lines)

            async with aiofiles.open(self.soul_file, 'w', encoding='utf-8') as f:
                await f.write(new_soul)

    async def _update_soul_session_count(self):
        """Update session count in soul"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sessions")
        count = cursor.fetchone()[0]
        conn.close()

        await self.update_soul("Session Context", f"- Last active: {datetime.now().isoformat()}\n- Total sessions: {count}")

    async def export_session(self, session_id: str) -> str:
        """Export session to markdown file"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        session = cursor.fetchone()

        cursor.execute("SELECT * FROM messages WHERE session_id = ? ORDER BY timestamp", (session_id,))
        messages = cursor.fetchall()

        conn.close()

        md_content = f"# {session[2]}\n\n"
        md_content += f"**Created**: {session[3]}\n\n"
        md_content += "---\n\n"

        for msg in messages:
            role = msg[3]
            content = msg[4]
            if role == 'user':
                md_content += f"## User\n{content}\n\n"
            elif role == 'assistant':
                md_content += f"## Assistant\n{content}\n\n"
            elif role == 'tool':
                md_content += f"### Tool Result\n```\n{content}\n```\n\n"

        export_path = Path(f"./memory/exports/session_{session_id}.md")
        export_path.parent.mkdir(exist_ok=True)

        async with aiofiles.open(export_path, 'w', encoding='utf-8') as f:
            await f.write(md_content)

        return str(export_path)
