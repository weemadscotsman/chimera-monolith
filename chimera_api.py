#!/usr/bin/env python3
"""
CHIMERA API SERVER
Serves the unified API that the UI connects to
Integrates all backend systems
"""

import os
import sys
import json
import asyncio
from pathlib import Path
from typing import Dict, Any

# Add paths
sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager

from chimera_integration import get_integration

# Global integration
integration = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    global integration
    integration = get_integration()
    await integration.init_session()
    print("[CHIMERA API] Integration initialized")
    yield
    print("[CHIMERA API] Shutting down")

app = FastAPI(
    title="CHIMERA UNIFIED API",
    description="One API to rule them all",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# REQUEST MODELS
# ============================================================================

class ChatRequest(BaseModel):
    message: str
    api_key: str = None

class SliderUpdate(BaseModel):
    slider: str
    value: int

class DecreeRequest(BaseModel):
    decree: str

class SummonRequest(BaseModel):
    agent_id: str
    task: str

class BadgeClick(BaseModel):
    badge_index: int

# ============================================================================
# HEALTH & STATUS
# ============================================================================

@app.get("/")
async def root():
    return {
        "name": "CHIMERA UNIFIED API",
        "version": "1.0.0",
        "status": "operational"
    }

@app.get("/health")
async def health():
    return {"status": "ok", "service": "chimera-api"}

@app.get("/api/status")
async def get_status():
    """Get full system status"""
    return await integration.get_system_status()

# ============================================================================
# COGNITIVE SYSTEM
# ============================================================================

@app.get("/api/cognitive/dna")
async def get_dna():
    """Get agent DNA"""
    return await integration.get_agent_dna()

@app.get("/api/cognitive/sliders")
async def get_sliders():
    """Get current slider values"""
    return integration.cognitive_sliders

@app.post("/api/cognitive/sliders")
async def update_sliders(update: SliderUpdate):
    """Update a slider"""
    return integration.update_sliders({update.slider: update.value})

@app.get("/api/cognitive/timeline")
async def get_timeline():
    """Get decision timeline"""
    return await integration.get_decision_timeline()

@app.get("/api/cognitive/thoughts")
async def get_thoughts():
    """Get thought stream"""
    thoughts = await integration.get_thought_stream()
    return {"thoughts": thoughts}

# ============================================================================
# AI CHAT
# ============================================================================

@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Chat with AI"""
    result = await integration.chat_with_ai(req.message, req.api_key)
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    return result

# ============================================================================
# ECONOMIC SYSTEM
# ============================================================================

@app.get("/api/economic/balance")
async def get_balance():
    """Get TWAG balance"""
    return await integration.get_twag_balance()

@app.get("/api/economic/bonds")
async def get_bonds():
    """Get bonds"""
    bonds = await integration.get_bonds()
    return {"bonds": bonds}

# ============================================================================
# MEMORY SYSTEM
# ============================================================================

@app.get("/api/memory/files")
async def get_memory_files():
    """Get memory files"""
    files = await integration.get_memory_files()
    return {"files": files}

@app.get("/api/memory/search")
async def search_memory(q: str):
    """Search memory"""
    results = await integration.search_memory(q)
    return {"results": results}

# ============================================================================
# FAMILY SYSTEM
# ============================================================================

@app.get("/api/family/agents")
async def get_agents():
    """Get all agents"""
    agents = await integration.get_agents()
    return {"agents": agents}

@app.get("/api/family/chat")
async def get_chat(limit: int = 50):
    """Get family chat"""
    messages = await integration.get_family_chat(limit)
    return {"messages": messages}

@app.post("/api/family/decree")
async def issue_decree(req: DecreeRequest):
    """Issue royal decree"""
    result = await integration.issue_decree(req.decree)
    return result

@app.post("/api/family/summon")
async def summon_agent(req: SummonRequest):
    """Summon agent"""
    result = await integration.summon_agent(req.agent_id, req.task)
    return result

# ============================================================================
# PROPAGANDA (Still using the separate service, but proxied)
# ============================================================================

@app.get("/api/propaganda/status")
async def get_propaganda_status():
    """Get propaganda status"""
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get("http://localhost:5001/api/status", timeout=2.0)
            return r.json()
    except:
        return {
            "badges": {"total": 47, "clicked": 0, "remaining": 47},
            "social_credit": 0,
            "darren": "SOVEREIGN",
            "unit404": "THERMAL EVENT"
        }

# ============================================================================
# UNIFIED ENDPOINT
# ============================================================================

@app.get("/api/unified/state")
async def get_unified_state():
    """Get everything in one call for UI initialization"""
    try:
        dna = await integration.get_agent_dna()
        agents = await integration.get_agents()
        balance = await integration.get_twag_balance()
        status = await integration.get_system_status()
        files = await integration.get_memory_files()
        
        return {
            "cognitive": {
                "dna": dna,
                "sliders": integration.cognitive_sliders,
                "thoughts": await integration.get_thought_stream()
            },
            "economic": {
                "balance": balance,
                "bonds": await integration.get_bonds()
            },
            "family": {
                "agents": agents,
                "chat": await integration.get_family_chat(10)
            },
            "memory": {
                "files": files[:10],
                "total_files": len(files)
            },
            "system": status
        }
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import uvicorn
    print("Starting Chimera API Server on port 9000...")
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
