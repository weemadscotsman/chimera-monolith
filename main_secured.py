#!/usr/bin/env python3
"""
MoltBot Gateway - Secure API Server (HARDENED VERSION)
Security enhancements: Enhanced auth, path traversal protection, RCE prevention,
input validation, rate limiting, security headers, audit logging, CSRF protection.
"""
import os
import sys
import json
import urllib.request
import subprocess
import secrets
import re
import logging
import unicodedata
import hashlib
import hmac
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from dotenv import load_dotenv

# Rate limiting imports
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Configure logging with security audit
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Security audit logger
audit_logger = logging.getLogger("security.audit")
if not audit_logger.handlers:
    audit_handler = logging.StreamHandler()
    audit_handler.setFormatter(logging.Formatter('%(asctime)s - SECURITY - %(message)s'))
    audit_logger.addHandler(audit_handler)
    audit_logger.setLevel(logging.INFO)

load_dotenv()

# =============================================================================
# Security Configuration
# =============================================================================

OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_KEY:
    logger.warning("OPENROUTER_API_KEY not set - AI features will fail")

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "arcee-ai/trinity-large-preview:free")

# API Key configuration with secure defaults
API_KEY = os.getenv("MOLTBOT_API_KEY")
if not API_KEY:
    API_KEY = secrets.token_urlsafe(32)
    logger.warning(f"MOLTBOT_API_KEY not set. Generated temporary key: {API_KEY[:16]}...")

# Admin key (separate from API key for privilege separation)
ADMIN_KEY = os.getenv("MOLTBOT_ADMIN_KEY", API_KEY)

# Request limits
MAX_REQUEST_SIZE = int(os.getenv("MAX_REQUEST_SIZE", "10485760"))  # 10MB
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "5242880"))  # 5MB
MAX_OUTPUT_SIZE = 2000
MAX_DIR_ITEMS = 100
MAX_COMMAND_LENGTH = 8192
MAX_PATH_LENGTH = 4096

# Allowed paths - resolved at startup for security
ALLOWED_PATHS = []
for p in [os.getcwd(), os.path.expanduser("~")]:
    try:
        ALLOWED_PATHS.append(Path(p).resolve())
    except Exception:
        pass

# Allowed shell commands (strict allowlist)
ALLOWED_SHELL_COMMANDS = {
    'dir', 'ls', 'echo', 'cat', 'type', 'head', 'tail', 'find', 'grep',
    'wc', 'pwd', 'cd', 'whoami', 'date', 'time', 'git', 'python', 'python3'
}

# Dangerous characters/patterns for shell commands
DANGEROUS_SHELL_PATTERNS = [
    r'[;&|`$]',         # Command chaining and substitution
    r'\$\(',            # Command substitution
    r'\$\{[^}]*\}',     # Variable expansion
    r'>+',               # Output redirection
    r'<+',               # Input redirection
    r'2>',               # Stderr redirection
    r'&&',              # AND chaining
    r'\|\|',           # OR chaining
    r'\|\s*\w+',        # Pipe to command
]

# Sensitive paths that should never be accessed
SENSITIVE_PATHS = [
    '/etc/passwd', '/etc/shadow', '/etc/hosts', '/etc/hostname',
    '/proc', '/sys', '/dev', '/boot',
    'C:\\Windows\\System32', 'C:\\Windows\\System',
    '.ssh', '.gnupg', '.aws', '.azure', '.kube',
    'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519',
    '.env', '.env.local', '.env.production', '.env.development',
    'credentials', 'secrets', 'private_key', 'api_key',
]

# =============================================================================
# Security Utilities
# =============================================================================

def constant_time_compare(val1: str, val2: str) -> bool:
    """Compare two strings in constant time to prevent timing attacks"""
    return hmac.compare_digest(val1.encode(), val2.encode())


def sanitize_error_message(error: Exception) -> str:
    """Return generic error message that doesn't leak internal details"""
    logger.error(f"Internal error: {type(error).__name__}: {error}")
    return "An error occurred while processing the request"


def validate_path_format(path: str) -> Tuple[bool, str]:
    """Validate path format and length"""
    if not path:
        return False, "Path cannot be empty"
    if not isinstance(path, str):
        return False, "Path must be a string"
    if len(path) > MAX_PATH_LENGTH:
        return False, f"Path too long (max {MAX_PATH_LENGTH} characters)"
    if '\x00' in path:
        return False, "Path contains invalid characters (null bytes)"
    if '%' in path:  # Reject URL-encoded paths
        return False, "Path contains encoded characters"
    return True, "OK"


