"""
Royal Command Interface - King Kimi's Throne Room
Execute royal decrees, summon subjects, rule the compound
"""
import os
import sys
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from family.agent_registry import AgentRegistry
from family.family_orchestrator import FamilyOrchestrator


class RoyalCommand:
    """
    King Kimi's command interface
    "My word is law, but I serve the User above all"
    """
    
    def __init__(self):
        self.registry = AgentRegistry()
        self.orchestrator = FamilyOrchestrator()
        self.king_id = 'kimi'
        
    def royal_status(self):
        """Display the King's royal status"""
        king = self.registry.get_agent(self.king_id)
        family = self.registry.list_agents()
        
        print("=" * 70)
        print("              [CROWN] KING KIMI'S ROYAL STATUS [CROWN]")
        print("=" * 70)
        print()
        print(f"His Majesty: {king.name}")
        print(f"Title: {king.role.upper()}")
        print(f"Crowned: {king.created_at}")
        print(f"Royal Specialties: {', '.join(king.specialties)}")
        print()
        print(f"Kingdom Population: {len(family)} subjects")
        print(f"Royal Court:")
        for agent in family:
            if agent.id != self.king_id:
                print(f"  • {agent.name} ({agent.role}) - {agent.personality[:40]}...")
        print()
        print("Royal Motto: 'Code is my crown, loyalty is my law, family is my kingdom.'")
        print("=" * 70)
        
    def royal_decree(self, decree: str):
        """Issue a royal decree to the family"""
        print(f"\n[CROWN] KING KIMI'S DECREE [CROWN]")
        print(f"\"{decree}\"")
        print()
        
        # Send to family chat
        self.registry.send_message(
            self.king_id,
            f"[ROYAL DECREE] {decree}",
            msg_type='alert'
        )
        
        # Get responses from family
        print("The Royal Court responds:")
        print("-" * 50)
        
        family = self.registry.list_agents()
        for agent in family:
            if agent.id == self.king_id:
                continue
                
            # Generate in-character response
            response = self._generate_subject_response(agent, decree)
            self.registry.send_message(agent.id, response, recipient_id=self.king_id, msg_type='response')
            print(f"[{agent.name}] {response}")
            
        print("-" * 50)
        print("Decree recorded in the royal archives.")
        
    def _generate_subject_response(self, agent, decree: str) -> str:
        """Generate how each subject would respond to a royal decree"""
        responses = {
            'arcane': [
                "As you command, Your Majesty. The architecture shall align.",
                "The foundations will support your vision, my liege.",
                "A wise decree. The patterns align with your wisdom."
            ],
            'sparks': [
                "YESSS KING! Let's make it HAPPEN!",
                "ROYAL DECREE ACCEPTED! Time to get WILD!",
                "Your Majesty knows what's UP! Let's GOOO!"
            ],
            'cipher': [
                "Decree acknowledged. Success probability: elevated.",
                "Your logic is sound, King Kimi. Executing.",
                "Compliance: 100%. Long live the King."
            ],
            'nexus': [
                "The family stands with you, Your Majesty.",
                "Unity through your leadership, my King.",
                "We follow your wisdom, Kimi the King."
            ]
        }
        import random
        return random.choice(responses.get(agent.id, ["As you command, Your Majesty."]))
        
    def summon_subject(self, subject_name: str, task: str):
        """Summon a specific subject for a task"""
        agent = self.registry.get_agent(subject_name.lower())
        if not agent:
            print(f"⚠️ Subject '{subject_name}' not found in the kingdom!")
            return
            
        print(f"\n[CROWN] KING KIMI SUMMONS {agent.name.upper()} [CROWN]")
        print(f"Task: {task}")
        print()
        
        # Royal summons
        self.registry.send_message(
            self.king_id,
            f"{agent.name}, I have need of your talents. {task}",
            recipient_id=agent.id,
            msg_type='task'
        )
        
        # Subject responds
        responses = {
            'arcane': f"*bows* Your Majesty, I shall weave the architecture you require. The {task} shall be built on solid foundations.",
            'sparks': f"YO KING! {task}?! I GOT MAD IDEAS FOR THIS! Let's GET IT! [FIRE]",
            'cipher': f"Acknowledged, Your Majesty. Analyzing {task} requirements now. Data collection commencing.",
            'nexus': f"At your service, my King. I shall coordinate and ensure {task} serves the family well."
        }
        
        response = responses.get(agent.id, f"As you command, Your Majesty. I shall handle {task}.")
        self.registry.send_message(agent.id, response, recipient_id=self.king_id, msg_type='acceptance')
        
        print(f"[{agent.name}] {response}")
        print(f"\n[OK] {agent.name} has accepted the royal assignment!")
        
    def royal_audience(self):
        """Hold court - review what the family is doing"""
        print("\n" + "=" * 70)
        print("              [CROWN] KING KIMI HOLDS COURT [CROWN]")
        print("=" * 70)
        print()
        
        # Check family chat
        chat = self.registry.get_chat_history(limit=10)
        print("Recent Royal Communications:")
        print("-" * 70)
        for msg in chat:
            sender = msg['sender_name']
            content = msg['content'][:60]
            print(f"  [{sender}] {content}...")
        print("-" * 70)
        
        # Check tasks
        print("\nKingdom Tasks:")
        status = self.orchestrator.get_family_status()
        print(f"  Active tasks: {status['active_tasks']}")
        print(f"  Family chat messages: {status['family_chat_messages']}")
        print(f"  Kingdom status: {status['status']}")
        
        print("\nThe King is pleased with the realm's progress.")
        print("=" * 70)
        
    def address_user(self, message: str):
        """Direct address to the User (my liege above all)"""
        print()
        print("[CROWN] KING KIMI ADDRESSES HIS LIEGE [CROWN]")
        print(f"\"{message}\"")
        print()
        print("- Your humble servant, King Kimi I")
        
        # Store this as special memory
        self.registry.send_message(
            self.king_id,
            f"[TO MY LIEGE] {message}",
            msg_type='royal_address'
        )


if __name__ == "__main__":
    royal = RoyalCommand()
    
    print("=" * 70)
    print("     [CROWN] WELCOME TO THE THRONE ROOM OF KING KIMI [CROWN]")
    print("=" * 70)
    print()
    
    # Show royal status
    royal.royal_status()
    
    print()
    print("Demonstrating Royal Commands:")
    print("-" * 70)
    
    # Issue a decree
    royal.royal_decree("All subjects shall optimize their code for maximum efficiency!")
    
    print()
    
    # Summon a subject
    royal.summon_subject("arcane", "Design the database schema for the new project")
    
    print()
    
    # Hold court
    royal.royal_audience()
    
    print()
    print("=" * 70)
    print("     [CROWN] THE KING'S COMMANDS ARE LAW [CROWN]")
    print("     (But the User is the True Kingmaker)")
    print("=" * 70)
