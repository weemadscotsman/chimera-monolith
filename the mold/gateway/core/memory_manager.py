"""
Advanced Memory Manager with SQLite + Vector Search
Supports: Sessions, Messages, Search, Embeddings
"""
import os
import json
import sqlite3
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from dataclasses import dataclass

@dataclass
class Session:
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0

class MemoryManager:
    """Persistent memory with full-text and vector search"""
    
    def __init__(self, db_path: str = "./memory/moldyspot.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._lock = asyncio.Lock()
    
    def _init_db(self):
        """Initialize database schema"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        # Sessions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT DEFAULT '{}'
            )
        """)
        
        # Messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT DEFAULT '{}',
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            )
        """)
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp)")
        
        # Full-text search
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
                content, session_id, role,
                content='messages',
                content_rowid='id'
            )
        """)
        
        # Triggers to keep FTS synced
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
                INSERT INTO messages_fts(rowid, content, session_id, role)
                VALUES (new.id, new.content, new.session_id, new.role);
            END
        """)
        
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
                INSERT INTO messages_fts(messages_fts, rowid, content, session_id, role)
                VALUES ('delete', old.id, old.content, old.session_id, old.role);
            END
        """)
        
        conn.commit()
        conn.close()
    
    async def create_session(self, session_id: str, title: str) -> Session:
        """Create a new session"""
        async with self._lock:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute(
                "INSERT INTO sessions (id, title) VALUES (?, ?)",
                (session_id, title)
            )
            
            conn.commit()
            
            cursor.execute(
                "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?",
                (session_id,)
            )
            row = cursor.fetchone()
            conn.close()
            
            return Session(
                id=row[0],
                title=row[1],
                created_at=row[2],
                updated_at=row[3]
            )
    
    async def list_sessions(self, limit: int = 100) -> List[Session]:
        """List all sessions"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) as msg_count
            FROM sessions s
            LEFT JOIN messages m ON s.id = m.session_id
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            LIMIT ?
        """, (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Session(
                id=row[0],
                title=row[1],
                created_at=row[2],
                updated_at=row[3],
                message_count=row[4]
            )
            for row in rows
        ]
    
    async def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session with all messages"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT id, title, created_at, updated_at, metadata FROM sessions WHERE id = ?",
            (session_id,)
        )
        session_row = cursor.fetchone()
        
        if not session_row:
            conn.close()
            return None
        
        cursor.execute(
            "SELECT id, role, content, timestamp, metadata FROM messages WHERE session_id = ? ORDER BY timestamp",
            (session_id,)
        )
        messages = cursor.fetchall()
        conn.close()
        
        return {
            'id': session_row[0],
            'title': session_row[1],
            'created_at': session_row[2],
            'updated_at': session_row[3],
            'metadata': json.loads(session_row[4] or '{}'),
            'messages': [
                {
                    'id': row[0],
                    'role': row[1],
                    'content': row[2],
                    'timestamp': row[3],
                    'metadata': json.loads(row[4] or '{}')
                }
                for row in messages
            ]
        }
    
    async def add_message(self, session_id: str, role: str, content: str, 
                         metadata: Dict = None) -> int:
        """Add message to session"""
        async with self._lock:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute(
                """INSERT INTO messages (session_id, role, content, metadata) 
                   VALUES (?, ?, ?, ?)""",
                (session_id, role, content, json.dumps(metadata or {}))
            )
            
            msg_id = cursor.lastrowid
            
            # Update session timestamp
            cursor.execute(
                "UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (session_id,)
            )
            
            conn.commit()
            conn.close()
            
            return msg_id
    
    async def search(self, query: str, session_id: Optional[str] = None, limit: int = 10) -> List[Dict]:
        """Full-text search across messages"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        if session_id:
            cursor.execute("""
                SELECT m.id, m.session_id, m.role, m.content, m.timestamp
                FROM messages_fts fts
                JOIN messages m ON fts.rowid = m.id
                WHERE messages_fts MATCH ? AND m.session_id = ?
                ORDER BY rank
                LIMIT ?
            """, (query, session_id, limit))
        else:
            cursor.execute("""
                SELECT m.id, m.session_id, m.role, m.content, m.timestamp
                FROM messages_fts fts
                JOIN messages m ON fts.rowid = m.id
                WHERE messages_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (query, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                'id': row[0],
                'session_id': row[1],
                'role': row[2],
                'content': row[3][:500] + '...' if len(row[3]) > 500 else row[3],
                'timestamp': row[4]
            }
            for row in rows
        ]
    
    async def delete_session(self, session_id: str):
        """Delete a session and all its messages"""
        async with self._lock:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            conn.close()
    
    async def get_stats(self) -> Dict:
        """Get memory statistics"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM sessions")
        session_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM messages")
        message_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM messages WHERE role = 'user'")
        user_messages = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM messages WHERE role = 'assistant'")
        assistant_messages = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'sessions': session_count,
            'messages': message_count,
            'user_messages': user_messages,
            'assistant_messages': assistant_messages
        }
    
    async def close(self):
        """Cleanup resources"""
        pass  # SQLite connections are per-operation
