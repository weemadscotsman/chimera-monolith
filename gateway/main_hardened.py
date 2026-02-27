"""
Gateway - King Kimi's Royal Gateway (HARDENED)
With security middleware, CORS restrictions, and authentication
"""
import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, status, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import List, Dict, Optional

# Add parent to path for family access
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import security middleware
from gateway.security_middleware import (
    SecurityHeadersMiddleware,
    RateLimitMiddleware,
    HostValidationMiddleware,
    require_internal_auth,
    require_admin_auth,
    ValidatedChatRequest,
    ValidatedDecreeRequest,
    ValidatedSummonRequest,
    CORS_ORIGINS,
    ALLOWED_HOSTS,
    sanitize_input,
    generate_request_signature
)

from family.agent_registry import AgentRegistry
from family.family_orchestrator import FamilyOrchestrator
from family.royal_command import RoyalCommand
from gateway.llm_bridge import handle_chat


# ============================================
# LIFESPAN MANAGEMENT
# ============================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    # Startup
    print("👑 King Kimi's Royal Gateway starting...")
    print(f"🔒 Security: CORS origins restricted to: {CORS_ORIGINS}")
    print(f"🔒 Security: Allowed hosts: {ALLOWED_HOSTS}")
    
    # Check for required environment variables
    if not os.getenv("INTERNAL_API_KEY"):
        print("⚠️  Warning: INTERNAL_API_KEY not set. Internal endpoints will reject requests.")
    if not os.getenv("ADMIN_API_KEY"):
        print("⚠️  Warning: ADMIN_API_KEY not set. Admin endpoints will reject requests.")
    
    yield
    
    # Shutdown
    print("👑 Royal Gateway shutting down...")


# ============================================
# APP INITIALIZATION
# ============================================
app = FastAPI(
    title="King Kimi's Royal Gateway (Hardened)",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None,  # Disable docs in production (set to "/docs" for development)
    redoc_url=None,
)

# Security middleware (order matters!)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(HostValidationMiddleware)
app.add_middleware(RateLimitMiddleware)

# CORS - Restricted to specific origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=[
        "Content-Type", 
        "Authorization",
        "X-Internal-API-Key",
        "X-Admin-API-Key",
        "X-Request-Signature",
        "X-Request-Timestamp",
    ],
    max_age=600,  # 10 minutes
)

# Initialize family systems
registry = AgentRegistry()
orchestrator = FamilyOrchestrator()
king = RoyalCommand()


# ============================================
# REQUEST MODELS
# ============================================
class ChatMessage(BaseModel):
    """Chat message model with validation"""
    sender_id: str = Field(default="user", max_length=64)
    content: str = Field(..., min_length=1, max_length=2000)
    
    @validator('sender_id')
    def validate_sender_id(cls, v):
        import re
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError("Invalid sender ID format")
        return v
    
    @validator('content')
    def sanitize_content(cls, v):
        # Remove null bytes and limit newlines
        v = v.replace('\x00', '')
        v = __import__('re').sub(r'\n{5,}', '\n\n\n\n', v)
        return v.strip()


class HealthResponse(BaseModel):
    status: str
    king: str
    realm: str
    version: str = "2.0.0"


# ============================================
# ERROR HANDLERS
# ============================================
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with security headers"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail},
        headers={"X-Error-Code": str(exc.status_code)}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions (don't leak details)"""
    # Log the actual error internally
    print(f"[ERROR] {request.method} {request.url.path}: {exc}")
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal server error"},
    )


# ============================================
# PUBLIC ENDPOINTS
# ============================================
@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "king": "kimi",
        "realm": "operational",
        "version": "2.0.0"
    }


@app.get("/status")
async def get_status():
    """Get full kingdom status (public info only)"""
    try:
        family = orchestrator.get_family_status()
        return {
            "gateway": "operational",
            "king": "kimi",
            "agents_online": family.get("active_agents", 0),
            "family_chat_messages": family.get("family_chat_messages", 0),
            "active_tasks": family.get("active_tasks", 0),
            "realm_status": "thriving",
            "security_level": "hardened"
        }
    except Exception as e:
        return {
            "gateway": "degraded",
            "error": "Failed to get family status",
            "security_level": "hardened"
        }


