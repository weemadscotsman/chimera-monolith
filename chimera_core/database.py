"""
CHIMERA DATABASE - SQLite + Vector Search
==========================================
Core database for CRM, Knowledge Base, Memory, and all data storage.
"""

import sqlite3
import json
import hashlib
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import pickle


class VectorStore:
    """Simple vector store using numpy for embeddings"""
    
    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.vectors: Dict[str, np.ndarray] = {}
        self.metadata: Dict[str, Dict] = {}
        
    def add(self, id: str, vector: np.ndarray, metadata: Dict = None):
        """Add a vector with metadata"""
        self.vectors[id] = vector
        self.metadata[id] = metadata or {}
        
    def search(self, query_vector: np.ndarray, top_k: int = 5) -> List[Tuple[str, float, Dict]]:
        """Search for similar vectors using cosine similarity"""
        if not self.vectors:
            return []
        
        # Normalize query
        query_norm = query_vector / (np.linalg.norm(query_vector) + 1e-8)
        
        results = []
        for id, vec in self.vectors.items():
            # Cosine similarity
            vec_norm = vec / (np.linalg.norm(vec) + 1e-8)
            similarity = np.dot(query_norm, vec_norm)
            results.append((id, float(similarity), self.metadata.get(id, {})))
        
        # Sort by similarity (descending)
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]
    
    def delete(self, id: str):
        """Delete a vector"""
        self.vectors.pop(id, None)
        self.metadata.pop(id, None)


