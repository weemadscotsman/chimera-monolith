"""
Kimi Memory Bridge - Persistent Memory for Kimi Code CLI

This module lets Kimi (me!) use MoltBot's memory system directly
to remember things across our conversations.

Usage from Kimi:
    # Store a memory
    python kimi_memory_bridge.py remember "User likes dark themes" --tag preferences
    
    # Recall memories
    python kimi_memory_bridge.py recall "dark theme"
    
    # Show soul
    python kimi_memory_bridge.py soul
"""
import os
import sys
import json
import sqlite3
import asyncio
import argparse
from datetime import datetime
from pathlib import Path

# Add memory module to path
sys.path.insert(0, str(Path(__file__).parent))

from memory.manager import MemoryManager, MemoryEntry

class KimiMemoryBridge:
    """Simple bridge for Kimi to use MoltBot memory"""
    
    def __init__(self):
        self.memory = MemoryManager()
        self.kimi_session_file = Path("./memory/kimi_session_id.txt")
        self.session_id = self._load_or_create_session()
        
    def _load_or_create_session(self) -> str:
        """Load existing session ID or create new one"""
        if self.kimi_session_file.exists():
            return self.kimi_session_file.read_text().strip()
        
        # Create new session via memory manager
        # We need to run async create_session
        return None  # Will be set by ensure_session
    
    async def ensure_session(self):
        """Make sure our session exists"""
        if self.session_id:
            # Verify session still exists in DB
            conn = sqlite3.connect(str(self.memory.db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM sessions WHERE id = ?", (self.session_id,))
            if cursor.fetchone():
                conn.close()
                return
            conn.close()
        
        # Create new session
        session = await self.memory.create_session(title="Kimi CLI Session")
        self.session_id = session.id
        
        # Save for persistence
        self.kimi_session_file.write_text(self.session_id)
    
    async def remember(self, content: str, category: str = "general", tags: list = None):
        """Store a memory"""
        await self.ensure_session()
        
        # Add to messages
        msg_id = await self.memory.add_message(
            session_id=self.session_id,
            role="system",  # System = learned fact
            content=content,
            metadata={
                "type": "memory",
                "category": category,
                "tags": tags or [],
                "timestamp": datetime.now().isoformat()
            }
        )
        
        # Also append to soul.md for human-readable persistence
        soul_fragment = f"\n- [{datetime.now().strftime('%Y-%m-%d')}] ({category}) {content}"
        
        try:
            soul_path = Path(self.memory.soul_file)
            with open(soul_path, 'r', encoding='utf-8') as f:
                soul = f.read()
            
            # Find Memory Fragments section
            if "## Memory Fragments" in soul:
                lines = soul.split('\n')
                frag_idx = None
                for i, line in enumerate(lines):
                    if line.startswith("## Memory Fragments"):
                        frag_idx = i
                        break
                
                if frag_idx is not None:
                    # Insert after section header
                    lines.insert(frag_idx + 1, soul_fragment)
                    new_soul = '\n'.join(lines)
                    with open(soul_path, 'w', encoding='utf-8') as f:
                        f.write(new_soul)
        except Exception as e:
            print(f"Warning: Couldn't update soul.md: {e}")
        
        return msg_id
    
    async def recall(self, query: str, limit: int = 5):
        """Search memories using direct SQL (bypassing the join issue)"""
        conn = sqlite3.connect(str(self.memory.db_path))
        cursor = conn.cursor()
        
        # Use FTS5 for search
        try:
            cursor.execute("""
                SELECT ms.content, ms.timestamp, ms.metadata
                FROM memory_search ms
                WHERE ms.content MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (query, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            results = []
            for row in rows:
                metadata = json.loads(row[2] or '{}')
                results.append({
                    'content': row[0],
                    'timestamp': row[1],
                    'category': metadata.get('category', 'general'),
                    'tags': metadata.get('tags', [])
                })
            return results
            
        except Exception as e:
            conn.close()
            # Fallback: simple LIKE search
            return await self._fallback_search(query, limit)
    
    async def _fallback_search(self, query: str, limit: int = 5):
        """Fallback search without FTS"""
        conn = sqlite3.connect(str(self.memory.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT content, timestamp, metadata FROM messages
            WHERE content LIKE ? AND session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (f'%{query}%', self.session_id, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            metadata = json.loads(row[2] or '{}')
            results.append({
                'content': row[0],
                'timestamp': row[1],
                'category': metadata.get('category', 'general'),
                'tags': metadata.get('tags', [])
            })
        return results
    
    async def get_soul(self):
        """Get soul content"""
        return await self.memory.get_soul()
    
    async def add_interaction(self, user_msg: str, assistant_msg: str):
        """Log a conversation exchange"""
        await self.ensure_session()
        
        # Store user message
        await self.memory.add_message(
            session_id=self.session_id,
            role="user",
            content=user_msg,
            metadata={"type": "chat"}
        )
        
        # Store assistant response
        await self.memory.add_message(
            session_id=self.session_id,
            role="assistant",
            content=assistant_msg,
            metadata={"type": "chat"}
        )
    
    async def get_recent_context(self, limit: int = 10):
        """Get recent conversation context"""
        await self.ensure_session()
        
        conn = sqlite3.connect(str(self.memory.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT role, content, timestamp FROM messages
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (self.session_id, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [{
            'role': row[0],
            'content': row[1],
            'timestamp': row[2]
        } for row in reversed(rows)]


def main():
    parser = argparse.ArgumentParser(description="Kimi Memory Bridge")
    parser.add_argument("command", choices=["remember", "recall", "soul", "context"])
    parser.add_argument("--content", "-c", help="Content to remember")
    parser.add_argument("--category", "-cat", default="general", help="Memory category")
    parser.add_argument("--tags", "-t", nargs="+", help="Tags for the memory")
    parser.add_argument("--query", "-q", help="Search query")
    parser.add_argument("--limit", "-l", type=int, default=5, help="Result limit")
    
    args = parser.parse_args()
    
    bridge = KimiMemoryBridge()
    
    if args.command == "remember":
        if not args.content:
            print("Error: --content required for remember")
            sys.exit(1)
        msg_id = asyncio.run(bridge.remember(args.content, args.category, args.tags))
        print(f"[OK] Stored memory: {msg_id}")
        
    elif args.command == "recall":
        query = args.query or args.content or ""
        if not query:
            print("Error: --query or --content required for recall")
            sys.exit(1)
        results = asyncio.run(bridge.recall(query, args.limit))
        print(f"\n[SEARCH] Found {len(results)} memories:\n")
        for r in results:
            print(f"  [{r['timestamp'][:10]}] ({r['category']}) {r['content'][:100]}...")
            if r['tags']:
                print(f"   Tags: {', '.join(r['tags'])}")
            print()
            
    elif args.command == "soul":
        soul = asyncio.run(bridge.get_soul())
        print(soul)
        
    elif args.command == "context":
        context = asyncio.run(bridge.get_recent_context(args.limit))
        print(f"\nRecent {len(context)} messages:\n")
        for msg in context:
            role_icon = "You" if msg['role'] == 'user' else "Kimi" if msg['role'] == 'assistant' else "Sys"
            print(f"  [{role_icon}]: {msg['content'][:80]}...")

if __name__ == "__main__":
    main()