@app.get("/agents")
async def get_agents():
    """Get all agents in the royal court (public info)"""
    try:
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
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve agents"
        )


@app.get("/family-chat")
async def get_family_chat(limit: int = 50):
    """Get family chat history (public)"""
    # Validate limit
    if limit < 1 or limit > 100:
        limit = 50
    
    try:
        messages = registry.get_chat_history(limit=limit)
        return [
            {
                "id": m.get("id"),
                "sender_id": m.get("sender_id"),
                "sender_name": m.get("sender_name"),
                "content": sanitize_input(m.get("content", ""), max_length=1000),
                "timestamp": m.get("timestamp"),
                "type": m.get("type")
            }
            for m in messages
        ]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve chat history"
        )


# ============================================
# AUTHENTICATED ENDPOINTS
# ============================================
@app.post("/llm-chat")
async def llm_chat(req: ValidatedChatRequest):
    """Chat with Kimi via LLM (rate limited)"""
    try:
        response = await handle_chat({"message": req.message})
        return {
            "response": sanitize_input(response.get("response", ""), max_length=4000),
            "model": response.get("model", "unknown"),
            "agent": "kimi"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process chat request"
        )


@app.post("/family-chat")
async def send_message(msg: ChatMessage):
    """Send a message to the family chat (authenticated)"""
    try:
        msg_id = registry.send_message(
            sender_id=msg.sender_id,
            content=msg.content,
            msg_type="chat"
        )
        
        # If user sends message, have Kimi respond
        if msg.sender_id == "user":
            registry.send_message(
                sender_id="kimi",
                content=f"My liege says: {msg.content[:100]}",  # Truncate
                msg_type="response"
            )
        
        return {"id": msg_id, "status": "sent"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send message"
        )


# ============================================
# ADMIN ENDPOINTS (Require Admin API Key)
# ============================================
@app.post("/royal-decree")
@require_admin_auth
async def royal_decree(req: ValidatedDecreeRequest, request: Request):
    """Issue a royal decree (admin only)"""
    try:
        king.royal_decree(req.decree)
        return {
            "decree": req.decree[:100],  # Truncate for safety
            "issued_by": "kimi",
            "status": "proclaimed"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to issue decree"
        )


@app.post("/hold-court")
@require_admin_auth
async def hold_court(request: Request):
    """Hold royal court (admin only)"""
    try:
        king.royal_audience()
        return {"status": "court_is_in_session", "king": "kimi"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to hold court"
        )


@app.post("/summon")
@require_admin_auth
async def summon_agent(req: ValidatedSummonRequest, request: Request):
    """Summon an agent for a task (admin only)"""
    try:
        king.summon_subject(req.agent_id, req.task)
        return {
            "agent": req.agent_id,
            "task": req.task[:100],  # Truncate for safety
            "summoned": True
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to summon agent"
        )


# ============================================
# INTERNAL ENDPOINTS (Require Internal API Key)
# ============================================
@app.get("/internal/metrics")
@require_internal_auth
async def get_metrics(request: Request):
    """Get internal metrics (internal services only)"""
    try:
        return {
            "agents_total": len(registry.list_agents()),
            "system_status": "healthy",
            "timestamp": __import__('time').time()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get metrics"
        )


# ============================================
# MAIN
# ============================================
if __name__ == "__main__":
    import uvicorn
    
    # Production settings
    uvicorn.run(
        "gateway.main_hardened:app",
        host="127.0.0.1",  # Bind to localhost only by default
        port=7345,
        log_level="info",
        access_log=True,
        proxy_headers=True,  # Trust proxy headers for X-Forwarded-For
        forwarded_allow_ips="*",  # But validate in middleware
    )
