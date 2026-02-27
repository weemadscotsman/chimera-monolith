"""
CHIMERA CRM SYSTEM
==================
Personal CRM with contact management, relationship tracking, and follow-ups.
"""

import re
import sqlite3
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict

from chimera_core.database import get_database


@dataclass
class Contact:
    """Contact data structure"""
    id: str = None
    name: str = ""
    email: str = ""
    company: str = ""
    role: str = ""
    source: str = ""  # gmail, calendar, manual, etc.
    interaction_count: int = 0
    last_contact: str = None
    relationship_health: int = 50  # 0-100
    notes: str = ""
    created_at: str = None
    updated_at: str = None
    
    def __post_init__(self):
        if self.id is None:
            self.id = hashlib.md5(
                f"{self.email}:{self.name}".encode()
            ).hexdigest()[:16]
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


@dataclass
class ActionItem:
    """Action item/task"""
    id: str = None
    title: str = ""
    description: str = ""
    status: str = "pending"  # pending, approved, rejected, completed
    source: str = ""  # meeting, email, manual
    contact_id: str = None
    contact_name: str = None
    due_date: str = None
    completed_at: str = None
    created_at: str = None
    
    def __post_init__(self):
        if self.id is None:
            self.id = hashlib.md5(
                f"{self.title}:{datetime.now().isoformat()}".encode()
            ).hexdigest()[:16]
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