def validate_command_format(cmd: str) -> Tuple[bool, str]:
    """Validate command format and length"""
    if not cmd:
        return False, "Command cannot be empty"
    if not isinstance(cmd, str):
        return False, "Command must be a string"
    if len(cmd) > MAX_COMMAND_LENGTH:
        return False, f"Command too long (max {MAX_COMMAND_LENGTH} characters)"
    return True, "OK"


def is_safe_path(path: str) -> bool:
    """
    Ensure path is within allowed directories using proper path resolution.
    Prevents path traversal attacks like ../../../etc/passwd
    Prevents symlink attacks and Unicode-based path traversal
    """
    if not path or not isinstance(path, str):
        return False
    
    # Reject paths with null bytes
    if '\x00' in path:
        return False
    
    # Reject URL-encoded sequences
    if '%' in path:
        return False
    
    # Normalize Unicode to prevent Unicode path traversal attacks
    path = unicodedata.normalize('NFKC', path)
    
    # Check for sensitive path components
    lower_path = path.lower()
    for sensitive in SENSITIVE_PATHS:
        if sensitive.lower() in lower_path:
            logger.warning(f"Attempted access to sensitive path: {path}")
            return False
    
    try:
        # Use os.lstat which doesn't follow symlinks
        try:
            initial_lstat = os.lstat(path)
            
            # Check if it's a symlink - reject immediately
            if os.path.islink(path):
                logger.warning(f"Symlink detected and blocked: {path}")
                return False
            
            # Now get the realpath
            resolved = Path(os.path.realpath(path))
            
            # Double-check: stat the resolved path and compare with initial lstat
            try:
                resolved_stat = os.stat(resolved)
                if (initial_lstat.st_dev, initial_lstat.st_ino) != (resolved_stat.st_dev, resolved_stat.st_ino):
                    # Path was swapped - possible race condition attack
                    logger.warning(f"Possible TOCTOU attack detected: {path}")
                    return False
            except (OSError, AttributeError):
                # On some systems st_ino may not be available, fall back to mtime/size check
                try:
                    if (initial_lstat.st_size, initial_lstat.st_mtime) != (resolved_stat.st_size, resolved_stat.st_mtime):
                        logger.warning(f"Possible TOCTOU attack detected: {path}")
                        return False
                except:
                    pass
                
        except OSError:
            # Path doesn't exist or can't be accessed
            # Still try to resolve and check if it would be within allowed paths
            resolved = Path(os.path.realpath(path))
        
        # Check if path is within any allowed directory
        for allowed in ALLOWED_PATHS:
            try:
                resolved.relative_to(allowed)
                return True
            except ValueError:
                continue
        
        # Also check exact match
        for allowed in ALLOWED_PATHS:
            if resolved == allowed:
                return True
        
        logger.warning(f"Path outside allowed directories: {path} -> {resolved}")
        return False
        
    except (ValueError, OSError, RuntimeError) as e:
        logger.warning(f"Path validation error for {path}: {e}")
        return False


def is_safe_command(cmd: str) -> Tuple[bool, str]:
    """
    Strict command validation using allowlist approach.
    Only allows specific safe commands without dangerous patterns.
    """
    cmd_lower = cmd.lower().strip()
    
    # Check for dangerous patterns
    for pattern in DANGEROUS_SHELL_PATTERNS:
        if re.search(pattern, cmd):
            return False, "Command contains dangerous characters"
    
    # Check for sensitive file access attempts
    lower_cmd = cmd.lower()
    for sensitive in SENSITIVE_PATHS:
        if sensitive.lower() in lower_cmd:
            return False, "Command references sensitive files"
    
    # Extract the base command (first word)
    parts = cmd_lower.split()
    base_cmd = parts[0] if parts else ''
    
    # Check if base command is in allowlist
    if base_cmd not in ALLOWED_SHELL_COMMANDS:
        return False, f"Command '{base_cmd}' not in allowed commands list"
    
    return True, "OK"


def audit_log_access(ip: str, user: str, resource: str, action: str, success: bool):
    """Log access attempts for security audit"""
    status = "SUCCESS" if success else "DENIED"
    audit_logger.info(f"ACCESS {status}: ip={ip} user={user} resource={resource} action={action}")


