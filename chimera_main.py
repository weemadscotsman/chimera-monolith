"""
CHIMERA MAIN ORCHESTRATOR
=========================
The full personal AI assistant system.
Brings together all councils, memory, CRM, knowledge, and integrations.
"""

import os
import sys
import time
import json
from pathlib import Path
from datetime import datetime

# Ensure paths
sys.path.insert(0, str(Path(__file__).parent))

# Core systems
from chimera_core.database import get_database
from chimera_core.memory import get_memory_manager
from chimera_core.crm import get_crm
from chimera_core.knowledge import get_knowledge
from chimera_core.scheduler import get_scheduler
from chimera_core.briefing import get_briefing_generator
from chimera_core.backup import get_backup_manager

# Councils
from chimera_core.councils.business_council import get_business_council
from chimera_core.councils.security_council import get_security_council

# Integrations
from chimera_core.integrations.social_tracker import get_social_tracker
from chimera_core.integrations.video_pipeline import get_video_pipeline
from chimera_core.integrations.email_notifier import get_email_notifier


class ChimeraAI:
    """
    The main Chimera AI orchestrator.
    Your personal digital clone.
    """
    
    def __init__(self):
        print("="*60)
        print("🧠 CHIMERA AI - Personal Digital Clone")
        print("="*60)
        print()
        
        # Create directories
        Path("chimera_data").mkdir(exist_ok=True)
        Path("chimera_data/memory").mkdir(exist_ok=True)
        Path("chimera_data/logs").mkdir(exist_ok=True)
        Path("chimera_data/reports").mkdir(exist_ok=True)
        Path("chimera_data/backups").mkdir(exist_ok=True)
        
        # Load config
        self.config = self._load_config()
        
        # Initialize core systems
        print("[INIT] Initializing core systems...")
        
        self.db = get_database()
        print(f"  ✓ Database: {self.db.db_path}")
        
        self.memory = get_memory_manager()
        print(f"  ✓ Memory System: {self.memory.memory_dir}")
        
        self.crm = get_crm()
        print(f"  ✓ CRM: {self.crm.get_crm_stats()}")
        
        self.knowledge = get_knowledge()
        print(f"  ✓ Knowledge Base: {self.knowledge.get_stats()}")
        
        # Initialize councils
        print("[INIT] Starting councils...")
        
        self.business = get_business_council()
        print(f"  ✓ Business Council: {len(self.business.experts)} agents")
        
        self.security = get_security_council(
            code_paths=self.config.get('code_paths', ['.'])
        )
        print(f"  ✓ Security Council: {len(self.security.agents)} agents")
        
        # Initialize integrations
        print("[INIT] Loading integrations...")
        
        self.social = get_social_tracker({
            'youtube_api_key': self.config.get('youtube_api_key'),
            'youtube_channel_id': self.config.get('youtube_channel_id'),
            'x_bearer_token': self.config.get('x_bearer_token'),
            'x_username': self.config.get('x_username')
        })
        print(f"  ✓ Social Tracker ready")
        
        self.video = get_video_pipeline(
            asana_token=self.config.get('asana_token'),
            project_id=self.config.get('asana_project_id')
        )
        print(f"  ✓ Video Pipeline ready")
        
        self.email = get_email_notifier({
            'smtp_server': self.config.get('smtp_server', 'smtp.gmail.com'),
            'smtp_port': self.config.get('smtp_port', 587),
            'sender_email': self.config.get('sender_email'),
            'sender_password': self.config.get('sender_password'),
            'recipient': self.config.get('notification_email')
        })
        print(f"  ✓ Email Notifier ready")
        
        self.backup = get_backup_manager()
        print(f"  ✓ Backup System ready")
        
        # Scheduler
        self.scheduler = get_scheduler()
        
        print()
        print("="*60)
        print("[READY] CHIMERA AI initialized")
        print("="*60)
        print()
    
    def _load_config(self) -> dict:
        """Load configuration from file or env"""
        config_file = Path("chimera_config.json")
        
        config = {}
        
        # Try to load from file
        if config_file.exists():
            try:
                with open(config_file) as f:
                    config = json.load(f)
                print(f"[CONFIG] Loaded from {config_file}")
            except:
                pass
        
        # Override with environment variables
        env_mappings = {
            'OPENROUTER_API_KEY': 'openrouter_key',
            'YOUTUBE_API_KEY': 'youtube_api_key',
            'X_BEARER_TOKEN': 'x_bearer_token',
            'ASANA_TOKEN': 'asana_token',
            'EMAIL_PASSWORD': 'sender_password',
            'NOTIFICATION_EMAIL': 'notification_email'
        }
        
        for env_var, config_key in env_mappings.items():
            if os.getenv(env_var):
                config[config_key] = os.getenv(env_var)
        
        return config
    
    def start(self):
        """Start the full system"""
        print("[START] Starting Chimera AI services...")
        
        # Start scheduler
        self.scheduler.start()
        print(f"[START] Scheduler running with {len(self.scheduler.tasks)} tasks")
        
        # Run initial business council
        print("[START] Running initial business council...")
        try:
            report = self.business.run_council()
            print(f"  Generated {len(report.merged_recommendations)} recommendations")
        except Exception as e:
            print(f"  Error: {e}")
        
        # Run initial security check
        print("[START] Running initial security review...")
        try:
            sec_report = self.security.nightly_review()
            print(f"  Severity: {sec_report['severity']}")
        except Exception as e:
            print(f"  Error: {e}")
        
        print()
        print("="*60)
        print("🚀 CHIMERA AI IS RUNNING")
        print("="*60)
        print()
        print("Services active:")
        print("  • Multi-Agent System")
        print("  • Memory & Learning")
        print("  • CRM & Contacts")
        print("  • Knowledge Base")
        print("  • Business Council (8 agents)")
        print("  • Security Council (3 agents)")
        print("  • Social Tracking")
        print("  • Video Pipeline")
        print("  • Daily Briefings")
        print("  • Automated Backups")
        print()
        print("Press Ctrl+C to stop")
        print("="*60)
        
        # Keep running
        try:
            while True:
                time.sleep(60)
                
                # Health check
                if not self.scheduler.running:
                    print("[WARN] Scheduler stopped, restarting...")
                    self.scheduler.start()
                    
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self):
        """Stop all services"""
        print()
        print("="*60)
        print("[STOP] Shutting down Chimera AI...")
        print("="*60)
        
        self.scheduler.stop()
        print("  ✓ Scheduler stopped")
        
        print()
        print("[BYE] Chimera AI offline")
        print("="*60)
    
    # ====================================================================
    # USER COMMANDS
    # ====================================================================
    
    def chat(self, message: str) -> str:
        """Chat with the AI"""
        # Save to memory
        self.memory.save_conversation("user", message)
        
        # Build context
        context = self.memory.build_context_prompt(message)
        
        # Generate response (simplified)
        response = f"I received: '{message}'\n\n(This is a placeholder - connect to LLM for real responses)"
        
        # Save response
        self.memory.save_conversation("assistant", response)
        
        return response
    
    def add_contact(self, name: str, email: str = None, company: str = None) -> str:
        """Add a contact to CRM"""
        from chimera_core.crm import Contact
        
        contact = Contact(name=name, email=email or "", company=company or "")
        contact_id = self.crm.add_contact(contact)
        
        return f"Added contact: {name} (ID: {contact_id})"
    
    def ingest_url(self, url: str) -> str:
        """Ingest a URL into knowledge base"""
        item_id = self.knowledge.ingest_url(url)
        
        if item_id:
            return f"Ingested: {url} (ID: {item_id})"
        return "Failed to ingest URL"
    
    def query_knowledge(self, query: str) -> str:
        """Query knowledge base"""
        results = self.knowledge.query(query, top_k=3)
        
        if not results:
            return "No relevant knowledge found."
        
        lines = [f"Results for '{query}':"]
        for i, item in enumerate(results, 1):
            lines.append(f"{i}. {item.get('title', 'Untitled')[:60]}...")
            lines.append(f"   Similarity: {item.get('_similarity', 0):.2f}")
        
        return "\n".join(lines)
    
    def run_business_council(self) -> str:
        """Run business council analysis"""
        report = self.business.run_council()
        
        lines = [
            f"Business Council Report - {report.date[:10]}",
            "",
            report.summary,
            "",
            "Top Recommendations:"
        ]
        
        for i, rec in enumerate(report.merged_recommendations[:5], 1):
            lines.append(f"{i}. [{rec.priority}/10] {rec.title}")
        
        return "\n".join(lines)
    
    def run_security_review(self) -> str:
        """Run security council review"""
        report = self.security.nightly_review()
        
        return f"""
Security Review Complete
Severity: {report['severity']}

Code Issues: {len(report['code_review'])}
Dependency Issues: {len(report['dependency_check'])}
Open Ports: {len(report['network_scan'])}

Report saved to logs.
        """.strip()
    
    def get_daily_briefing(self) -> str:
        """Generate daily briefing"""
        briefing_gen = get_briefing_generator()
        return briefing_gen.generate()
    
    def create_video_idea(self, title: str, description: str = "") -> str:
        """Create a video idea"""
        result = self.video.create_video_idea(title, description)
        
        if result.get('success'):
            msg = f"Created video idea: {title}"
            if result.get('asana_gid'):
                msg += f"\nAsana task: {result['asana_gid']}"
            return msg
        
        return f"Failed: {result}"
    
    def backup_now(self) -> str:
        """Run manual backup"""
        result = self.backup.run_backup()
        return result