class CRMManager:
    """Personal CRM Manager"""
    
    def __init__(self):
        self.db = get_database()
        
        # Noise filter patterns (emails/contacts to ignore)
        self.noise_patterns = [
            r'noreply@',
            r'no-reply@',
            r'notifications@',
            r'newsletter@',
            r'marketing@',
            r'support@',
            r'help@',
            r'@.*\.mail\.',  # Mail subdomains
            r'@.*\.marketing\.',
            r'update@',
            r'team@',
            r'hello@.*\.com',  # Generic hello emails
        ]
        self.noise_domains = [
            'mailchimp.com', 'substack.com', 'convertkit.com',
            'sendgrid.net', 'mailgun.org', 'postmarkapp.com',
            'constantcontact.com', 'campaignmonitor.com'
        ]
    
    # ========================================================================
    # CONTACT MANAGEMENT
    # ========================================================================
    
    def is_noise(self, email: str, name: str = "") -> bool:
        """Check if contact is noise (marketing, newsletter, etc.)"""
        email_lower = email.lower()
        name_lower = name.lower()
        
        # Check patterns
        for pattern in self.noise_patterns:
            if re.search(pattern, email_lower):
                return True
        
        # Check domains
        for domain in self.noise_domains:
            if domain in email_lower:
                return True
        
        # Check for common newsletter indicators in name
        newsletter_indicators = ['newsletter', 'updates', 'digest', 'weekly', 'daily']
        if any(ind in name_lower for ind in newsletter_indicators):
            return True
        
        return False
    
    def add_contact(self, contact: Contact) -> str:
        """Add a contact to CRM (if not noise)"""
        # Filter noise
        if self.is_noise(contact.email, contact.name):
            return None
        
        # Check for duplicates
        existing = self.find_duplicate(contact)
        if existing:
            # Merge/update existing
            self._merge_contacts(existing['id'], asdict(contact))
            return existing['id']
        
        # Add new contact
        contact_dict = asdict(contact)
        contact_id = self.db.add_contact(contact_dict)
        
        return contact_id
    
    def find_duplicate(self, contact: Contact) -> Optional[Dict]:
        """Find potential duplicate contact"""
        # Check by email
        if contact.email:
            with sqlite3.connect(str(self.db.db_path)) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM contacts WHERE email = ?",
                    (contact.email,)
                ).fetchone()
                if row:
                    return dict(row)
        
        # Check by name + company
        if contact.name and contact.company:
            with sqlite3.connect(str(self.db.db_path)) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM contacts WHERE name = ? AND company = ?",
                    (contact.name, contact.company)
                ).fetchone()
                if row:
                    return dict(row)
        
        return None
    
    def _merge_contacts(self, existing_id: str, new_data: Dict):
        """Merge new data into existing contact"""
        existing = self.db.get_contact(existing_id)
        if not existing:
            return
        
        # Update fields if new data is more complete
        updates = {}
        for field in ['email', 'company', 'role', 'notes']:
            if new_data.get(field) and not existing.get(field):
                updates[field] = new_data[field]
        
        if updates:
            with sqlite3.connect(str(self.db.db_path)) as conn:
                for field, value in updates.items():
                    conn.execute(
                        f"UPDATE contacts SET {field} = ? WHERE id = ?",
                        (value, existing_id)
                    )
                conn.commit()
    
    def get_contact(self, contact_id: str) -> Optional[Dict]:
        """Get contact by ID"""
        return self.db.get_contact(contact_id)
    
    def search_contacts(self, query: str) -> List[Dict]:
        """Search contacts"""
        return self.db.search_contacts(query)
    
    def get_all_contacts(self, limit: int = 100) -> List[Dict]:
        """Get all contacts"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM contacts ORDER BY updated_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [dict(row) for row in rows]
    
    def get_contact_interactions(self, contact_id: str) -> List[Dict]:
        """Get interaction history for a contact"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM interactions WHERE contact_id = ? ORDER BY created_at DESC",
                (contact_id,)
            ).fetchall()
            return [dict(row) for row in rows]
    
    # ========================================================================
    # RELATIONSHIP HEALTH
    # ========================================================================
    
    def calculate_health_score(self, contact_id: str) -> int:
        """
        Calculate relationship health score (0-100).
        Based on:
        - Recency of contact
        - Frequency of interactions
        - Response patterns
        """
        contact = self.db.get_contact(contact_id)
        if not contact:
            return 0
        
        score = 50  # Base score
        
        # Factor 1: Recency (max 30 points)
        last_contact = contact.get('last_contact')
        if last_contact:
            last_date = datetime.fromisoformat(last_contact)
            days_since = (datetime.now() - last_date).days
            
            if days_since < 7:
                score += 30
            elif days_since < 30:
                score += 20
            elif days_since < 90:
                score += 10
            else:
                score -= 20  # Penalty for stale contact
        else:
            score -= 10  # Never contacted
        
        # Factor 2: Interaction frequency (max 20 points)
        interaction_count = contact.get('interaction_count', 0)
        if interaction_count > 20:
            score += 20
        elif interaction_count > 10:
            score += 15
        elif interaction_count > 5:
            score += 10
        elif interaction_count > 0:
            score += 5
        
        # Clamp to 0-100
        return max(0, min(100, score))
    
    def update_health_scores(self):
        """Update health scores for all contacts"""
        contacts = self.get_all_contacts(limit=1000)
        
        for contact in contacts:
            new_score = self.calculate_health_score(contact['id'])
            
            with sqlite3.connect(str(self.db.db_path)) as conn:
                conn.execute(
                    "UPDATE contacts SET relationship_health = ? WHERE id = ?",
                    (new_score, contact['id'])
                )
                conn.commit()
    
    def get_stale_contacts(self, days: int = 30) -> List[Dict]:
        """Get contacts needing follow-up"""
        return self.db.get_stale_contacts(days)
    
    def get_important_contacts(self, min_health: int = 70) -> List[Dict]:
        """Get important/healthy relationships"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM contacts WHERE relationship_health >= ? ORDER BY relationship_health DESC",
                (min_health,)
            ).fetchall()
            return [dict(row) for row in rows]
    
    # ========================================================================
    # ACTION ITEMS
    # ========================================================================
    
    def add_action_item(self, item: ActionItem) -> str:
        """Add an action item"""
        item_dict = asdict(item)
        
        # Get contact name if contact_id provided
        if item.contact_id:
            contact = self.db.get_contact(item.contact_id)
            if contact:
                item_dict['contact_name'] = contact.get('name', '')
        
        return self.db.add_action_item(
            title=item.title,
            description=item.description,
            source=item.source,
            contact_id=item.contact_id,
            due_date=item.due_date
        )
    
    def get_pending_actions(self) -> List[Dict]:
        """Get pending action items"""
        return self.db.get_action_items(status='pending')
    
    def approve_action(self, item_id: str) -> bool:
        """Approve an action item (for meeting extraction workflow)"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.execute(
                "UPDATE action_items SET status = 'approved' WHERE id = ?",
                (item_id,)
            )
            conn.commit()
        return True
    
    def reject_action(self, item_id: str, reason: str = None) -> bool:
        """Reject an action item"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.execute(
                "UPDATE action_items SET status = 'rejected' WHERE id = ?",
                (item_id,)
            )
            conn.commit()
        return True
    
    def complete_action(self, item_id: str):
        """Mark action item as complete"""
        self.db.complete_action_item(item_id)
    
    def get_overdue_actions(self) -> List[Dict]:
        """Get overdue action items"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT a.*, c.name as contact_name 
                FROM action_items a
                LEFT JOIN contacts c ON a.contact_id = c.id
                WHERE a.status = 'pending' 
                AND a.due_date IS NOT NULL
                AND julianday('now') > julianday(a.due_date)
                ORDER BY a.due_date
            """).fetchall()
            return [dict(row) for row in rows]
    
    # ========================================================================
    # MEETING PIPELINE
    # ========================================================================
    
    def process_meeting_transcript(self, transcript: Dict) -> Dict:
        """
        Process a meeting transcript from Fathom or similar.
        Extracts: attendees, action items, summary
        """
        result = {
            'attendees': [],
            'action_items': [],
            'summary': '',
            'contact_updates': []
        }
        
        # Extract attendees and match to contacts
        attendees = transcript.get('attendees', [])
        for attendee in attendees:
            email = attendee.get('email', '')
            name = attendee.get('name', '')
            
            if not email or self.is_noise(email, name):
                continue
            
            # Find or create contact
            contact = Contact(name=name, email=email, source='meeting')
            contact_id = self.add_contact(contact)
            
            if contact_id:
                result['attendees'].append({
                    'contact_id': contact_id,
                    'name': name,
                    'email': email
                })
                
                # Log interaction
                self.db.add_interaction(
                    contact_id=contact_id,
                    interaction_type='meeting',
                    content=transcript.get('summary', 'Meeting')[:500],
                    sentiment='neutral'
                )
                
                result['contact_updates'].append(contact_id)
        
        # Extract action items
        action_items = transcript.get('action_items', [])
        for item in action_items:
            action = ActionItem(
                title=item.get('text', 'Action item'),
                description=item.get('context', ''),
                source='meeting',
                due_date=item.get('due_date')
            )
            
            # Try to match owner to contact
            owner = item.get('owner', '')
            for attendee in result['attendees']:
                if owner.lower() in attendee['name'].lower():
                    action.contact_id = attendee['contact_id']
                    break
            
            action_id = self.add_action_item(action)
            result['action_items'].append({
                'id': action_id,
                'title': action.title,
                'owner': owner
            })
        
        return result
    
    # ========================================================================
    # STATS & REPORTS
    # ========================================================================
    
    def get_crm_stats(self) -> Dict:
        """Get CRM statistics"""
        with sqlite3.connect(str(self.db.db_path)) as conn:
            stats = {
                'total_contacts': conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],
                'new_this_week': conn.execute("""
                    SELECT COUNT(*) FROM contacts 
                    WHERE julianday('now') - julianday(created_at) <= 7
                """).fetchone()[0],
                'pending_actions': conn.execute(
                    "SELECT COUNT(*) FROM action_items WHERE status = 'pending'"
                ).fetchone()[0],
                'stale_contacts': conn.execute("""
                    SELECT COUNT(*) FROM contacts 
                    WHERE last_contact IS NULL 
                       OR julianday('now') - julianday(last_contact) > 30
                """).fetchone()[0],
                'avg_health': conn.execute(
                    "SELECT AVG(relationship_health) FROM contacts"
                ).fetchone()[0] or 50
            }
            return stats
    
    def generate_follow_up_list(self) -> List[Dict]:
        """Generate list of contacts needing follow-up"""
        stale = self.get_stale_contacts(days=14)
        
        follow_ups = []
        for contact in stale:
            # Get last interaction
            interactions = self.get_contact_interactions(contact['id'])
            last_topic = interactions[0]['content'][:100] if interactions else ""
            
            follow_ups.append({
                'contact': contact,
                'days_since_contact': (datetime.now() - datetime.fromisoformat(
                    contact.get('last_contact', contact['created_at'])
                )).days if contact.get('last_contact') else 999,
                'last_topic': last_topic,
                'suggested_message': self._suggest_follow_up(contact, last_topic)
            })
        
        return sorted(follow_ups, key=lambda x: x['days_since_contact'], reverse=True)
    
    def _suggest_follow_up(self, contact: Dict, last_topic: str) -> str:
        """Generate a suggested follow-up message"""
        name = contact.get('name', '').split()[0]
        
        templates = [
            f"Hi {name}, just checking in. How are things going?",
            f"Hey {name}, wanted to follow up on our last conversation about {last_topic[:50]}...",
            f"Hi {name}, it's been a while! Would love to catch up when you have a moment.",
        ]
        
        return templates[hash(contact['id']) % len(templates)]


# Singleton
_crm_manager = None

def get_crm() -> CRMManager:
    """Get CRM manager singleton"""
    global _crm_manager
    if _crm_manager is None:
        _crm_manager = CRMManager()
    return _crm_manager