class ChimeraDatabase:
    """
    Main database for all Chimera data.
    Uses SQLite for structured data and VectorStore for semantic search.
    """
    
    def __init__(self, db_path: str = "./chimera_data/chimera.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Vector stores for different data types
        self.contact_vectors = VectorStore(dimension=384)
        self.knowledge_vectors = VectorStore(dimension=384)
        self.memory_vectors = VectorStore(dimension=384)
        
        # Simple embedding function (can be replaced with better model)
        self._embedding_cache: Dict[str, np.ndarray] = {}
        
        self.init_db()
        
    def init_db(self):
        """Initialize all tables"""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                -- Contacts/CRM
                CREATE TABLE IF NOT EXISTS contacts (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT,
                    company TEXT,
                    role TEXT,
                    source TEXT,
                    interaction_count INTEGER DEFAULT 0,
                    last_contact TEXT,
                    relationship_health INTEGER DEFAULT 50,
                    notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Contact Interactions
                CREATE TABLE IF NOT EXISTS interactions (
                    id TEXT PRIMARY KEY,
                    contact_id TEXT,
                    type TEXT,
                    content TEXT,
                    sentiment TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (contact_id) REFERENCES contacts(id)
                );
                
                -- Knowledge Base
                CREATE TABLE IF NOT EXISTS knowledge (
                    id TEXT PRIMARY KEY,
                    url TEXT,
                    title TEXT,
                    content TEXT,
                    summary TEXT,
                    source_type TEXT,
                    entities TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Memory System
                CREATE TABLE IF NOT EXISTS daily_notes (
                    id TEXT PRIMARY KEY,
                    date TEXT UNIQUE,
                    notes TEXT,
                    conversations TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS distilled_memory (
                    id TEXT PRIMARY KEY,
                    category TEXT,
                    content TEXT,
                    importance INTEGER DEFAULT 5,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Tasks/Action Items
                CREATE TABLE IF NOT EXISTS action_items (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    description TEXT,
                    status TEXT DEFAULT 'pending',
                    source TEXT,
                    contact_id TEXT,
                    due_date TEXT,
                    completed_at TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (contact_id) REFERENCES contacts(id)
                );
                
                -- Social Media Stats
                CREATE TABLE IF NOT EXISTS social_stats (
                    id TEXT PRIMARY KEY,
                    platform TEXT,
                    metric_type TEXT,
                    metric_value REAL,
                    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- API Usage Tracking
                CREATE TABLE IF NOT EXISTS api_usage (
                    id TEXT PRIMARY KEY,
                    provider TEXT,
                    model TEXT,
                    tokens_input INTEGER,
                    tokens_output INTEGER,
                    cost REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- System Logs
                CREATE TABLE IF NOT EXISTS system_logs (
                    id TEXT PRIMARY KEY,
                    level TEXT,
                    component TEXT,
                    message TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Video Ideas
                CREATE TABLE IF NOT EXISTS video_ideas (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    description TEXT,
                    research TEXT,
                    outline TEXT,
                    status TEXT DEFAULT 'idea',
                    asana_link TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Identity/Personality Evolution
                CREATE TABLE IF NOT EXISTS identity_evolution (
                    id TEXT PRIMARY KEY,
                    key TEXT UNIQUE,
                    value TEXT,
                    source TEXT,
                    confidence INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Create indexes
                CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email);
                CREATE INDEX IF NOT EXISTS idx_contacts_company ON contacts(company);
                CREATE INDEX IF NOT EXISTS idx_knowledge_source ON knowledge(source_type);
                CREATE INDEX IF NOT EXISTS idx_interactions_contact ON interactions(contact_id);
                CREATE INDEX IF NOT EXISTS idx_action_items_status ON action_items(status);
            """)
            conn.commit()
    
    def _simple_embed(self, text: str) -> np.ndarray:
        """
        Simple embedding using hash-based approach.
        In production, replace with sentence-transformers or OpenAI embeddings.
        """
        if text in self._embedding_cache:
            return self._embedding_cache[text]
        
        # Simple bag-of-words style embedding
        words = text.lower().split()
        vec = np.zeros(384)
        
        for i, word in enumerate(words[:100]):  # Limit to first 100 words
            # Hash word to position
            hash_val = int(hashlib.md5(word.encode()).hexdigest(), 16)
            pos = hash_val % 384
            vec[pos] += 1.0
        
        # Normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        
        self._embedding_cache[text] = vec
        return vec
    
    # =========================================================================
    # CONTACTS / CRM
    # =========================================================================
    
    def add_contact(self, contact: Dict) -> str:
        """Add or update a contact"""
        contact_id = contact.get('id') or hashlib.md5(
            f"{contact.get('email', '')}:{contact.get('name', '')}".encode()
        ).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO contacts 
                (id, name, email, company, role, source, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                contact_id,
                contact.get('name', ''),
                contact.get('email', ''),
                contact.get('company', ''),
                contact.get('role', ''),
                contact.get('source', ''),
                contact.get('notes', ''),
                datetime.now().isoformat()
            ))
            conn.commit()
        
        # Add to vector store for semantic search
        embed_text = f"{contact.get('name', '')} {contact.get('company', '')} {contact.get('role', '')} {contact.get('notes', '')}"
        vector = self._simple_embed(embed_text)
        self.contact_vectors.add(contact_id, vector, contact)
        
        return contact_id
    
    def get_contact(self, contact_id: str) -> Optional[Dict]:
        """Get a contact by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM contacts WHERE id = ?", (contact_id,)
            ).fetchone()
            return dict(row) if row else None
    
    def search_contacts(self, query: str, limit: int = 10) -> List[Dict]:
        """Search contacts by text (semantic + SQL)"""
        # Try semantic search first
        query_vec = self._simple_embed(query)
        semantic_results = self.contact_vectors.search(query_vec, top_k=limit)
        
        # Also do SQL search
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            pattern = f"%{query}%"
            rows = conn.execute("""
                SELECT * FROM contacts 
                WHERE name LIKE ? OR email LIKE ? OR company LIKE ? OR notes LIKE ?
                ORDER BY relationship_health DESC
                LIMIT ?
            """, (pattern, pattern, pattern, pattern, limit)).fetchall()
            
            results = [dict(row) for row in rows]
            
            # Add semantic results if not already included
            existing_ids = {r['id'] for r in results}
            for id, score, meta in semantic_results:
                if id not in existing_ids:
                    contact = self.get_contact(id)
                    if contact:
                        contact['_semantic_score'] = score
                        results.append(contact)
            
            return results[:limit]
    
    def get_stale_contacts(self, days: int = 30) -> List[Dict]:
        """Get contacts that haven't been contacted recently"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM contacts 
                WHERE last_contact IS NULL 
                   OR julianday('now') - julianday(last_contact) > ?
                ORDER BY relationship_health ASC
            """, (days,)).fetchall()
            return [dict(row) for row in rows]
    
    def add_interaction(self, contact_id: str, interaction_type: str, content: str, sentiment: str = None):
        """Log an interaction with a contact"""
        interaction_id = hashlib.md5(
            f"{contact_id}:{content}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO interactions (id, contact_id, type, content, sentiment)
                VALUES (?, ?, ?, ?, ?)
            """, (interaction_id, contact_id, interaction_type, content, sentiment))
            
            # Update contact's last_contact and interaction_count
            conn.execute("""
                UPDATE contacts 
                SET last_contact = ?, 
                    interaction_count = interaction_count + 1,
                    updated_at = ?
                WHERE id = ?
            """, (datetime.now().isoformat(), datetime.now().isoformat(), contact_id))
            
            conn.commit()
    
    # =========================================================================
    # KNOWLEDGE BASE
    # =========================================================================
    
    def add_knowledge(self, data: Dict) -> str:
        """Add knowledge item (article, video, etc.)"""
        knowledge_id = hashlib.md5(
            f"{data.get('url', '')}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO knowledge 
                (id, url, title, content, summary, source_type, entities)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                knowledge_id,
                data.get('url', ''),
                data.get('title', ''),
                data.get('content', ''),
                data.get('summary', ''),
                data.get('source_type', 'article'),
                json.dumps(data.get('entities', []))
            ))
            conn.commit()
        
        # Add to vector store
        embed_text = f"{data.get('title', '')} {data.get('summary', '')} {data.get('content', '')[:500]}"
        vector = self._simple_embed(embed_text)
        self.knowledge_vectors.add(knowledge_id, vector, data)
        
        return knowledge_id
    
    def query_knowledge(self, query: str, top_k: int = 5) -> List[Dict]:
        """Query knowledge base using semantic search"""
        query_vec = self._simple_embed(query)
        results = self.knowledge_vectors.search(query_vec, top_k=top_k)
        
        knowledge_items = []
        for id, score, meta in results:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM knowledge WHERE id = ?", (id,)
                ).fetchone()
                if row:
                    item = dict(row)
                    item['_similarity'] = score
                    knowledge_items.append(item)
        
        return knowledge_items
    
    def get_recent_knowledge(self, days: int = 7, limit: int = 20) -> List[Dict]:
        """Get recently added knowledge"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM knowledge 
                WHERE julianday('now') - julianday(created_at) <= ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (days, limit)).fetchall()
            return [dict(row) for row in rows]
    
    # =========================================================================
    # MEMORY SYSTEM
    # =========================================================================
    
    def save_daily_notes(self, date: str, notes: str, conversations: List[Dict] = None):
        """Save daily notes and conversations"""
        note_id = hashlib.md5(date.encode()).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO daily_notes (id, date, notes, conversations)
                VALUES (?, ?, ?, ?)
            """, (note_id, date, notes, json.dumps(conversations or [])))
            conn.commit()
        
        # Add to vector store for search
        vector = self._simple_embed(notes)
        self.memory_vectors.add(note_id, vector, {'date': date, 'notes': notes})
    
    def get_daily_notes(self, date: str) -> Optional[Dict]:
        """Get notes for a specific date"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM daily_notes WHERE date = ?", (date,)
            ).fetchone()
            if row:
                result = dict(row)
                result['conversations'] = json.loads(result.get('conversations', '[]'))
                return result
            return None
    
    def add_distilled_memory(self, category: str, content: str, importance: int = 5) -> str:
        """Add a distilled preference/fact"""
        memory_id = hashlib.md5(f"{category}:{content}".encode()).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO distilled_memory 
                (id, category, content, importance, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (memory_id, category, content, importance, datetime.now().isoformat()))
            conn.commit()
        
        return memory_id
    
    def get_distilled_memories(self, category: str = None, min_importance: int = 1) -> List[Dict]:
        """Get distilled memories by category"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if category:
                rows = conn.execute("""
                    SELECT * FROM distilled_memory 
                    WHERE category = ? AND importance >= ?
                    ORDER BY importance DESC, updated_at DESC
                """, (category, min_importance)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT * FROM distilled_memory 
                    WHERE importance >= ?
                    ORDER BY importance DESC, updated_at DESC
                """, (min_importance,)).fetchall()
            return [dict(row) for row in rows]
    
    def search_memory(self, query: str, top_k: int = 5) -> List[Dict]:
        """Search through all memory (daily notes + distilled)"""
        query_vec = self._simple_embed(query)
        results = self.memory_vectors.search(query_vec, top_k=top_k)
        
        memories = []
        for id, score, meta in results:
            memories.append({
                'id': id,
                'similarity': score,
                'content': meta.get('notes', ''),
                'date': meta.get('date', '')
            })
        
        return memories
    
    # =========================================================================
    # ACTION ITEMS / TASKS
    # =========================================================================
    
    def add_action_item(self, title: str, description: str = None, 
                       source: str = None, contact_id: str = None,
                       due_date: str = None) -> str:
        """Add an action item/task"""
        item_id = hashlib.md5(
            f"{title}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO action_items (id, title, description, source, contact_id, due_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (item_id, title, description, source, contact_id, due_date))
            conn.commit()
        
        return item_id
    
    def get_action_items(self, status: str = 'pending', limit: int = 50) -> List[Dict]:
        """Get action items by status"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT a.*, c.name as contact_name 
                FROM action_items a
                LEFT JOIN contacts c ON a.contact_id = c.id
                WHERE a.status = ?
                ORDER BY a.created_at DESC
                LIMIT ?
            """, (status, limit)).fetchall()
            return [dict(row) for row in rows]
    
    def complete_action_item(self, item_id: str):
        """Mark action item as complete"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE action_items 
                SET status = 'completed', completed_at = ?
                WHERE id = ?
            """, (datetime.now().isoformat(), item_id))
            conn.commit()
    
    # =========================================================================
    # LOGGING
    # =========================================================================
    
    def log(self, level: str, component: str, message: str):
        """Add system log entry"""
        log_id = hashlib.md5(
            f"{level}:{component}:{message}:{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO system_logs (id, level, component, message)
                VALUES (?, ?, ?, ?)
            """, (log_id, level, component, message))
            conn.commit()
    
    def get_logs(self, level: str = None, component: str = None, limit: int = 100) -> List[Dict]:
        """Get system logs"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            if level and component:
                rows = conn.execute("""
                    SELECT * FROM system_logs 
                    WHERE level = ? AND component = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (level, component, limit)).fetchall()
            elif level:
                rows = conn.execute("""
                    SELECT * FROM system_logs 
                    WHERE level = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (level, limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT * FROM system_logs 
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (limit,)).fetchall()
            
            return [dict(row) for row in rows]
    
    # =========================================================================
    # STATS & ANALYTICS
    # =========================================================================
    
    def get_stats(self) -> Dict:
        """Get database statistics"""
        with sqlite3.connect(self.db_path) as conn:
            stats = {}
            
            tables = ['contacts', 'knowledge', 'daily_notes', 'action_items', 
                     'distilled_memory', 'interactions']
            
            for table in tables:
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                stats[table] = count
            
            # Recent activity
            recent_contacts = conn.execute("""
                SELECT COUNT(*) FROM contacts 
                WHERE julianday('now') - julianday(created_at) <= 7
            """).fetchone()[0]
            
            pending_tasks = conn.execute("""
                SELECT COUNT(*) FROM action_items WHERE status = 'pending'
            """).fetchone()[0]
            
            stats['recent_contacts'] = recent_contacts
            stats['pending_tasks'] = pending_tasks
            
            return stats


# Singleton instance
_db_instance = None

def get_database(db_path: str = "./chimera_data/chimera.db") -> ChimeraDatabase:
    """Get or create database singleton"""
    global _db_instance
    if _db_instance is None:
        _db_instance = ChimeraDatabase(db_path)
    return _db_instance
