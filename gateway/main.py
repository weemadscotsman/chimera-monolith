"""
Gateway - King Kimi's Royal Gateway
With CORS support and full family API
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
import sys
import os

# Add parent to path for family access
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from family.agent_registry import AgentRegistry
from family.family_orchestrator import FamilyOrchestrator
from family.royal_command import RoyalCommand
from gateway.llm_bridge import handle_chat

app = FastAPI(title="King Kimi's Royal Gateway")

# CORS - Allow all origins for now
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize family systems
registry = AgentRegistry()
orchestrator = FamilyOrchestrator()
king = RoyalCommand()

class ChatMessage(BaseModel):
    sender_id: str
    content: str

class LLMChatRequest(BaseModel):
    message: str
    agent_id: Optional[str] = "user"

class DecreeRequest(BaseModel):
    decree: str

class SummonRequest(BaseModel):
    agent_id: str
    task: str

@app.get("/health")
async def health():
    return {"status": "ok", "king": "kimi", "realm": "operational"}

@app.post("/llm-chat")
async def llm_chat(req: LLMChatRequest):
    """Chat with Kimi via Moonshot AI (K2.5)"""
    response = await handle_chat({"message": req.message})
    return {
        "response": response.get("response", ""),
        "model": response.get("model", "unknown"),
        "agent": "kimi"
    }

@app.get("/agents")
async def get_agents():
    """Get all agents in the royal court"""
    agents = registry.list_agents()
    return [
        {
            "id": a.id,
            "name": a.name,
            "role": a.role,
            "personality": a.personality,
            "specialties": a.specialties,
            "is_king": a.id == "kimi"
        }
        for a in agents
    ]

@app.get("/family-chat")
async def get_family_chat(limit: int = 50):
    """Get family chat history"""
    messages = registry.get_chat_history(limit=limit)
    return [
        {
            "id": m["id"],
            "sender_id": m["sender_id"],
            "sender_name": m["sender_name"],
            "content": m["content"],
            "timestamp": m["timestamp"],
            "type": m["type"]
        }
        for m in messages
    ]

@app.post("/family-chat")
async def send_message(msg: ChatMessage):
    """Send a message to the family chat"""
    msg_id = registry.send_message(
        sender_id=msg.sender_id,
        content=msg.content,
        msg_type="chat"
    )
    # If user sends message, have Kimi respond
    if msg.sender_id == "user":
        registry.send_message(
            sender_id="kimi",
            content=f"My liege says: {msg.content}",
            msg_type="response"
        )
    return {"id": msg_id, "status": "sent"}

@app.post("/royal-decree")
async def royal_decree(req: DecreeRequest):
    """Issue a royal decree"""
    king.royal_decree(req.decree)
    return {"decree": req.decree, "issued_by": "kimi", "status": "proclaimed"}

@app.post("/hold-court")
async def hold_court():
    """Hold royal court"""
    king.royal_audience()
    return {"status": "court_is_in_session", "king": "kimi"}

@app.post("/summon")
async def summon_agent(req: SummonRequest):
    """Summon an agent for a task"""
    king.summon_subject(req.agent_id, req.task)
    return {"agent": req.agent_id, "task": req.task, "summoned": True}

@app.get("/trader-profile")
async def trader_profile():
    """Get trader profile (placeholder for now)"""
    return {
        "verdict": "ELITE TRADER - RARE SPECIES",
        "total_trades": 42,
        "wins": 28,
        "losses": 14,
        "win_rate": 66.7,
        "avg_distraction": 25.5,
        "total_pnl": 12500.00
    }

@app.get("/status")
async def get_status():
    """Get full kingdom status"""
    family = orchestrator.get_family_status()
    return {
        "gateway": "operational",
        "king": "kimi",
        "agents_online": family["active_agents"],
        "family_chat_messages": family["family_chat_messages"],
        "active_tasks": family["active_tasks"],
        "realm_status": "thriving"
    }

def create_app():
    """Factory function for compatibility with start.py"""
    return app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=7345, log_level="info")
