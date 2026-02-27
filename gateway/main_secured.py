"""
Gateway - King Kimi's Royal Gateway (SECURITY HARDENED)
With comprehensive security: CORS, auth, rate limiting, input validation, audit logging
"""
import os
import sys
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from pathlib import Path

# Add parent to path for family access
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException, Depends, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, validator
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Import security middleware
from gateway.security_middleware import (
    SecurityConfig, SecurityLevel, init_security, get_security,
    SecureHeadersMiddleware, RequestValidationMiddleware,
    InputValidator, CSRFProtection, AuditLogger
)

# Import family systems
from family.agent_registry import AgentRegistry
from family.family_orchestrator import FamilyOrchestrator
from family.royal_command import RoyalCommand
from gateway.llm_bridge import handle_chat

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment
from dotenv import load_dotenv
load_dotenv()

# Security configuration
API_KEY = os.getenv("MOLTBOT_API_KEY") or os.getenv("GATEWAY_API_KEY")
if not API_KEY:
    import secrets
    API_KEY = secrets.token_urlsafe(32)
    logger.warning(f"No API key configured. Generated temporary key: {API_KEY[:16]}...")

ADMIN_KEY = os.getenv("MOLTBOT_ADMIN_KEY") or API_KEY
INTERNAL_KEY = os.getenv("MOLTBOT_INTERNAL_KEY")

# Initialize security
security_config = SecurityConfig(
    api_key=API_KEY,
    admin_key=ADMIN_KEY,
    internal_key=INTERNAL_KEY,
    cors_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(","),
    rate_limit_requests=int(os.getenv("RATE_LIMIT_REQUESTS", "100")),
    rate_limit_window=int(os.getenv("RATE_LIMIT_WINDOW", "60")),
    max_request_size=int(os.getenv("MAX_REQUEST_SIZE", "10485760"))  # 10MB
)

security = init_security(security_config)
auth_manager = security["auth"]
audit_logger = security["audit"]

# Initialize FastAPI app
app = FastAPI(
    title="King Kimi's Royal Gateway",
    description="Secure API Gateway with comprehensive security hardening",
    version="2.0.0-secure"
)

# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Add security middleware
app.add_middleware(SecureHeadersMiddleware)
app.add_middleware(RequestValidationMiddleware, config=security_config)

# CORS - Restricted to specific origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=security_config.cors_origins,
    allow_credentials=security_config.cors_allow_credentials,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
    max_age=600
)

# Trusted host middleware
allowed_hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

# Initialize family systems
registry = AgentRegistry()
orchestrator = FamilyOrchestrator()
king = RoyalCommand()

# ============================================================================
# Pydantic Models with Validation
# ============================================================================

class ChatMessage(BaseModel):
    sender_id: str = Field(..., min_length=1, max_length=64, regex=r'^[a-zA-Z0-9_-]+$')
    content: str = Field(..., min_length=1, max_length=10000)
    
    @validator('content')
    def validate_content(cls, v):
        # Sanitize content
        v = InputValidator.sanitize_string(v, max_length=10000)
        # Check for dangerous patterns
        if '<script' in v.lower() or 'javascript:' in v.lower():
            raise ValueError('Content contains potentially dangerous patterns')
        return v


class LLMChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    agent_id: Optional[str] = Field(default="user", max_length=64, regex=r'^[a-zA-Z0-9_-]*$')
    
    @validator('message')
    def validate_message(cls, v):
        v = InputValidator.sanitize_string(v, max_length=10000)
        return v


class DecreeRequest(BaseModel):
    decree: str = Field(..., min_length=1, max_length=1000)
    
    @validator('decree')
    def validate_decree(cls, v):
        v = InputValidator.sanitize_string(v, max_length=1000)
        return v


class SummonRequest(BaseModel):
    agent_id: str = Field(..., min_length=1, max_length=64, regex=r'^[a-zA-Z0-9_-]+$')
    task: str = Field(..., min_length=1, max_length=2000)
    
    @validator('task')
    def validate_task(cls, v):
        v = InputValidator.sanitize_string(v, max_length=2000)
        return v


class FileOperationRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=4096)
    content: Optional[str] = Field(default=None, max_length=5*1024*1024)  # 5MB
    
    @validator('path')
    def validate_path(cls, v):
        # Basic path validation
        if '\x00' in v or '..' in v:
            raise ValueError('Invalid path characters')
        return v


class ShellCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=8192)
    
    @validator('command')
    def validate_command(cls, v):
        v = InputValidator.sanitize_string(v, max_length=8192)
        # Check for dangerous patterns
        dangerous = [';', '|', '&', '$', '`', '$(', '>', '<', '&&', '||']
        for char in dangerous:
            if char in v:
                raise ValueError(f'Command contains dangerous character: {char}')
        return v


# ============================================================================
# Authentication Dependencies
# ============================================================================

async def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False))):
    """Verify standard API key"""
    return await auth_manager.verify_api_key(credentials)

async def verify_admin(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False))):
    """Verify admin API key"""
    return await auth_manager.verify_admin(credentials)

# ============================================================================
# Exception Handlers
# ============================================================================

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions"""
    logger.error(f"Unhandled exception: {type(exc).__name__}: {exc}")
    audit_logger.log_suspicious(
        request.client.host if request.client else "unknown",
        "unhandled_exception",
        f"{type(exc).__name__}: {str(exc)[:100]}"
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "request_id": getattr(request.state, 'request_id', 'unknown')}
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with audit logging"""
    if exc.status_code in (401, 403):
        audit_logger.log_auth_attempt(
            False,
            request.client.host if request.client else "unknown",
            request.url.path,
            exc.detail
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )

# ============================================================================
# Routes
# ============================================================================