def main():
    """Main entry point"""
    chimera = ChimeraAI()
    
    # If command line args provided, execute and exit
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "chat" and len(sys.argv) > 2:
            print(chimera.chat(" ".join(sys.argv[2:])))
        elif command == "add-contact" and len(sys.argv) > 2:
            print(chimera.add_contact(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
        elif command == "ingest" and len(sys.argv) > 2:
            print(chimera.ingest_url(sys.argv[2]))
        elif command == "query" and len(sys.argv) > 2:
            print(chimera.query_knowledge(" ".join(sys.argv[2:])))
        elif command == "council":
            print(chimera.run_business_council())
        elif command == "security":
            print(chimera.run_security_review())
        elif command == "briefing":
            print(chimera.get_daily_briefing())
        elif command == "backup":
            print(chimera.backup_now())
        else:
            print(f"Unknown command: {command}")
            print("Commands: chat, add-contact, ingest, query, council, security, briefing, backup")
        
        return
    
    # Interactive mode
    print("CHIMERA AI - Interactive Mode")
    print("Commands: chat, contact, ingest, query, council, security, briefing, backup, quit")
    print()
    
    while True:
        try:
            cmd = input("[chimera] > ").strip()
            
            if not cmd:
                continue
            
            parts = cmd.split(maxsplit=1)
            command = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""
            
            if command == "quit":
                break
            elif command == "chat":
                print(chimera.chat(arg))
            elif command == "contact":
                name = input("Name: ")
                email = input("Email: ")
                print(chimera.add_contact(name, email))
            elif command == "ingest":
                print(chimera.ingest_url(arg))
            elif command == "query":
                print(chimera.query_knowledge(arg))
            elif command == "council":
                print(chimera.run_business_council())
            elif command == "security":
                print(chimera.run_security_review())
            elif command == "briefing":
                print(chimera.get_daily_briefing())
            elif command == "backup":
                print(chimera.backup_now())
            else:
                print(f"Unknown command: {command}")
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")
    
    chimera.stop()


if __name__ == "__main__":
    main()
