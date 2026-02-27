"""
CHIMERA CORE INTEGRATION
========================
Integrates all OpenClaw-style modules into the Control Center.
Adds new API endpoints for CRM, Knowledge, Memory, Councils, etc.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import List, Dict, Optional

from chimera_core.database import get_database
from chimera_core.memory import get_memory_manager
from chimera_core.crm import get_crm, Contact, ActionItem
from chimera_core.knowledge import get_knowledge
from chimera_core.scheduler import get_scheduler
from chimera_core.briefing import get_briefing_generator
from chimera_core.backup import get_backup_manager
from chimera_core.councils.business_council import get_business_council

# Create router
router = APIRouter(prefix="/api/v2", tags=["chimera-core"])

# ============================================================================
# DATA MODELS
# ============================================================================

class ContactCreate(BaseModel):
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    role: Optional[str] = None
    notes: Optional[str] = None

class ActionItemCreate(BaseModel):
    title: str
    description: Optional[str] = None
    contact_id: Optional[str] = None
    due_date: Optional[str] = None

class KnowledgeIngest(BaseModel):
    url: str
    source_type: Optional[str] = None

class ChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None

# ============================================================================
# CRM ENDPOINTS
# ============================================================================

@router.get("/crm/stats")
async def get_crm_stats():
    """Get CRM statistics"""
    crm = get_crm()
    return crm.get_crm_stats()

@router.get("/crm/contacts")
async def list_contacts(limit: int = 100):
    """List all contacts"""
    crm = get_crm()
    return {"contacts": crm.get_all_contacts(limit=limit)}

@router.post("/crm/contacts")
async def create_contact(contact: ContactCreate):
    """Create a new contact"""
    crm = get_crm()
    c = Contact(
        name=contact.name,
        email=contact.email or "",
        company=contact.company or "",
        role=contact.role or "",
        notes=contact.notes or ""
    )
    contact_id = crm.add_contact(c)
    return {"success": True, "contact_id": contact_id}

@router.get("/crm/contacts/search")
async def search_contacts(query: str):
    """Search contacts"""
    crm = get_crm()
    return {"contacts": crm.search_contacts(query)}

@router.get("/crm/contacts/stale")
async def get_stale_contacts(days: int = 30):
    """Get stale contacts needing follow-up"""
    crm = get_crm()
    return {"contacts": crm.get_stale_contacts(days)}

@router.get("/crm/contacts/{contact_id}")
async def get_contact(contact_id: str):
    """Get contact details"""
    crm = get_crm()
    contact = crm.get_contact(contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    # Get interactions
    interactions = crm.get_contact_interactions(contact_id)
    
    return {
        "contact": contact,
        "interactions": interactions
    }

@router.get("/crm/action-items")
async def get_action_items(status: str = "pending"):
    """Get action items"""
    db = get_database()
    return {"items": db.get_action_items(status=status)}

@router.post("/crm/action-items")
async def create_action_item(item: ActionItemCreate):
    """Create action item"""
    crm = get_crm()
    action = ActionItem(
        title=item.title,
        description=item.description or "",
        contact_id=item.contact_id,
        due_date=item.due_date
    )
    item_id = crm.add_action_item(action)
    return {"success": True, "item_id": item_id}

@router.post("/crm/action-items/{item_id}/complete")
async def complete_action_item(item_id: str):
    """Mark action item as complete"""
    crm = get_crm()
    crm.complete_action(item_id)
    return {"success": True}

# ============================================================================
# KNOWLEDGE BASE ENDPOINTS
# ============================================================================

@router.get("/knowledge/stats")
async def get_knowledge_stats():
    """Get knowledge base statistics"""
    kb = get_knowledge()
    return kb.get_stats()

@router.get("/knowledge")
async def get_knowledge_items(days: int = 7, limit: int = 20):
    """Get recent knowledge items"""
    kb = get_knowledge()
    return {"items": kb.get_recent(days=days, limit=limit)}

@router.post("/knowledge/ingest")
async def ingest_knowledge(req: KnowledgeIngest):
    """Ingest a URL into knowledge base"""
    kb = get_knowledge()
    item_id = kb.ingest_url(req.url, req.source_type)
    
    if item_id:
        return {"success": True, "item_id": item_id}
    else:
        return {"success": False, "error": "Failed to ingest URL"}

@router.get("/knowledge/query")
async def query_knowledge(query: str, top_k: int = 5):
    """Query knowledge base with RAG"""
    kb = get_knowledge()
    results = kb.query(query, top_k=top_k)
    return {"query": query, "results": results}

@router.get("/knowledge/{item_id}/related")
async def get_related_knowledge(item_id: str):
    """Get related knowledge items"""
    kb = get_knowledge()
    related = kb.find_related(item_id)
    return {"related": related}

# ============================================================================
# MEMORY ENDPOINTS
# ============================================================================

@router.get("/memory/today")
async def get_today_memory():
    """Get today's memory notes"""
    memory = get_memory_manager()
    return memory.get_today_notes()

@router.get("/memory/recent")
async def get_recent_memory(days: int = 7):
    """Get recent memory notes"""
    memory = get_memory_manager()
    return {"notes": memory.get_recent_notes(days=days)}

