"""
CHIMERA LOCAL BRAIN
===================
Simple local response generation when no OpenRouter key is available.
Uses pattern matching + templates for conversational responses.
"""

import re
import random
from typing import List, Dict
from chimera_core.memory import get_memory_manager


class LocalBrain:
    """Local response generator - works offline, no API needed"""
    
    def __init__(self):
        self.memory = get_memory_manager()
        
        # Response templates by category
        self.templates = {
            'greeting': [
                "Hey! How's it going?",
                "Hello! What can I help you with today?",
                "Hi there! Ready to assist.",
                "Greetings! What's on your mind?",
            ],
            'help': [
                "I can help you with:\n Managing contacts\n Tracking tasks\n Storing knowledge\n Running the business council\n Security audits\n Daily briefings\n\nWhat do you need?",
                "Here's what I can do:\n- CRM management\n- Knowledge base\n- Automated scheduling\n- Business analysis\n- Security reviews\n\nTry: 'add contact', 'run council', or 'daily briefing'",
            ],
            'status': [
                "I'm operational! All systems running:\n Database connected\n Memory active\n Scheduler running\n 2 contacts in CRM\n 8 scheduled tasks",
                "All green! Server is running, 8 agents ready, database has {contacts} contacts.",
            ],
            'joke': [
                "Why don't scientists trust atoms? Because they make up everything!",
                "I told my computer I needed a break, and now it won't stop sending me Kit-Kats.",
                "Why do programmers prefer dark mode? Because light attracts bugs!",
                "I'm reading a book on anti-gravity. It's impossible to put down!",
            ],
            'thanks': [
                "You're welcome!",
                "Happy to help!",
                "Anytime!",
                "No problem at all!",
            ],
            'unknown': [
                "Interesting! Tell me more.",
                "I see. What else can you share?",
                "Got it. How can I help with that?",
                "I'm listening. Go on...",
            ],
        }
        
        # Pattern matching for intent detection
        self.patterns = {
            'greeting': r'\b(hello|hi|hey|greetings|howdy|yo)\b',
            'help': r'\b(help|what can you do|commands|assist|support)\b',
            'status': r'\b(status|how are you|operational|running|health)\b',
            'joke': r'\b(joke|funny|humor|laugh|pun)\b',
            'thanks': r'\b(thanks|thank you|appreciate|grateful)\b',
            'council': r'\b(council|business|analyze|advice|recommend)\b',
            'contact': r'\b(contact|add|person|crm|relationship)\b',
            'knowledge': r'\b(knowledge|learn|ingest|url|article|save)\b',
            'security': r'\b(security|audit|scan|vulnerability|safe)\b',
            'briefing': r'\b(briefing|summary|morning|daily|report)\b',
            'backup': r'\b(backup|save data|export|archive)\b',
        }
    
    def generate_response(self, message: str, context: str = "") -> str:
        """Generate a response based on the message"""
        message_lower = message.lower().strip()
        
        # Detect intent
        intent = self._detect_intent(message_lower)
        
        # Get relevant memories
        memories = self.memory.get_relevant_memories(message, top_k=3)
        
        # Generate response based on intent
        if intent == 'greeting':
            return self._greeting_response()
        
        elif intent == 'help':
            return self._help_response()
        
        elif intent == 'status':
            return self._status_response()
        
        elif intent == 'joke':
            return random.choice(self.templates['joke'])
        
        elif intent == 'thanks':
            return random.choice(self.templates['thanks'])
        
        elif intent == 'council':
            return self._council_response()
        
        elif intent == 'contact':
            return self._contact_response(message_lower)
        
        elif intent == 'knowledge':
            return self._knowledge_response()
        
        elif intent == 'security':
            return self._security_response()
        
        elif intent == 'briefing':
            return self._briefing_response()
        
        elif intent == 'backup':
            return self._backup_response()
        
        else:
            # Default conversational response
            return self._default_response(message, memories)
    
    def _detect_intent(self, message: str) -> str:
        """Detect the intent of the message"""
        for intent, pattern in self.patterns.items():
            if re.search(pattern, message):
                return intent
        return 'unknown'
    
    def _greeting_response(self) -> str:
        """Generate greeting response"""
        from chimera_core.database import get_database
        db = get_database()
        stats = db.get_stats()
        
        templates = [
            f"Hey! I'm operational with {stats.get('contacts', 0)} contacts and {stats.get('action_items', 0)} tasks. What's up?",
            f"Hello! All systems green. {stats.get('contacts', 0)} contacts in CRM. How can I help?",
            "Hey there! Ready to assist. Try 'help' for commands.",
        ]
        return random.choice(templates)
    
    def _help_response(self) -> str:
        """Generate help response"""
        return """Here's what I can do:

 **Business**
 run council - Run business council analysis
 add contact [name] [email] - Add to CRM

 **Knowledge**
 ingest [url] - Save article to knowledge base
 query [text] - Search knowledge

 **Security**
 run security - Security audit

 **Automation**
 daily briefing - Generate morning summary
 backup now - Run manual backup

 **Chat**
Just talk to me! I remember our conversations."""
    
    def _status_response(self) -> str:
        """Generate status response"""
        from chimera_core.database import get_database
        from chimera_core.scheduler import get_scheduler
        
        db = get_database()
        scheduler = get_scheduler()
        stats = db.get_stats()
        
        return f"""System Status:  OPERATIONAL

Database: {stats.get('contacts', 0)} contacts, {stats.get('knowledge', 0)} knowledge items
Memory: Active with daily notes tracking
Scheduler: {len(scheduler.tasks)} tasks configured
CRM: {stats.get('pending_tasks', 0)} pending action items

All systems nominal."""
    
    def _council_response(self) -> str:
        """Generate council response"""
        return """I can run the Business Council with 8 expert agents:
 Financial Analyst
 Growth Strategist  
 Content Strategist
 Operations Manager
 Marketing Strategist
 Tech Advisor
 Security Officer
 Productivity Coach

Say 'run council' to execute analysis now!"""
    
    def _contact_response(self, message: str) -> str:
        """Generate contact-related response"""
        if 'add' in message or 'new' in message:
            return "To add a contact, use the API or tell me: 'add contact John john@example.com'"
        
        from chimera_core.database import get_database
        db = get_database()
        stats = db.get_stats()
        
        return f"CRM has {stats.get('contacts', 0)} contacts. Use the web UI or API to manage them."
    
    def _knowledge_response(self) -> str:
        """Generate knowledge response"""
        return """Knowledge Base features:
 Ingest URLs (articles, videos, tweets)
 RAG semantic search
 Automatic entity extraction
 Related content discovery

Try: 'ingest https://example.com/article'"""
    
    def _security_response(self) -> str:
        """Generate security response"""
        return """Security Council can:
 Code audit (bandit + secret scanning)
 Network port scan
 Dependency vulnerability check
 Generate security reports

Say 'run security' for full audit!"""
    
    def _briefing_response(self) -> str:
        """Generate briefing response"""
        return "I can generate a daily briefing with CRM updates, tasks, and insights. Try 'daily briefing' or check the API!"
    
    def _backup_response(self) -> str:
        """Generate backup response"""
        return "Backup system is ready! I can create encrypted archives of all data. Say 'backup now' to run manually."
    
    def _default_response(self, message: str, memories: List[Dict]) -> str:
        """Generate default conversational response"""
        # Check for question marks
        if '?' in message:
            responses = [
                "That's an interesting question! Let me think...",
                "Good question. Based on what I know...",
                "I'm not entirely sure, but here's what I think...",
                "Let me check my knowledge on that...",
            ]
            return random.choice(responses)
        
        # Check message length
        if len(message) < 10:
            return random.choice(self.templates['unknown'])
        
        # More substantial response
        return f"I see. I've noted that in my memory. Is there anything specific you'd like me to help you with? I can run the business council, check security, or manage your contacts."


# Singleton
_brain = None

def get_local_brain():
    global _brain
    if _brain is None:
        _brain = LocalBrain()
    return _brain
