import sqlite3
"""
CHIMERA KNOWLEDGE BASE
======================
Personal knowledge base with URL ingestion, RAG search, and entity extraction.
"""

import re
import json
import hashlib
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path
from dataclasses import dataclass, asdict

from chimera_core.database import get_database


@dataclass
class KnowledgeItem:
    """Knowledge base item"""
    id: str = None
    url: str = ""
    title: str = ""
    content: str = ""
    summary: str = ""
    source_type: str = "article"  # article, video, tweet, pdf
    entities: List[str] = None
    created_at: str = None
    
    def __post_init__(self):
        if self.id is None:
            self.id = hashlib.md5(
                f"{self.url}:{datetime.now().isoformat()}".encode()
            ).hexdigest()[:16]
        if self.entities is None:
            self.entities = []
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


class KnowledgeManager:
    """Personal Knowledge Base Manager"""
    
    def __init__(self):
        self.db = get_database()
        self.knowledge_dir = Path("./chimera_data/knowledge")
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        
        # User agent for fetching
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0'
        }
    
    # ========================================================================
    # URL INGESTION
    # ========================================================================
    
    def ingest_url(self, url: str, source_type: str = None) -> Optional[str]:
        """
        Ingest a URL into the knowledge base.
        Supports: articles, YouTube videos, X/Twitter posts, PDFs
        """
        url_lower = url.lower()
        
        # Detect source type if not provided
        if not source_type:
            if 'youtube.com' in url_lower or 'youtu.be' in url_lower:
                source_type = 'video'
            elif 'x.com' in url_lower or 'twitter.com' in url_lower:
                source_type = 'tweet'
            elif url_lower.endswith('.pdf'):
                source_type = 'pdf'
            else:
                source_type = 'article'
        
        # Route to appropriate handler
        if source_type == 'tweet':
            return self._ingest_tweet(url)
        elif source_type == 'video':
            return self._ingest_video(url)
        elif source_type == 'pdf':
            return self._ingest_pdf(url)
        else:
            return self._ingest_article(url)
    
    def _ingest_article(self, url: str) -> Optional[str]:
        """Ingest a web article"""
        try:
            # Fetch the page
            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=10) as response:
                html = response.read().decode('utf-8', errors='ignore')
            
            # Extract title
            title_match = re.search(r'<title[^>]*>([^<]+)</title>', html, re.IGNORECASE)
            title = title_match.group(1).strip() if title_match else url
            
            # Extract content (simplified - just get text from body)
            # Remove scripts and styles
            html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
            
            # Get text content
            text = re.sub(r'<[^>]+>', ' ', html)
            text = re.sub(r'\s+', ' ', text).strip()
            
            # Limit content length
            content = text[:10000]  # First 10k chars
            
            # Generate summary (first few sentences)
            sentences = re.split(r'[.!?]+', content)
            summary = '. '.join(sentences[:3])[:500] + '...' if len(sentences) > 3 else content[:500]
            
            # Extract entities (simple keyword extraction)
            entities = self._extract_entities(content)
            
            # Create knowledge item
            item = KnowledgeItem(
                url=url,
                title=title,
                content=content,
                summary=summary,
                source_type='article',
                entities=entities
            )
            
            return self._save_item(item)
            
        except Exception as e:
            print(f"[ERROR] Failed to ingest article {url}: {e}")
            return None
    
    def _ingest_tweet(self, url: str) -> Optional[str]:
        """Ingest a tweet/X post"""
        try:
            # Try to extract tweet ID
            tweet_id = None
            patterns = [
                r'x\.com/\w+/status/(\d+)',
                r'twitter\.com/\w+/status/(\d+)',
            ]
            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    tweet_id = match.group(1)
                    break
            
            # Try fxtwitter for better extraction
            fxtwitter_url = url.replace('x.com', 'fxtwitter.com').replace('twitter.com', 'fxtwitter.com')
            
            try:
                req = urllib.request.Request(fxtwitter_url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=10) as response:
                    html = response.read().decode('utf-8', errors='ignore')
                
                # Extract tweet text from meta tags
                text_match = re.search(r'<meta[^>]*property="og:description"[^>]*content="([^"]*)"', html)
                text = text_match.group(1) if text_match else ""
                
                # Extract author
                author_match = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^:]*)', html)
                author = author_match.group(1) if author_match else "Unknown"
                
                title = f"Post by {author}"
                
            except:
                # Fallback: just use URL as content
                title = "X Post"
                text = url
            
            # Check for linked articles in the tweet
            linked_content = ""
            urls = re.findall(r'https?://[^\s]+', text)
            for linked_url in urls[:1]:  # Just first URL
                if 'x.com' not in linked_url and 'twitter.com' not in linked_url:
                    linked_item = self._ingest_article(linked_url)
                    if linked_item:
                        linked_content = f"\n\nLinked article: {linked_url}"
            
            content = text + linked_content
            
            item = KnowledgeItem(
                url=url,
                title=title,
                content=content[:2000],
                summary=text[:300],
                source_type='tweet',
                entities=self._extract_entities(content)
            )
            
            return self._save_item(item)
            
        except Exception as e:
            print(f"[ERROR] Failed to ingest tweet {url}: {e}")
            return None
    
    def _ingest_video(self, url: str) -> Optional[str]:
        """Ingest a YouTube video (metadata only)"""
        try:
            # Extract video ID
            video_id = None
            patterns = [
                r'youtube\.com/watch\?v=([^&]+)',
                r'youtu\.be/([^?]+)',
                r'youtube\.com/embed/([^?]+)',
            ]
            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    video_id = match.group(1)
                    break
            
            if not video_id:
                return None
            
            # Try to get video info from oEmbed
            oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url)}&format=json"
            
            try:
                req = urllib.request.Request(oembed_url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=10) as response:
                    data = json.loads(response.read().decode())
                    title = data.get('title', 'YouTube Video')
                    author = data.get('author_name', 'Unknown')
            except:
                title = f"YouTube Video ({video_id})"
                author = "Unknown"
            
            content = f"Video by {author}: {title}\nURL: {url}"
            
            item = KnowledgeItem(
                url=url,
                title=title,
                content=content,
                summary=f"YouTube video by {author}: {title[:200]}",
                source_type='video',
                entities=self._extract_entities(title)
            )
            
            return self._save_item(item)
            
        except Exception as e:
            print(f"[ERROR] Failed to ingest video {url}: {e}")
            return None
    
    def _ingest_pdf(self, url: str) -> Optional[str]:
        """Ingest a PDF (simplified - just store metadata)"""
        # For PDFs, we'd need PyPDF2 or similar
        # For now, just store the URL
        item = KnowledgeItem(
            url=url,
            title=f"PDF: {url.split('/')[-1]}",
            content=f"PDF document at {url}",
            summary=f"PDF document: {url}",
            source_type='pdf'
        )
        return self._save_item(item)
    
    def _save_item(self, item: KnowledgeItem) -> str:
        """Save knowledge item to database"""
        item_dict = asdict(item)
        knowledge_id = self.db.add_knowledge(item_dict)
        
        # Also save to file for easy access
        item_file = self.knowledge_dir / f"{knowledge_id}.json"
        item_file.write_text(json.dumps(item_dict, indent=2))
        
        return knowledge_id
    
    def _extract_entities(self, text: str) -> List[str]:
        """Extract named entities from text (simplified)"""
        entities = []
        text_lower = text.lower()
        
        # Company/tech entities
        tech_entities = [
            'openai', 'anthropic', 'google', 'microsoft', 'apple', 'amazon',
            'meta', 'facebook', 'twitter', 'x', 'youtube', 'netflix',
            'tesla', 'spacex', 'nvidia', 'intel', 'amd', 'oracle',
            'python', 'javascript', 'typescript', 'react', 'node',
            'ai', 'llm', 'gpt', 'claude', 'gemini', 'llama'
        ]
        
        for entity in tech_entities:
            if entity in text_lower:
                entities.append(entity.title() if entity not in ['ai', 'llm', 'gpt'] else entity.upper())
        
        # Extract @mentions and #hashtags
        mentions = re.findall(r'@(\w+)', text)
        hashtags = re.findall(r'#(\w+)', text)
        entities.extend([f"@{m}" for m in mentions])
        entities.extend([f"#{h}" for h in hashtags])
        
        return list(set(entities))[:20]  # Deduplicate and limit
    
    # ========================================================================
    # RAG SEARCH
    # ========================================================================
    
    def query(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Query knowledge base using RAG (Retrieval-Augmented Generation).
        Returns most relevant knowledge items.
        """
        return self.db.query_knowledge(query, top_k=top_k)
    
    def search_by_entity(self, entity: str) -> List[Dict]:
        """Search knowledge by entity/tag"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM knowledge 
                WHERE entities LIKE ?
                ORDER BY created_at DESC
            """, (f'%"{entity}"%',)).fetchall()
            
            results = []
            for row in rows:
                item = dict(row)
                item['entities'] = json.loads(item.get('entities', '[]'))
                results.append(item)
            
            return results
    
    def get_recent(self, days: int = 7, limit: int = 20) -> List[Dict]:
        """Get recently added knowledge"""
        return self.db.get_recent_knowledge(days=days, limit=limit)
    
    def get_by_type(self, source_type: str, limit: int = 20) -> List[Dict]:
        """Get knowledge by source type"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM knowledge 
                WHERE source_type = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (source_type, limit)).fetchall()
            return [dict(row) for row in rows]
    
    # ========================================================================
    # KNOWLEDGE COMPILATION
    # ========================================================================
    
    def compile_knowledge_summary(self, topic: str = None, days: int = 7) -> str:
        """
        Compile a summary of recent knowledge.
        Useful for daily briefings.
        """
        items = self.get_recent(days=days, limit=20)
        
        if not items:
            return "No new knowledge items in the last 7 days."
        
        summary_parts = [f"## Knowledge Summary ({len(items)} items)\n"]
        
        # Group by type
        by_type = {}
        for item in items:
            t = item.get('source_type', 'article')
            by_type.setdefault(t, []).append(item)
        
        for t, t_items in by_type.items():
            summary_parts.append(f"\n### {t.title()}s ({len(t_items)})\n")
            for item in t_items[:5]:  # Top 5 per type
                title = item.get('title', 'Untitled')[:80]
                url = item.get('url', '')
                summary = item.get('summary', '')[:150]
                entities = json.loads(item.get('entities', '[]'))
                
                summary_parts.append(f"- **{title}**")
                if summary:
                    summary_parts.append(f"  {summary}...")
                if entities:
                    summary_parts.append(f"  Tags: {', '.join(entities[:5])}")
                summary_parts.append("")
        
        return "\n".join(summary_parts)
    
    def find_related(self, knowledge_id: str, top_k: int = 3) -> List[Dict]:
        """Find knowledge items related to a given item"""
        # Get the item
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM knowledge WHERE id = ?", (knowledge_id,)
            ).fetchone()
            
            if not row:
                return []
            
            item = dict(row)
            entities = json.loads(item.get('entities', '[]'))
        
        # Search by entities
        related = []
        for entity in entities[:3]:
            entity_items = self.search_by_entity(entity)
            for ei in entity_items:
                if ei['id'] != knowledge_id and ei not in related:
                    related.append(ei)
        
        # Also search by content similarity
        similar = self.query(item.get('title', ''), top_k=top_k)
        for sim in similar:
            if sim['id'] != knowledge_id and sim not in related:
                related.append(sim)
        
        return related[:top_k]
    
    # ========================================================================
    # STATS
    # ========================================================================
    
    def get_stats(self) -> Dict:
        """Get knowledge base statistics"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            total = conn.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]
            
            by_type = {}
            for row in conn.execute("SELECT source_type, COUNT(*) FROM knowledge GROUP BY source_type"):
                by_type[row[0]] = row[1]
            
            recent = conn.execute("""
                SELECT COUNT(*) FROM knowledge 
                WHERE julianday('now') - julianday(created_at) <= 7
            """).fetchone()[0]
            
            return {
                'total_items': total,
                'by_type': by_type,
                'recent_this_week': recent
            }


# Singleton
_knowledge_manager = None

def get_knowledge() -> KnowledgeManager:
    """Get knowledge manager singleton"""
    global _knowledge_manager
    if _knowledge_manager is None:
        _knowledge_manager = KnowledgeManager()
    return _knowledge_manager
