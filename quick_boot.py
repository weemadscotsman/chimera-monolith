#!/usr/bin/env python3
"""Quick boot - minimal version"""
import sys
sys.path.insert(0, '.')

print("="*60)
print("CHIMERA AI - QUICK BOOT")
print("="*60)

# Just test imports
print("[1] Testing imports...")
try:
    from chimera_core.database import get_database
    print("   DB: OK")
    
    from chimera_core.memory import get_memory_manager
    print("   Memory: OK")
    
    from chimera_core.crm import get_crm
    print("   CRM: OK")
    
    from chimera_core.councils.business_council import get_business_council
    print("   Business Council: OK")
    
    print("\n[2] Initializing systems...")
    db = get_database()
    print(f"   Database: {db.db_path}")
    
    memory = get_memory_manager()
    print(f"   Memory: {memory.memory_dir}")
    
    crm = get_crm()
    stats = crm.get_crm_stats()
    print(f"   CRM: {stats}")
    
    council = get_business_council()
    print(f"   Council: {len(council.experts)} experts")
    
    print("\n" + "="*60)
    print("ALL SYSTEMS READY!")
    print("="*60)
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