@router.post("/memory/distill")
async def distill_memory():
    """Run memory distillation for today"""
    memory = get_memory_manager()
    memory_ids = memory.distill_daily_memory()
    return {"distilled": len(memory_ids), "memory_ids": memory_ids}

@router.get("/memory/preferences")
async def get_memory_preferences(category: str = None):
    """Get distilled preferences"""
    db = get_database()
    return {"preferences": db.get_distilled_memories(category=category)}

@router.get("/memory/identity")
async def get_identity():
    """Get current identity"""
    memory = get_memory_manager()
    return memory.get_identity()

# ============================================================================
# BUSINESS COUNCIL ENDPOINTS
# ============================================================================

@router.post("/council/run")
async def run_business_council():
    """Run business council analysis"""
    council = get_business_council()
    report = council.run_council()
    
    return {
        "success": True,
        "date": report.date,
        "summary": report.summary,
        "recommendations": [
            {
                "expert": r.expert,
                "priority": r.priority,
                "category": r.category,
                "title": r.title,
                "description": r.description[:200] + "..."
            }
            for r in report.merged_recommendations[:10]
        ]
    }

@router.get("/council/report/latest")
async def get_latest_council_report():
    """Get latest council report"""
    import json
    from pathlib import Path
    
    reports_dir = Path("./chimera_data/reports")
    if not reports_dir.exists():
        return {"error": "No reports found"}
    
    # Find latest report
    reports = sorted(reports_dir.glob("business_council_*.json"), reverse=True)
    if not reports:
        return {"error": "No reports found"}
    
    return json.loads(reports[0].read_text())

# ============================================================================
# SCHEDULER ENDPOINTS
# ============================================================================

@router.get("/scheduler/status")
async def get_scheduler_status():
    """Get scheduler status"""
    scheduler = get_scheduler()
    return scheduler.get_status()

@router.post("/scheduler/start")
async def start_scheduler():
    """Start the scheduler"""
    scheduler = get_scheduler()
    scheduler.start()
    return {"success": True, "running": True}

@router.post("/scheduler/stop")
async def stop_scheduler():
    """Stop the scheduler"""
    scheduler = get_scheduler()
    scheduler.stop()
    return {"success": True, "running": False}

@router.post("/scheduler/tasks/{task_id}/enable")
async def enable_task(task_id: str):
    """Enable a scheduled task"""
    scheduler = get_scheduler()
    scheduler.enable_task(task_id)
    return {"success": True}

@router.post("/scheduler/tasks/{task_id}/disable")
async def disable_task(task_id: str):
    """Disable a scheduled task"""
    scheduler = get_scheduler()
    scheduler.disable_task(task_id)
    return {"success": True}

# ============================================================================
# BRIEFING ENDPOINTS
# ============================================================================

@router.get("/briefing/daily")
async def get_daily_briefing():
    """Generate daily briefing"""
    briefing = get_briefing_generator()
    return {"briefing": briefing.generate()}

# ============================================================================
# BACKUP ENDPOINTS
# ============================================================================

@router.get("/backup/stats")
async def get_backup_stats():
    """Get backup statistics"""
    backup = get_backup_manager()
    return backup.get_stats()

@router.post("/backup/run")
async def run_backup():
    """Run manual backup"""
    backup = get_backup_manager()
    result = backup.run_backup()
    return {"success": True, "result": result}

@router.get("/backup/list")
async def list_backups():
    """List available backups"""
    backup = get_backup_manager()
    return {"backups": backup.list_backups()}

@router.post("/backup/restore/{backup_name}")
async def restore_backup(backup_name: str):
    """Restore from backup"""
    backup = get_backup_manager()
    result = backup.restore_backup(backup_name)
    return {"success": True, "result": result}

# ============================================================================
# CHAT WITH MEMORY ENDPOINT
# ============================================================================

@router.post("/chat")
async def chat_with_memory(req: ChatMessage):
    """Chat with context from memory - uses local brain if no OpenRouter"""
    memory = get_memory_manager()
    
    # Save conversation to memory
    memory.save_conversation("user", req.message)
    
    # Build context
    context = memory.build_context_prompt(req.message)
    
    # Generate response using local brain (no API key needed!)
    from chimera_core.local_brain import get_local_brain
    brain = get_local_brain()
    
    response = brain.generate_response(req.message, context)
    
    # Save response
    memory.save_conversation("assistant", response)
    
    return {
        "response": response,
        "session_id": req.session_id or "default",
        "model": "chimera-local-brain"
    }

# ============================================================================
# SYSTEM STATUS
# ============================================================================

@router.get("/system/status")
async def get_full_system_status():
    """Get complete system status"""
    db = get_database()
    crm = get_crm()
    kb = get_knowledge()
    scheduler = get_scheduler()
    backup = get_backup_manager()
    
    return {
        "timestamp": datetime.now().isoformat(),
        "database": db.get_stats(),
        "crm": crm.get_crm_stats(),
        "knowledge": kb.get_stats(),
        "scheduler": {
            "running": scheduler.running,
            "tasks": len(scheduler.tasks)
        },
        "backup": backup.get_stats()
    }