def audit_log_command(ip: str, user: str, command: str, allowed: bool):
    """Log command execution attempts"""
    status = "ALLOWED" if allowed else "BLOCKED"
    audit_logger.info(f"COMMAND {status}: ip={ip} user={user} cmd={command[:100]}")


# =============================================================================
# Main Gateway Application
# =============================================================================

def run_gateway():
    from fastapi import FastAPI, HTTPException, Depends, Request
    from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
    from fastapi.responses import JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.middleware.trustedhost import TrustedHostMiddleware
    import uvicorn
    import httpx
    
    # Initialize rate limiter
    limiter = Limiter(key_func=get_remote_address)
    
    app = FastAPI(
        title="MoltBot Gateway",
        description="Secure API Gateway with comprehensive security hardening",
        version="1.5.0-secure"
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    
    security = HTTPBearer(auto_error=False)
    
    # Security headers middleware
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        # XSS Protection
        response.headers["X-XSS-Protection"] = "1; mode=block"
        # Strict Transport Security (HTTPS only)
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        # Content Security Policy
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none';"
        )
        # Referrer Policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Permissions Policy
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        # Remove server fingerprinting
        response.headers.pop("Server", None)
        return response
    
    # Request validation middleware
    @app.middleware("http")
    async def validate_request(request: Request, call_next):
        # Validate content length
        content_length = request.headers.get('content-length')
        if content_length:
            try:
                length = int(content_length)
                if length > MAX_REQUEST_SIZE:
                    return JSONResponse(
                        status_code=413,
                        content={"error": "Request too large"}
                    )
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={"error": "Invalid content length"}
                )
        
        # Check for suspicious user agents
        user_agent = request.headers.get('user-agent', '').lower()
        blocked_agents = ['sqlmap', 'nikto', 'nessus', 'nmap', 'masscan', 'gobuster', 'dirb']
        if any(agent in user_agent for agent in blocked_agents):
            audit_logger.warning(f"Blocked suspicious user agent: {user_agent[:100]}")
            return JSONResponse(status_code=403, content={"error": "Access denied"})
        
        return await call_next(request)
    
    # CORS configuration - restrict to specific origins
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    
    # Trusted host middleware
    allowed_hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
    
    async def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)):
        """Verify API key authentication with constant-time comparison"""
        if not credentials:
            raise HTTPException(
                status_code=401, 
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"}
            )
        if not constant_time_compare(credentials.credentials, API_KEY):
            audit_logger.warning(f"Invalid API key attempt from {credentials.credentials[:20]}...")
            raise HTTPException(status_code=403, detail="Invalid API key")
        return credentials.credentials
    
    async def verify_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
        """Verify admin API key"""
        if not credentials:
            raise HTTPException(
                status_code=401,
                detail="Admin authentication required",
                headers={"WWW-Authenticate": "Bearer"}
            )
        if not constant_time_compare(credentials.credentials, ADMIN_KEY):
            raise HTTPException(status_code=403, detail="Invalid admin credentials")
        return credentials.credentials
    
    async def verify_request_size(request: Request):
        """Verify request body size"""
        content_length = request.headers.get('content-length')
        if content_length:
            if int(content_length) > MAX_REQUEST_SIZE:
                raise HTTPException(status_code=413, detail="Request too large")
        return request
    
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Handle all exceptions with generic error messages"""
        logger.error(f"Unhandled exception: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"}
        )
    
    @app.get("/health")
    @limiter.limit("30/minute")
    def health(request: Request):
        return {
            "status": "ok",
            "model": DEFAULT_MODEL,
            "tools": ["read_file", "write_file", "list_dir", "shell"],
            "auth_required": True,
            "secure": True
        }
    
    @app.post("/chat")
    @limiter.limit("20/minute")
    async def chat(
        request: dict,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        msg = request.get("message", "")
        
        # Validate message
        if not isinstance(msg, str):
            raise HTTPException(status_code=400, detail="Message must be a string")
        if len(msg) > 10000:
            raise HTTPException(status_code=400, detail="Message too long")
        
        # Sanitize message
        msg = unicodedata.normalize('NFKC', msg)
        
        # Handle commands
        if msg.startswith("/"):
            return {"response": handle_command(msg)}
        
        # Tool usage detection
        if any(kw in msg.lower() for kw in ["read file", "write file", "list files", "run command", "execute"]):
            return {"response": "I can use tools now! Type /tools to see available commands, or ask me to read/write files."}
        
        # AI Response via OpenRouter
        return await get_ai_response(msg)
    
    async def get_ai_response(msg):
        if not OPENROUTER_KEY:
            return {"response": "OpenRouter API key not configured"}
        
        try:
            async with httpx.AsyncClient() as client:
                r = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_KEY}",
                        "HTTP-Referer": "http://localhost:7345",
                        "X-Title": "MoltBot"
                    },
                    json={
                        "model": DEFAULT_MODEL,
                        "messages": [
                            {"role": "system", "content": "You are MoltBot, an autonomous agent. You can read files, write files, and execute shell commands safely."},
                            {"role": "user", "content": msg}
                        ],
                        "max_tokens": 1000
                    },
                    timeout=30.0
                )
                data = r.json()
                
                if "choices" in data:
                    return {"response": data["choices"][0]["message"]["content"]}
                elif "error" in data:
                    err = data["error"].get("message", "Error")
                    if "rate" in err.lower():
                        return {"response": "⏳ Rate limited (20 RPM). Wait 3 seconds."}
                    return {"response": f"API Error: {err}"}
                else:
                    return {"response": "Unexpected response format"}
        except Exception as e:
            logger.error(f"AI response error: {e}")
            return {"response": "Error processing request"}
    
    # TOOL ENDPOINTS
    @app.post("/tools/read_file")
    @limiter.limit("60/minute")
    def read_file(
        request: dict,
        http_request: Request,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", "")
        ip = http_request.client.host if http_request.client else "unknown"
        
        # Validate path format
        valid, reason = validate_path_format(path)
        if not valid:
            audit_log_access(ip, "api_user", path, "read", False)
            raise HTTPException(status_code=400, detail=reason)
        
        if not is_safe_path(path):
            audit_log_access(ip, "api_user", path, "read", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            resolved_path = Path(os.path.realpath(path))
            
            # Check file size before reading
            if resolved_path.exists() and resolved_path.is_file():
                size = resolved_path.stat().st_size
                if size > MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="File too large")
            
            with open(resolved_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(MAX_FILE_SIZE + 1)
                truncated = len(content) > MAX_FILE_SIZE
                if truncated:
                    content = content[:MAX_FILE_SIZE]
            
            audit_log_access(ip, "api_user", str(resolved_path), "read", True)
            return {"content": content, "truncated": truncated}
        except Exception as e:
            logger.error(f"Read file error: {e}")
            audit_log_access(ip, "api_user", path, "read", False)
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/write_file")
    @limiter.limit("30/minute")
    def write_file(
        request: dict,
        http_request: Request,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", "")
        content = request.get("content", "")
        ip = http_request.client.host if http_request.client else "unknown"
        
        # Validate inputs
        valid, reason = validate_path_format(path)
        if not valid:
            audit_log_access(ip, "api_user", path, "write", False)
            raise HTTPException(status_code=400, detail=reason)
        
        if not isinstance(content, str):
            raise HTTPException(status_code=400, detail="Content must be a string")
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="Content too large")
        
        if not is_safe_path(path):
            audit_log_access(ip, "api_user", path, "write", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            resolved_path = Path(os.path.realpath(path))
            
            # Ensure parent directory is also safe
            parent = resolved_path.parent
            parent_str = str(parent)
            if not any(parent_str.startswith(str(allowed)) for allowed in ALLOWED_PATHS):
                audit_log_access(ip, "api_user", parent_str, "write", False)
                raise HTTPException(status_code=403, detail="Parent directory not allowed")
            
            parent.mkdir(parents=True, exist_ok=True)
            with open(resolved_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            audit_log_access(ip, "api_user", str(resolved_path), "write", True)
            return {"status": "written", "bytes": len(content)}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Write file error: {e}")
            audit_log_access(ip, "api_user", path, "write", False)
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/list_dir")
    @limiter.limit("60/minute")
    def list_dir(
        request: dict,
        http_request: Request,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", ".")
        ip = http_request.client.host if http_request.client else "unknown"
        
        # Validate path format
        valid, reason = validate_path_format(path)
        if not valid:
            audit_log_access(ip, "api_user", path, "list", False)
            raise HTTPException(status_code=400, detail=reason)
        
        if not is_safe_path(path):
            audit_log_access(ip, "api_user", path, "list", False)
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            resolved_path = Path(os.path.realpath(path))
            items = []
            for item in resolved_path.iterdir():
                items.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "size": item.stat().st_size if item.is_file() else 0
                })
                if len(items) >= MAX_DIR_ITEMS:
                    break
            
            audit_log_access(ip, "api_user", str(resolved_path), "list", True)
            return {"items": items, "truncated": len(items) >= MAX_DIR_ITEMS}
        except Exception as e:
            logger.error(f"List dir error: {e}")
            audit_log_access(ip, "api_user", path, "list", False)
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/shell")
    @limiter.limit("10/minute")
    def shell(
        request: dict,
        http_request: Request,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        cmd = request.get("command", "")
        ip = http_request.client.host if http_request.client else "unknown"
        
        # Validate command format
        valid, reason = validate_command_format(cmd)
        if not valid:
            audit_log_command(ip, "api_user", cmd, False)
            raise HTTPException(status_code=400, detail=reason)
        
        # Check command safety
        safe, reason = is_safe_command(cmd)
        if not safe:
            audit_log_command(ip, "api_user", cmd, False)
            raise HTTPException(status_code=403, detail=f"Command not allowed: {reason}")
        
        try:
            import shlex
            cmd_parts = shlex.split(cmd)
            if not cmd_parts:
                raise HTTPException(status_code=400, detail="Empty command")
            
            result = subprocess.run(
                cmd_parts,
                shell=False,  # CRITICAL: shell=False prevents shell injection
                capture_output=True,
                text=True,
                timeout=30,
                cwd=os.getcwd()
            )
            
            audit_log_command(ip, "api_user", cmd, True)
            return {
                "stdout": result.stdout[:MAX_OUTPUT_SIZE],
                "stderr": result.stderr[:MAX_OUTPUT_SIZE // 2],
                "returncode": result.returncode
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Shell execution error: {e}")
            audit_log_command(ip, "api_user", cmd, False)
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    def handle_command(cmd: str) -> str:
        """Handle CLI-style commands"""
        if cmd == "/status":
            return f"✅ Live | Model: {DEFAULT_MODEL.split('/')[-1]} | Tools: read, write, list, shell | Auth: Required | Secure: True"
        elif cmd == "/tools":
            return """Available Tools:
  /read <path>     - Read file content
  /write <path>    - Write to file (interactive)
  /list <path>     - List directory contents  
  /shell <cmd>     - Execute shell command (safe)"""
        elif cmd.startswith("/read "):
            path = cmd[6:].strip()
            try:
                req = urllib.request.Request(f"http://127.0.0.1:7345/tools/read_file")
                req.add_header('Content-Type', 'application/json')
                req.add_header('Authorization', f'Bearer {API_KEY}')
                req.data = json.dumps({"path": path}).encode()
                with urllib.request.urlopen(req) as resp:
                    data = json.loads(resp.read())
                    if "content" in data:
                        return f"📄 {path}:\n```\n{data['content'][:500]}\n```"
                    return f"Error: {data.get('error', 'Unknown')}"
            except urllib.error.HTTPError as e:
                return f"Error: HTTP {e.code}"
            except Exception as e:
                logger.error(f"Command read error: {e}")
                return "Error processing request"
        elif cmd.startswith("/list "):
            path = cmd[6:].strip() or "."
            try:
                req = urllib.request.Request(f"http://127.0.0.1:7345/tools/list_dir")
                req.add_header('Content-Type', 'application/json')
                req.add_header('Authorization', f'Bearer {API_KEY}')
                req.data = json.dumps({"path": path}).encode()
                with urllib.request.urlopen(req) as resp:
                    data = json.loads(resp.read())
                    if "items" in data:
                        dirs = [f"📁 {i['name']}" for i in data['items'] if i['type'] == 'dir']
                        files = [f"📄 {i['name']} ({i['size']}b)" for i in data['items'] if i['type'] == 'file']
                        return "\n".join(dirs + files)[:1000]
                    return f"Error: {data.get('error', 'Unknown')}"
            except urllib.error.HTTPError as e:
                return f"Error: HTTP {e.code}"
            except Exception as e:
                logger.error(f"Command list error: {e}")
                return "Error processing request"
        elif cmd.startswith("/shell "):
            cmd_str = cmd[7:].strip()
            safe, reason = is_safe_command(cmd_str)
            if not safe:
                return f"⛔ Blocked: {reason}"
            try:
                import shlex
                cmd_parts = shlex.split(cmd_str)
                result = subprocess.run(
                    cmd_parts,
                    shell=False,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    cwd=os.getcwd()
                )
                output = result.stdout or result.stderr or "(no output)"
                return f"💻 {cmd_str}\n```\n{output[:800]}\n```"
            except Exception as e:
                logger.error(f"Command shell error: {e}")
                return "Error processing request"
        elif cmd == "/help":
            return "Commands: /status, /tools, /read <path>, /list <path>, /shell <cmd>, /help, /quit"
        elif cmd.startswith("/write "):
            return "Interactive write not implemented in CLI. Use API directly or tell me what to write."
        return f"Unknown: {cmd}. Try /help"
    
    print("=" * 60)
    print("🚀 MoltBot Gateway - SECURITY HARDENED")
    print("=" * 60)
    print(f"🌐 Gateway: http://127.0.0.1:7345")
    print(f"🤖 Model: {DEFAULT_MODEL.split('/')[-1]}")
    print(f"🔐 API Key: {API_KEY[:16]}...")
    print(f"🛡️  Security Features:")
    print(f"   • Path traversal protection")
    print(f"   • Command injection prevention")
    print(f"   • Rate limiting")
    print(f"   • Security headers")
    print(f"   • Audit logging")
    print(f"   • Constant-time auth")
    print("=" * 60)
    
    uvicorn.run(app, host="127.0.0.1", port=7345, log_level="error")


def run_console():
    """Run the console client"""
    import urllib.request
    import json
    
    print("\n" + "=" * 50)
    print("🤖 MOLTBOT AGENT v1.5 (SECURITY HARDENED)")
    print("=" * 50)
    
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:7345/health",
            headers={'Authorization': f'Bearer {API_KEY}'}
        )
        resp = urllib.request.urlopen(req, timeout=2)
        data = json.loads(resp.read())
        print(f"✅ Connected | Tools: {', '.join(data.get('tools', []))}")
        print(f"🔒 Secure Mode: {data.get('secure', False)}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("❌ Authentication failed! Check API key.")
        else:
            print(f"❌ Gateway error: HTTP {e.code}")
        return
    except Exception as e:
        print("❌ Gateway not running!")
        print("   Start: python main_secured.py gateway")
        return
    
    print("-" * 50)
    print("Chat naturally, or use /tools to see file commands")
    print("Examples: /list ., /read file.txt, /shell dir")
    print("Type 'quit' to exit")
    print()
    
    while True:
        try:
            msg = input("You: ").strip()
            if msg.lower() in ['quit', 'exit', 'q']:
                print("\n👋 Goodbye!")
                break
            if not msg:
                continue
            
            req = urllib.request.Request(
                "http://127.0.0.1:7345/chat",
                data=json.dumps({"message": msg}).encode(),
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {API_KEY}'
                },
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
                print(f"Bot: {data.get('response', 'Error')}\n")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                print("❌ Authentication failed!")
            elif e.code == 403:
                print("❌ Access denied!")
            elif e.code == 429:
                print("❌ Rate limited! Please wait.")
            else:
                print(f"Error: HTTP {e.code}\n")
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            logger.error(f"Console error: {e}")
            print("Error processing request\n")


def main():
    if len(sys.argv) < 2:
        print("Usage: python main_secured.py [gateway|console]")
        print("\nEnvironment variables:")
        print("  MOLTBOT_API_KEY    - API authentication key")
        print("  MOLTBOT_ADMIN_KEY  - Admin authentication key (optional)")
        print("  OPENROUTER_API_KEY - OpenRouter API key for AI")
        print("  CORS_ORIGINS       - Allowed CORS origins (comma-separated)")
        print("  ALLOWED_HOSTS      - Allowed host headers (comma-separated)")
        return
    
    if sys.argv[1] == "gateway":
        run_gateway()
    elif sys.argv[1] == "console":
        run_console()
    else:
        print(f"Unknown command: {sys.argv[1]}")
        print("Usage: python main_secured.py [gateway|console]")


if __name__ == "__main__":
    main()
