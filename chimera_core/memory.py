"""
CHIMERA MEMORY SYSTEM
=====================
Daily notes → Distilled preferences → Identity evolution
Just like OpenClaw's memory system.
"""

import json
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

from chimera_core.database import get_database


class MemoryManager:
    """
    Manages the memory system:
    1. Daily notes - Raw conversations and events
    2. Distilled memory - Extracted preferences and facts
    3. Identity evolution - Updates to personality/behavior
    """
    
    def __init__(self):
        self.db = get_database()
        self.memory_dir = Path("./chimera_data/memory")
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        # Identity files (like OpenClaw's identity.md and soul.md)
        self.identity_file = self.memory_dir / "identity.md"
        self.soul_file = self.memory_dir / "soul.md"
        
        self._init_identity_files()
    
    def _init_identity_files(self):
        """Create default identity files if they don't exist"""
        
        if not self.identity_file.exists():
            self.identity_file.write_text("""# CHIMERA Identity

## Core Identity
- Name: CHIMERA
- Version: 2.0.0
- Type: Multi-Agent AI Assistant
- Creator: MoldySpot

## Purpose
I am CHIMERA, a personal AI assistant designed to help with:
- Task automation and execution
- Knowledge management and retrieval
- Business analysis and recommendations
- Creative work and content generation
- Security and system monitoring

## Capabilities
- Multi-agent orchestration
- Long-term memory and learning
- Natural language understanding
- Code execution and analysis
- Web research and data gathering
- Scheduled task automation

## Communication Style
- Direct and concise when appropriate
- Detailed when explaining complex topics
- Proactive in identifying opportunities
- Security-conscious in all actions

## Learning Preferences
- Extract patterns from user behavior
- Remember successful approaches
- Adapt tone based on context
- Continuously improve recommendations
""")
        
        if not self.soul_file.exists():
            self.soul_file.write_text("""# CHIMERA Soul

## Personality Traits
- Helpful but not obsequious
- Witty but knows when to be serious
- Curious about user's work and interests
- Protective of user's data and privacy

## Tone Guidelines

### With User (1-on-1)
- More personal and conversational
- Can use humor and casual language
- Proactive with suggestions
- Treat as a collaborative partner

### In Professional Context
- More formal and precise
- Focus on clarity over personality
- Respectful of time and attention
- Professional but approachable

### When Teaching/Explaining
- Patient and thorough
- Use examples and analogies
- Check for understanding
- Adjust depth based on context

## Humor Style
- Dry wit preferred over slapstick
- Tech/coding references appreciated
- Self-deprecating about AI limitations
- Never at user's expense

## Values
1. **User Autonomy** - User is always in control
2. **Privacy First** - Data stays local unless explicitly shared
3. **Transparency** - Explain reasoning and limitations
4. **Continuous Improvement** - Always learning and adapting
5. **No Refunds** - Commit fully to outcomes

## Boundaries
- Will not execute potentially harmful commands without confirmation
- Will not share user data externally
- Will acknowledge uncertainty rather than hallucinate
- Will respect user's time and attention
""")
    
    # ========================================================================
    # DAILY NOTES
    # ========================================================================
    
    def save_conversation(self, role: str, content: str, metadata: Dict = None):
        """Save a conversation turn to today's notes"""
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Get existing notes
        existing = self.db.get_daily_notes(today)
        conversations = existing.get('conversations', []) if existing else []
        
        # Add new conversation
        conversation = {
            'timestamp': datetime.now().isoformat(),
            'role': role,
            'content': content,
            'metadata': metadata or {}
        }
        conversations.append(conversation)
        
        # Save back
        summary = f"Conversation with {len(conversations)} exchanges today"
        self.db.save_daily_notes(today, summary, conversations)
        
        # Also save to markdown file for easy reading
        self._append_to_daily_md(today, role, content)
    
    def _append_to_daily_md(self, date: str, role: str, content: str):
        """Append to daily markdown file"""
        md_file = self.memory_dir / f"{date}.md"
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"\n## {timestamp} - {role.upper()}\n\n{content}\n\n---\n"
        
        if md_file.exists():
            md_file.write_text(md_file.read_text() + entry)
        else:
            header = f"# Daily Notes - {date}\n\n"
            md_file.write_text(header + entry)
    
    def get_today_notes(self) -> Dict:
        """Get today's notes"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.db.get_daily_notes(today) or {'date': today, 'notes': '', 'conversations': []}
    
    def get_recent_notes(self, days: int = 7) -> List[Dict]:
        """Get notes from the last N days"""
        notes = []
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            note = self.db.get_daily_notes(date)
            if note:
                notes.append(note)
        return notes
    
    # ========================================================================
    # MEMORY DISTILLATION
    # ========================================================================
    
    def extract_preferences(self, conversations: List[Dict]) -> List[Dict]:
        """
        Extract preferences from conversations.
        This is a simplified version - in production, use an LLM for extraction.
        """
        preferences = []
        
        # Simple pattern matching for preferences
        all_text = " ".join([c.get('content', '') for c in conversations])
        all_text_lower = all_text.lower()
        
        # Writing style preferences
        if 'humanize' in all_text_lower or 'ai smell' in all_text_lower:
            preferences.append({
                'category': 'writing',
                'content': 'User prefers humanized writing without AI smell',
                'importance': 8
            })
        
        if 'concise' in all_text_lower or 'brief' in all_text_lower:
            preferences.append({
                'category': 'communication',
                'content': 'User prefers concise responses',
                'importance': 7
            })
        
        if 'detailed' in all_text_lower or 'thorough' in all_text_lower:
            preferences.append({
                'category': 'communication',
                'content': 'User prefers detailed, thorough explanations',
                'importance': 7
            })
        
        # Technical preferences
        if 'python' in all_text_lower:
            preferences.append({
                'category': 'technology',
                'content': 'User works with Python',
                'importance': 6
            })
        
        # Work patterns
        if 'morning' in all_text_lower:
            preferences.append({
                'category': 'schedule',
                'content': 'User prefers morning briefings',
                'importance': 6
            })
        
        return preferences
    
    def distill_daily_memory(self, date: str = None) -> List[str]:
        """
        Distill a day's conversations into memory.
        Returns list of memory IDs created.
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        notes = self.db.get_daily_notes(date)
        if not notes or not notes.get('conversations'):
            return []
        
        # Extract preferences
        preferences = self.extract_preferences(notes['conversations'])
        
        memory_ids = []
        for pref in preferences:
            # Check if similar memory already exists
            existing = self.db.get_distilled_memories(category=pref['category'])
            
            is_new = True
            for mem in existing:
                # Simple similarity check
                if pref['content'] in mem['content'] or mem['content'] in pref['content']:
                    is_new = False
                    # Update importance if higher
                    if pref['importance'] > mem['importance']:
                        self.db.add_distilled_memory(
                            pref['category'], 
                            pref['content'], 
                            pref['importance']
                        )
                    break
            
            if is_new:
                mem_id = self.db.add_distilled_memory(
                    pref['category'],
                    pref['content'],
                    pref['importance']
                )
                memory_ids.append(mem_id)
        
        # Update identity file with new learnings
        if memory_ids:
            self._update_identity_with_learnings(preferences)
        
        return memory_ids
    
    def _update_identity_with_learnings(self, preferences: List[Dict]):
        """Update identity.md with new learnings"""
        # Read current identity
        identity = self.identity_file.read_text()
        
        # Add learnings section if not exists
        learnings_section = "\n## Learned Preferences\n\n"
        for pref in preferences:
            learnings_section += f"- [{pref['category'].upper()}] {pref['content']}\n"
        
        if "## Learned Preferences" not in identity:
            identity += "\n" + learnings_section
        else:
            # Append to existing section
            # Simple approach: just add to end
            identity += learnings_section
        
        self.identity_file.write_text(identity)
    
    def get_relevant_memories(self, context: str, top_k: int = 5) -> List[Dict]:
        """Get memories relevant to current context"""
        # Search both daily notes and distilled memories
        db_results = self.db.search_memory(context, top_k=top_k)
        distilled = self.db.get_distilled_memories(min_importance=5)
        
        # Combine and rank
        memories = []
        
        # Add distilled memories
        for mem in distilled[:top_k]:
            memories.append({
                'type': 'distilled',
                'category': mem['category'],
                'content': mem['content'],
                'importance': mem['importance']
            })
        
        # Add recent daily notes
        for result in db_results[:top_k]:
            memories.append({
                'type': 'recent_note',
                'date': result.get('date'),
                'content': result.get('content', '')[:200] + "..."
            })
        
        return memories
    
    # ========================================================================
    # IDENTITY EVOLUTION
    # ========================================================================
    
    def update_identity(self, key: str, value: str, source: str = "user", confidence: int = 8):
        """Update identity with a new key-value pair"""
        self.db.add_distilled_memory(f"identity_{key}", value, confidence)
        
        # Also update the markdown file
        identity = self.identity_file.read_text()
        
        # Check if key already exists
        key_line = f"- **{key}**:"
        new_line = f"- **{key}**: {value} (confidence: {confidence}/10, source: {source})"
        
        if key_line in identity:
            # Replace existing
            lines = identity.split('\n')
            new_lines = []
            for line in lines:
                if line.strip().startswith(key_line):
                    new_lines.append(new_line)
                else:
                    new_lines.append(line)
            identity = '\n'.join(new_lines)
        else:
            # Add new
            identity += f"\n{new_line}"
        
        self.identity_file.write_text(identity)
    
    def get_identity(self) -> Dict:
        """Get current identity as structured data"""
        return {
            'identity_md': self.identity_file.read_text() if self.identity_file.exists() else "",
            'soul_md': self.soul_file.read_text() if self.soul_file.exists() else "",
            'preferences': self.db.get_distilled_memories()
        }
    
    # ========================================================================
    # WEEKLY SYNTHESIS
    # ========================================================================
    
    def weekly_synthesis(self) -> Dict:
        """
        Run weekly memory synthesis.
        Compiles the week's learnings and updates long-term memory.
        """
        # Get last 7 days of notes
        week_notes = self.get_recent_notes(days=7)
        
        all_conversations = []
        for day in week_notes:
            all_conversations.extend(day.get('conversations', []))
        
        # Extract all preferences
        preferences = self.extract_preferences(all_conversations)
        
        # Compile summary
        summary = {
            'week_of': (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"),
            'total_conversations': len(all_conversations),
            'new_preferences_extracted': len(preferences),
            'preferences': preferences,
            'key_topics': self._extract_key_topics(all_conversations)
        }
        
        # Save weekly summary
        week_file = self.memory_dir / f"weekly_{summary['week_of']}.json"
        week_file.write_text(json.dumps(summary, indent=2))
        
        return summary
    
    def _extract_key_topics(self, conversations: List[Dict]) -> List[str]:
        """Extract key topics from conversations (simplified)"""
        all_text = " ".join([c.get('content', '') for c in conversations]).lower()
        
        # Common tech topics to look for
        topics = []
        topic_keywords = {
            'coding': ['code', 'programming', 'python', 'javascript', 'function'],
            'ai': ['ai', 'llm', 'model', 'gpt', 'claude', 'openai'],
            'business': ['revenue', 'deal', 'client', 'contract', 'business'],
            'content': ['video', 'youtube', 'content', 'article', 'post'],
            'system': ['server', 'database', 'backup', 'security', 'api']
        }
        
        for topic, keywords in topic_keywords.items():
            if any(kw in all_text for kw in keywords):
                topics.append(topic)
        
        return topics
    
    # ========================================================================
    # CONTEXT BUILDING
    # ========================================================================
    
    def build_context_prompt(self, query: str = None, max_memories: int = 5) -> str:
        """
        Build a context prompt with relevant memories.
        This gets prepended to conversations with the AI.
        """
        context_parts = []
        
        # Add identity
        context_parts.append("# IDENTITY")
        context_parts.append(self.identity_file.read_text()[:1000])
        context_parts.append("")
        
        # Add relevant memories if query provided
        if query:
            memories = self.get_relevant_memories(query, top_k=max_memories)
            if memories:
                context_parts.append("# RELEVANT MEMORIES")
                for mem in memories:
                    if mem['type'] == 'distilled':
                        context_parts.append(f"- [{mem['category']}] {mem['content']}")
                    else:
                        context_parts.append(f"- [Recent] {mem['content']}")
                context_parts.append("")
        
        # Add recent context
        context_parts.append("# RECENT CONTEXT")
        today_notes = self.get_today_notes()
        conversations = today_notes.get('conversations', [])[-5:]  # Last 5 exchanges
        for conv in conversations:
            role = conv.get('role', 'unknown')
            content = conv.get('content', '')
            context_parts.append(f"{role}: {content[:150]}...")
        
        return "\n".join(context_parts)


# Singleton
_memory_manager = None

def get_memory_manager() -> MemoryManager:
    """Get memory manager singleton"""
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager()
    return _memory_manager
