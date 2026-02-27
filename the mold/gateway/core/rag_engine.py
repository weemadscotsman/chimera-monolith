"""
RAG (Retrieval-Augmented Generation) Engine
Supports: Document ingestion, chunking, embedding, semantic search
"""
import os
import re
import json
import hashlib
import asyncio
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime

@dataclass
class Document:
    id: str
    source: str
    content: str
    chunks: List[str]
    metadata: Dict[str, Any]
    created_at: str

@dataclass
class SearchResult:
    content: str
    source: str
    score: float
    metadata: Dict[str, Any]

class SimpleEmbedding:
    """Simple embedding using TF-IDF-like approach (fallback when no API)"""
    
    def __init__(self):
        self.vocab = {}
        self.idf = {}
    
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization"""
        return re.findall(r'\b[a-zA-Z]+\b', text.lower())
    
    def _compute_vector(self, text: str) -> Dict[str, float]:
        """Compute TF-IDF vector"""
        tokens = self._tokenize(text)
        if not tokens:
            return {}
        
        # Term frequency
        tf = {}
        for token in tokens:
            tf[token] = tf.get(token, 0) + 1
        
        # Normalize
        total = len(tokens)
        for token in tf:
            tf[token] /= total
        
        return tf
    
    def similarity(self, text1: str, text2: str) -> float:
        """Compute cosine similarity between two texts"""
        vec1 = self._compute_vector(text1)
        vec2 = self._compute_vector(text2)
        
        if not vec1 or not vec2:
            return 0.0
        
        # Dot product
        dot = sum(vec1.get(k, 0) * vec2.get(k, 0) for k in set(vec1) | set(vec2))
        
        # Magnitudes
        mag1 = sum(v**2 for v in vec1.values()) ** 0.5
        mag2 = sum(v**2 for v in vec2.values()) ** 0.5
        
        if mag1 == 0 or mag2 == 0:
            return 0.0
        
        return dot / (mag1 * mag2)

class RAGEngine:
    """Retrieval-Augmented Generation Engine"""
    
    def __init__(self, storage_path: str = "./knowledge_base"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.knowledge_bases: Dict[str, Dict] = {}
        self.documents: Dict[str, Document] = {}
        self.embedder = SimpleEmbedding()
        self._lock = asyncio.Lock()
    
    async def create_knowledge_base(self, kb_id: str, name: str, description: str = ""):
        """Create a new knowledge base"""
        async with self._lock:
            kb_path = self.storage_path / kb_id
            kb_path.mkdir(exist_ok=True)
            
            self.knowledge_bases[kb_id] = {
                'id': kb_id,
                'name': name,
                'description': description,
                'created_at': datetime.now().isoformat(),
                'document_count': 0,
                'chunk_count': 0
            }
            
            # Save metadata
            with open(kb_path / 'meta.json', 'w') as f:
                json.dump(self.knowledge_bases[kb_id], f, indent=2)
    
    async def list_knowledge_bases(self) -> List[Dict]:
        """List all knowledge bases"""
        return list(self.knowledge_bases.values())
    
    async def ingest(self, kb_id: str, source: str, content: Optional[str] = None) -> str:
        """Ingest a document into knowledge base"""
        async with self._lock:
            if kb_id not in self.knowledge_bases:
                raise ValueError(f"Knowledge base {kb_id} not found")
            
            # Load content if path provided
            if content is None:
                source_path = Path(source)
                if source_path.exists():
                    content = source_path.read_text(encoding='utf-8', errors='ignore')
                else:
                    raise ValueError(f"Source not found: {source}")
            
            # Generate document ID
            doc_id = hashlib.md5(f"{source}:{content[:100]}".encode()).hexdigest()[:16]
            
            # Chunk the document
            chunks = self._chunk_text(content)
            
            # Create document
            doc = Document(
                id=doc_id,
                source=source,
                content=content,
                chunks=chunks,
                metadata={
                    'size': len(content),
                    'chunks': len(chunks),
                    'source_type': 'file' if Path(source).exists() else 'text'
                },
                created_at=datetime.now().isoformat()
            )
            
            self.documents[doc_id] = doc
            
            # Save to disk
            kb_path = self.storage_path / kb_id
            with open(kb_path / f"{doc_id}.json", 'w') as f:
                json.dump({
                    'id': doc.id,
                    'source': doc.source,
                    'content': doc.content,
                    'chunks': doc.chunks,
                    'metadata': doc.metadata,
                    'created_at': doc.created_at
                }, f, indent=2)
            
            # Update KB stats
            self.knowledge_bases[kb_id]['document_count'] += 1
            self.knowledge_bases[kb_id]['chunk_count'] += len(chunks)
            
            return doc_id
    
    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Try to break at sentence or word boundary
            if end < len(text):
                # Look for sentence end
                for i in range(min(end + 100, len(text)) - 1, end - 1, -1):
                    if text[i] in '.!?\n':
                        end = i + 1
                        break
                else:
                    # Break at word boundary
                    for i in range(end, min(end + 50, len(text))):
                        if text[i].isspace():
                            end = i
                            break
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - overlap
        
        return chunks
    
    async def query(self, kb_id: str, query: str, top_k: int = 5) -> List[SearchResult]:
        """Query knowledge base"""
        if kb_id not in self.knowledge_bases:
            return []
        
        # Load documents for this KB if not loaded
        kb_path = self.storage_path / kb_id
        if kb_path.exists():
            for doc_file in kb_path.glob('*.json'):
                if doc_file.name == 'meta.json':
                    continue
                
                doc_id = doc_file.stem
                if doc_id not in self.documents:
                    try:
                        with open(doc_file, 'r') as f:
                            data = json.load(f)
                            self.documents[doc_id] = Document(**data)
                    except:
                        pass
        
        # Score all chunks
        scores = []
        for doc_id, doc in self.documents.items():
            for i, chunk in enumerate(doc.chunks):
                score = self.embedder.similarity(query, chunk)
                scores.append((score, doc, chunk, i))
        
        # Sort by score and get top-k
        scores.sort(key=lambda x: x[0], reverse=True)
        
        results = []
        for score, doc, chunk, idx in scores[:top_k]:
            if score > 0.1:  # Minimum relevance threshold
                results.append(SearchResult(
                    content=chunk,
                    source=doc.source,
                    score=score,
                    metadata={'chunk_index': idx, **doc.metadata}
                ))
        
        return results
    
    async def delete_knowledge_base(self, kb_id: str):
        """Delete a knowledge base"""
        async with self._lock:
            if kb_id in self.knowledge_bases:
                del self.knowledge_bases[kb_id]
            
            kb_path = self.storage_path / kb_id
            if kb_path.exists():
                import shutil
                shutil.rmtree(kb_path)
    
    def format_context(self, results: List[SearchResult], max_length: int = 3000) -> str:
        """Format search results as context for LLM"""
        if not results:
            return ""
        
        context_parts = []
        current_length = 0
        
        for i, result in enumerate(results, 1):
            part = f"[Document {i}] Source: {result.source}\n{result.content}\n\n"
            if current_length + len(part) > max_length:
                break
            context_parts.append(part)
            current_length += len(part)
        
        return "".join(context_parts)
