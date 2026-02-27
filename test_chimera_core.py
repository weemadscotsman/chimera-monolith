#!/usr/bin/env python3
"""
Test script for Chimera Core modules
"""

import sys
sys.path.insert(0, '.')

def test_all():
    print("="*60)
    print("CHIMERA CORE - MODULE TEST")
    print("="*60)
    print()
    
    # Test 1: Database
    print("1. Testing Database...")
    try:
        from chimera_core.database import get_database
        db = get_database()
        stats = db.get_stats()
        print(f"   [OK] Database ready: {db.db_path}")
        print(f"   Stats: {stats}")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 2: Memory
    print("2. Testing Memory System...")
    try:
        from chimera_core.memory import get_memory_manager
        memory = get_memory_manager()
        print(f"   [OK] Memory ready: {memory.memory_dir}")
        
        # Save a test conversation
        memory.save_conversation("user", "Hello CHIMERA")
        memory.save_conversation("assistant", "Hello! How can I help?")
        
        today = memory.get_today_notes()
        print(f"   Today's notes: {len(today.get('conversations', []))} conversations")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 3: CRM
    print("3. Testing CRM...")
    try:
        from chimera_core.crm import get_crm, Contact
        crm = get_crm()
        
        # Add test contact
        contact = Contact(name="Test User", email="test@example.com", company="TestCo")
        contact_id = crm.add_contact(contact)
        print(f"   [OK] CRM ready, added contact: {contact_id}")
        
        stats = crm.get_crm_stats()
        print(f"   CRM Stats: {stats}")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 4: Knowledge
    print("4. Testing Knowledge Base...")
    try:
        from chimera_core.knowledge import get_knowledge
        kb = get_knowledge()
        
        stats = kb.get_stats()
        print(f"   [OK] Knowledge ready: {stats}")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 5: Business Council
    print("5. Testing Business Council...")
    try:
        from chimera_core.councils.business_council import get_business_council
        council = get_business_council()
        print(f"   [OK] Business Council ready with {len(council.experts)} experts")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 6: Scheduler
    print("6. Testing Scheduler...")
    try:
        from chimera_core.scheduler import get_scheduler
        scheduler = get_scheduler()
        print(f"   [OK] Scheduler ready with {len(scheduler.tasks)} tasks")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    
    # Test 7: Backup
    print("7. Testing Backup...")
    try:
        from chimera_core.backup import get_backup_manager
        backup = get_backup_manager()
        stats = backup.get_stats()
        print(f"   [OK] Backup ready: {stats}")
    except Exception as e:
        print(f"   [ERROR] {e}")
    
    print()
    print("="*60)
    print("TEST COMPLETE")
    print("="*60)

if __name__ == "__main__":
    test_all()