@app.get("/health")
@limiter.limit("30/minute")
async def health(request: Request):
    """Health check endpoint"""
    return {
        "status": "ok",
        "king": "kimi",
        "realm": "operational",
        "secure": True,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/csrf-token")
@limiter.limit("10/minute")
async def get_csrf_token(request: Request):
    """Get a CSRF token for form submissions"""
    session_id = request.headers.get("X-Session-ID") or str(request.client.host)
    token = security["csrf"].generate_token(session_id)
    return {"csrf_token": token}


@app.post("/llm-chat")
@limiter.limit("20/minute")
async def llm_chat(
    req: LLMChatRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Chat with Kimi via LLM (secured)"""
    audit_logger.log_access(
        request.client.host if request.client else "unknown",
        "api_user",
        "/llm-chat",
        "chat"
    )
    
    response = await handle_chat({"message": req.message})
    return {
        "response": response.get("response", ""),
        "model": response.get("model", "unknown"),
        "agent": "kimi"
    }


@app.get("/agents")
@limiter.limit("60/minute")
async def get_agents(
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Get all agents in the royal court (secured)"""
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
@limiter.limit("60/minute")
async def get_family_chat(
    request: Request,
    limit: int = 50,
    _: str = Depends(verify_api_key)
):
    """Get family chat history (secured)"""
    # Validate limit
    if limit < 1 or limit > 1000:
        raise HTTPException(status_code=400, detail="Limit must be between 1 and 1000")
    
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
@limiter.limit("30/minute")
async def send_message(
    msg: ChatMessage,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Send a message to the family chat (secured)"""
    audit_logger.log_access(
        request.client.host if request.client else "unknown",
        msg.sender_id,
        "/family-chat",
        "send"
    )
    
    msg_id = registry.send_message(
        sender_id=msg.sender_id,
        content=msg.content,
        msg_type="chat"
    )
    
    # If user sends message, have Kimi respond
    if msg.sender_id == "user":
        registry.send_message(
            sender_id="kimi",
            content=f"My liege says: {msg.content[:200]}",
            msg_type="response"
        )
    
    return {"id": msg_id, "status": "sent"}


@app.post("/royal-decree")
@limiter.limit("10/minute")
async def royal_decree(
    req: DecreeRequest,
    request: Request,
    _: str = Depends(verify_admin)  # Requires admin key
):
    """Issue a royal decree (admin only)"""
    audit_logger.log_access(
        request.client.host if request.client else "unknown",
        "admin",
        "/royal-decree",
        "decree"
    )
    
    king.royal_decree(req.decree)
    return {"decree": req.decree, "issued_by": "kimi", "status": "proclaimed"}


@app.post("/hold-court")
@limiter.limit("10/minute")
async def hold_court(
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Hold royal court"""
    king.royal_audience()
    return {"status": "court_is_in_session", "king": "kimi"}


@app.post("/summon")
@limiter.limit("20/minute")
async def summon_agent(
    req: SummonRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Summon an agent for a task"""
    audit_logger.log_access(
        request.client.host if request.client else "unknown",
        "api_user",
        "/summon",
        f"summon:{req.agent_id}"
    )
    
    king.summon_subject(req.agent_id, req.task)
    return {"agent": req.agent_id, "task": req.task, "summoned": True}


@app.get("/trader-profile")
@limiter.limit("30/minute")
async def trader_profile(
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Get trader profile"""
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
@limiter.limit("30/minute")
async def get_status(
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Get full kingdom status"""
    family = orchestrator.get_family_status()
    return {
        "gateway": "operational",
        "king": "kimi",
        "agents_online": family["active_agents"],
        "family_chat_messages": family["family_chat_messages"],
        "active_tasks": family["active_tasks"],
        "realm_status": "thriving",
        "secure_mode": True
    }


# ============================================================================
# Tool Endpoints (Secured)
# ============================================================================

ALLOWED_SHELL_COMMANDS = {
    'dir', 'ls', 'echo', 'cat', 'type', 'head', 'tail', 'find', 'grep',
    'wc', 'pwd', 'cd', 'whoami', 'date', 'time', 'git', 'python', 'python3'
}

ALLOWED_PATHS = []
for p in [os.getcwd(), os.path.expanduser("~")]:
    try:
        ALLOWED_PATHS.append(str(Path(p).resolve()))
    except Exception:
        pass


@app.post("/tools/read_file")
@limiter.limit("60/minute")
async def read_file(
    req: FileOperationRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Read file contents (secured)"""
    ip = request.client.host if request.client else "unknown"
    
    # Validate path
    if not InputValidator.validate_path(req.path, ALLOWED_PATHS):
        audit_logger.log_file_access(ip, "api_user", req.path, "read", False)
        raise HTTPException(status_code=403, detail="Path not allowed")
    
    try:
        resolved_path = Path(req.path).resolve()
        
        # Double-check path is safe
        if not any(str(resolved_path).startswith(allowed) for allowed in ALLOWED_PATHS):
            audit_logger.log_file_access(ip, "api_user", str(resolved_path), "read", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        # Check file size before reading
        if resolved_path.exists() and resolved_path.is_file():
            size = resolved_path.stat().st_size
            if size > 5 * 1024 * 1024:  # 5MB limit
                raise HTTPException(status_code=413, detail="File too large")
        
        with open(resolved_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read(5 * 1024 * 1024 + 1)
            truncated = len(content) > 5 * 1024 * 1024
            if truncated:
                content = content[:5 * 1024 * 1024]
        
        audit_logger.log_file_access(ip, "api_user", str(resolved_path), "read", True)
        return {"content": content, "truncated": truncated}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Read file error: {e}")
        audit_logger.log_file_access(ip, "api_user", req.path, "read", False)
        raise HTTPException(status_code=500, detail="Error reading file")


@app.post("/tools/write_file")
@limiter.limit("30/minute")
async def write_file(
    req: FileOperationRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Write file contents (secured)"""
    ip = request.client.host if request.client else "unknown"
    
    if req.content is None:
        raise HTTPException(status_code=400, detail="Content required")
    
    # Validate path
    if not InputValidator.validate_path(req.path, ALLOWED_PATHS):
        audit_logger.log_file_access(ip, "api_user", req.path, "write", False)
        raise HTTPException(status_code=403, detail="Path not allowed")
    
    try:
        resolved_path = Path(req.path).resolve()
        
        # Double-check path is safe
        if not any(str(resolved_path).startswith(allowed) for allowed in ALLOWED_PATHS):
            audit_logger.log_file_access(ip, "api_user", str(resolved_path), "write", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        # Ensure parent directory exists and is safe
        parent = resolved_path.parent
        if not any(str(parent).startswith(allowed) for allowed in ALLOWED_PATHS):
            audit_logger.log_file_access(ip, "api_user", str(parent), "write", False)
            raise HTTPException(status_code=403, detail="Parent directory not allowed")
        
        parent.mkdir(parents=True, exist_ok=True)
        
        with open(resolved_path, 'w', encoding='utf-8') as f:
            f.write(req.content)
        
        audit_logger.log_file_access(ip, "api_user", str(resolved_path), "write", True)
        return {"status": "written", "bytes": len(req.content)}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Write file error: {e}")
        audit_logger.log_file_access(ip, "api_user", req.path, "write", False)
        raise HTTPException(status_code=500, detail="Error writing file")


@app.post("/tools/list_dir")
@limiter.limit("60/minute")
async def list_dir(
    req: FileOperationRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """List directory contents (secured)"""
    ip = request.client.host if request.client else "unknown"
    path = req.path or "."
    
    # Validate path
    if not InputValidator.validate_path(path, ALLOWED_PATHS):
        audit_logger.log_file_access(ip, "api_user", path, "list", False)
        raise HTTPException(status_code=403, detail="Path not allowed")
    
    try:
        resolved_path = Path(path).resolve()
        
        # Double-check path is safe
        if not any(str(resolved_path).startswith(allowed) for allowed in ALLOWED_PATHS):
            audit_logger.log_file_access(ip, "api_user", str(resolved_path), "list", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        items = []
        for item in resolved_path.iterdir():
            items.append({
                "name": item.name,
                "type": "dir" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else 0
            })
            if len(items) >= 100:
                break
        
        audit_logger.log_file_access(ip, "api_user", str(resolved_path), "list", True)
        return {"items": items, "truncated": len(items) >= 100}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"List dir error: {e}")
        audit_logger.log_file_access(ip, "api_user", path, "list", False)
        raise HTTPException(status_code=500, detail="Error listing directory")


@app.post("/tools/shell")
@limiter.limit("10/minute")
async def shell(
    req: ShellCommandRequest,
    request: Request,
    _: str = Depends(verify_api_key)
):
    """Execute shell command (secured)"""
    import subprocess
    import shlex
    
    ip = request.client.host if request.client else "unknown"
    
    # Validate command
    safe, reason = InputValidator.validate_command(req.command, ALLOWED_SHELL_COMMANDS)
    if not safe:
        audit_logger.log_command(ip, "api_user", req.command, False)
        raise HTTPException(status_code=403, detail=f"Command not allowed: {reason}")
    
    try:
        cmd_parts = shlex.split(req.command)
        if not cmd_parts:
            raise HTTPException(status_code=400, detail="Empty command")
        
        result = subprocess.run(
            cmd_parts,
            shell=False,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=os.getcwd()
        )
        
        audit_logger.log_command(ip, "api_user", req.command, True)
        return {
            "stdout": result.stdout[:2000],
            "stderr": result.stderr[:1000],
            "returncode": result.returncode
        }
        
    except subprocess.TimeoutExpired:
        audit_logger.log_command(ip, "api_user", req.command, False)
        raise HTTPException(status_code=408, detail="Command timed out")
    except Exception as e:
        logger.error(f"Shell execution error: {e}")
        audit_logger.log_command(ip, "api_user", req.command, False)
        raise HTTPException(status_code=500, detail="Error executing command")


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🔒 SECURED GATEWAY - King Kimi's Royal Gateway v2.0")
    print("=" * 60)
    print(f"🚀 Gateway: http://127.0.0.1:7345")
    print(f"🔐 Security: ENABLED")
    print(f"📝 API Key: {API_KEY[:16]}...")
    print(f"🛡️  Rate Limiting: {security_config.rate_limit_requests} req/{security_config.rate_limit_window}s")
    print(f"📦 Max Request Size: {security_config.max_request_size / 1024 / 1024:.1f} MB")
    print("=" * 60)
    
    uvicorn.run(
        app, 
        host="127.0.0.1", 
        port=7345, 
        log_level="info",
        access_log=True
    )
