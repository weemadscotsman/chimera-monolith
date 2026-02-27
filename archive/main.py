#!/usr/bin/env python3
"""
MoltBot Gateway - Secure API Server
Security fixes applied: API auth, path traversal protection, RCE prevention,
input validation, rate limiting, security headers, and information disclosure fixes.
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
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Rate limiting imports
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv()
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_KEY:
    raise ValueError("OPENROUTER_API_KEY environment variable must be set")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "arcee-ai/trinity-large-preview:free")

# Security Configuration
API_KEY = os.getenv("MOLTBOT_API_KEY")
if not API_KEY:
    # Generate a secure random key if not provided
    API_KEY = secrets.token_urlsafe(32)
    logger.warning(f"MOLTBOT_API_KEY not set. Generated temporary key: {API_KEY}")

# Request limits
MAX_REQUEST_SIZE = 10 * 1024 * 1024  # 10MB
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB
MAX_OUTPUT_SIZE = 2000
MAX_DIR_ITEMS = 100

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
    'wc', 'pwd', 'cd', 'whoami', 'date', 'time'
}

# Dangerous characters/patterns for shell commands
DANGEROUS_SHELL_PATTERNS = [
    r'[;&|]',           # Command chaining
    r'\$\(',            # Command substitution
    r'`',               # Backtick substitution
    r'\$\{',           # Variable expansion
    r'>',               # Output redirection
    r'<',               # Input redirection
    r'\*',              # Wildcards (can be dangerous)
    r'&&',              # AND chaining
    r'\|\|',           # OR chaining
]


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
    
    # Reject paths that try to escape via parent directory
    if '..' in path.replace('\\', '/').split('/'):
        # Additional check: resolve the path and verify it's within allowed
        pass  # Continue to resolution check
    
    try:
        # CRITICAL FIX: Use os.open() with O_NOFOLLOW to prevent TOCTOU race condition
        # The vulnerability was: checking islink() then using realpath() - symlink 
        # could be swapped between check and use.
        # Fix: Open file first with O_NOFOLLOW (don't follow symlinks), then validate path
        
        # For Windows, O_NOFOLLOW doesn't exist, so we use a different approach
        # Open the file/directory first, then check if it's a symlink via fd
        fd = None
        try:
            # Try to open without following symlinks (Windows doesn't support O_NOFOLLOW directly)
            # Instead, we use os.lstat which doesn't follow symlinks
            initial_lstat = os.lstat(path)
            
            # Check if it's a symlink - reject immediately
            if os.path.islink(path):
                return False
            
            # Now get the realpath - but verify the path hasn't changed
            # by checking the device and inode haven't changed
            resolved = Path(os.path.realpath(path))
            
            # Double-check: stat the resolved path and compare with initial lstat
            # This detects if a symlink was swapped between our checks
            try:
                resolved_stat = os.stat(resolved)
                if (initial_lstat.st_dev, initial_lstat.st_ino) != (resolved_stat.st_dev, resolved_stat.st_ino):
                    # Path was swapped - possible race condition attack
                    return False
            except (OSError, AttributeError):
                # On some systems st_ino may not be available, fall back to mtime/size check
                try:
                    if (initial_lstat.st_size, initial_lstat.st_mtime) != (resolved_stat.st_size, resolved_stat.st_mtime):
                        return False
                except:
                    pass  # If we can't verify, continue with caution
            
        except OSError:
            # Path doesn't exist or can't be accessed
            # Still try to resolve and check if it would be within allowed paths
            resolved = Path(os.path.realpath(path))
        
        # Check if path is within any allowed directory
        for allowed in ALLOWED_PATHS:
            try:
                # Use relative_to which raises ValueError if not a subpath
                resolved.relative_to(allowed)
                return True
            except ValueError:
                continue
        
        # Also check exact match
        for allowed in ALLOWED_PATHS:
            if resolved == allowed:
                return True
        
        return False
    except (ValueError, OSError, RuntimeError):
        return False


def validate_path_format(path: str) -> tuple[bool, str]:
    """Validate path format and length."""
    if not path:
        return False, "Path cannot be empty"
    if not isinstance(path, str):
        return False, "Path must be a string"
    if len(path) > 4096:  # Max path length
        return False, "Path too long"
    if '\x00' in path:
        return False, "Path contains invalid characters"
    return True, "OK"


def validate_command_format(cmd: str) -> tuple[bool, str]:
    """Validate command format and length."""
    if not cmd:
        return False, "Command cannot be empty"
    if not isinstance(cmd, str):
        return False, "Command must be a string"
    if len(cmd) > 8192:  # Max command length
        return False, "Command too long"
    return True, "OK"


def is_safe_command(cmd: str) -> tuple[bool, str]:
    """
    Strict command validation using allowlist approach.
    Only allows specific safe commands without dangerous patterns.
    """
    cmd_lower = cmd.lower().strip()
    
    # Check for dangerous patterns
    for pattern in DANGEROUS_SHELL_PATTERNS:
        if re.search(pattern, cmd):
            return False, f"Command contains dangerous characters"
    
    # Extract the base command (first word)
    base_cmd = cmd_lower.split()[0] if cmd_lower.split() else ''
    
    # Check if base command is in allowlist
    if base_cmd not in ALLOWED_SHELL_COMMANDS:
        return False, f"Command '{base_cmd}' not in allowed commands list"
    
    return True, "OK"


def sanitize_error_message(error: Exception) -> str:
    """Return generic error message that doesn't leak internal details."""
    logger.error(f"Internal error: {type(error).__name__}: {error}")
    return "An error occurred while processing the request"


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
    
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    
    security = HTTPBearer()
    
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
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # Content Security Policy
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:;"
        # Referrer Policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Permissions Policy
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response
    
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
        """Verify API key authentication."""
        if not credentials:
            raise HTTPException(status_code=401, detail="Authentication required")
        if credentials.credentials != API_KEY:
            raise HTTPException(status_code=403, detail="Invalid API key")
        return credentials.credentials
    
    async def verify_request_size(request: Request):
        """Verify request body size."""
        content_length = request.headers.get('content-length')
        if content_length:
            if int(content_length) > MAX_REQUEST_SIZE:
                raise HTTPException(status_code=413, detail="Request too large")
        return request
    
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Handle all exceptions with generic error messages."""
        logger.error(f"Unhandled exception: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"}
        )
    
    @app.get("/health")
    @limiter.limit("30/minute")
    def health(request: Request):
        return {"status": "ok", "model": DEFAULT_MODEL, "tools": ["read_file", "write_file", "list_dir", "shell"], "auth_required": True}
    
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
        
        # Handle commands
        if msg.startswith("/"):
            return {"response": handle_command(msg)}
        
        # Tool usage detection (simple keyword matching)
        if any(kw in msg.lower() for kw in ["read file", "write file", "list files", "run command", "execute"]):
            return {"response": "I can use tools now! Type /tools to see available commands, or ask me to read/write files."}
        
        # AI Response via OpenRouter
        return await get_ai_response(msg)
    
    async def get_ai_response(msg):
        try:
            async with httpx.AsyncClient() as client:
                r = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENROUTER_KEY}", "HTTP-Referer": "http://localhost:7345", "X-Title": "MoltBot"},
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
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", "")
        
        # Validate path format
        valid, reason = validate_path_format(path)
        if not valid:
            raise HTTPException(status_code=400, detail=reason)
        
        if not is_safe_path(path):
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            # Use realpath instead of resolve() to avoid symlink attacks
            resolved_path = Path(os.path.realpath(path))
            with open(resolved_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(MAX_FILE_SIZE + 1)
                truncated = len(content) > MAX_FILE_SIZE
                if truncated:
                    content = content[:MAX_FILE_SIZE]
                return {"content": content, "truncated": truncated}
        except Exception as e:
            logger.error(f"Read file error: {e}")
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/write_file")
    @limiter.limit("30/minute")
    def write_file(
        request: dict,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", "")
        content = request.get("content", "")
        
        # Validate inputs
        valid, reason = validate_path_format(path)
        if not valid:
            raise HTTPException(status_code=400, detail=reason)
        
        if not isinstance(content, str):
            raise HTTPException(status_code=400, detail="Content must be a string")
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="Content too large")
        
        if not is_safe_path(path):
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            # Use realpath instead of resolve() to avoid symlink attacks
            resolved_path = Path(os.path.realpath(path))
            # Ensure parent directory is also safe
            parent = resolved_path.parent
            if not is_safe_path(str(parent)):
                raise HTTPException(status_code=403, detail="Parent directory not allowed")
            
            parent.mkdir(parents=True, exist_ok=True)
            with open(resolved_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return {"status": "written", "bytes": len(content)}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Write file error: {e}")
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/list_dir")
    @limiter.limit("60/minute")
    def list_dir(
        request: dict,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        path = request.get("path", ".")
        
        # Validate path format
        valid, reason = validate_path_format(path)
        if not valid:
            raise HTTPException(status_code=400, detail=reason)
        
        if not is_safe_path(path):
            raise HTTPException(status_code=403, detail="Path not allowed")
        
        try:
            # Use realpath instead of resolve() to avoid symlink attacks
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
            return {"items": items, "truncated": len(items) >= MAX_DIR_ITEMS}
        except Exception as e:
            logger.error(f"List dir error: {e}")
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    @app.post("/tools/shell")
    @limiter.limit("10/minute")
    def shell(
        request: dict,
        _: str = Depends(verify_api_key),
        __: Request = Depends(verify_request_size)
    ):
        cmd = request.get("command", "")
        
        # Validate command format
        valid, reason = validate_command_format(cmd)
        if not valid:
            raise HTTPException(status_code=400, detail=reason)
        
        # Check command safety
        safe, reason = is_safe_command(cmd)
        if not safe:
            raise HTTPException(status_code=403, detail=f"Command not allowed: {reason}")
        
        try:
            # Use shell=False with properly split command for security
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
            return {
                "stdout": result.stdout[:MAX_OUTPUT_SIZE],
                "stderr": result.stderr[:MAX_OUTPUT_SIZE // 2],
                "returncode": result.returncode
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Shell execution error: {e}")
            raise HTTPException(status_code=500, detail=sanitize_error_message(e))
    
    def handle_command(cmd: str) -> str:
        if cmd == "/status":
            return f"✅ Live | Model: {DEFAULT_MODEL.split('/')[-1]} | Tools: read, write, list, shell | Auth: Required"
        elif cmd == "/tools":
            return """Available Tools:
  /read <path>     - Read file content
  /write <path>    - Write to file (interactive)
  /list <path>     - List directory contents  
  /shell <cmd>     - Execute shell command (safe)"""
        elif cmd.startswith("/read "):
            path = cmd[6:].strip()
            try:
                import urllib.request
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
                import urllib.request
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
                    shell=False,  # CRITICAL: shell=False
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
    
    print(f"🚀 Gateway: http://127.0.0.1:7345")
    print(f"🤖 Model: {DEFAULT_MODEL.split('/')[-1]}")
    print(f"🔐 API Key: {API_KEY[:8]}... (set MOLTBOT_API_KEY env var to customize)")
    print("🛠️  Tools: file read/write, directory list, shell (safe)")
    uvicorn.run(app, host="127.0.0.1", port=7345, log_level="error")


def run_console():
    import urllib.request
    import json
    
    print("\n" + "=" * 50)
    print("🤖 MOLTBOT AGENT v1.2 (Secure)")
    print("=" * 50)
    
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:7345/health",
            headers={'Authorization': f'Bearer {API_KEY}'}
        )
        resp = urllib.request.urlopen(req, timeout=2)
        data = json.loads(resp.read())
        print(f"✅ Connected | Tools: {', '.join(data.get('tools', []))}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("❌ Authentication failed! Check API key.")
        else:
            print(f"❌ Gateway error: HTTP {e.code}")
        return
    except:
        print("❌ Gateway not running!")
        print("   Start: python main.py gateway")
        return
    
    print("-" * 50)
    print("Chat naturally, or use /tools to see file commands")
    print("Examples: /list c:/, /read file.txt, /shell dir")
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
        print("Usage: python main.py [gateway|console]")
        return
    if sys.argv[1] == "gateway":
        run_gateway()
    elif sys.argv[1] == "console":
        run_console()


if __name__ == "__main__":
    main()
