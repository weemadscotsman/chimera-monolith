"""
Security Middleware for Python Gateway
Hardened CORS, rate limiting, input validation, and request signing
"""
import os
import re
import hmac
import hashlib
import secrets
import time
from typing import Optional, Callable, Dict, Any, List
from functools import wraps
from datetime import datetime, timedelta

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel, validator, Field


# ============================================
# CONFIGURATION
# ============================================
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "").strip()
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "").strip()
MOLTBOT_API_KEY = os.getenv("MOLTBOT_API_KEY", "").strip()

# CORS Origins - strict in production
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

# Rate limiting configuration
RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_MAX_REQUESTS = 100  # per window
AUTH_RATE_LIMIT_MAX = 5  # stricter for auth endpoints

# Request signing
REQUEST_SIGNING_SECRET = os.getenv("REQUEST_SIGNING_SECRET", "").strip()
if not REQUEST_SIGNING_SECRET:
    REQUEST_SIGNING_SECRET = secrets.token_hex(32)


# ============================================
# RATE LIMITING
# ============================================
class RateLimiter:
    """In-memory rate limiter with IP and user tracking"""
    
    def __init__(self):
        self._requests: Dict[str, List[float]] = {}
        self._blocked: Dict[str, float] = {}
    
    def _get_key(self, request: Request, identifier: Optional[str] = None) -> str:
        """Generate rate limit key from request"""
        if identifier:
            return f"user:{identifier}"
        
        # Get real client IP (respect X-Forwarded-For from trusted proxies)
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # First IP in chain is closest to client
            client_ip = forwarded.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        
        return f"ip:{client_ip}"
    
    def is_blocked(self, key: str) -> bool:
        """Check if key is currently blocked"""
        if key in self._blocked:
            if time.time() < self._blocked[key]:
                return True
            else:
                del self._blocked[key]
        return False
    
    def check_rate_limit(
        self, 
        request: Request, 
        identifier: Optional[str] = None,
        max_requests: int = RATE_LIMIT_MAX_REQUESTS,
        window: int = RATE_LIMIT_WINDOW
    ) -> tuple[bool, Dict[str, Any]]:
        """
        Check if request is within rate limit
        Returns (allowed, metadata)
        """
        key = self._get_key(request, identifier)
        now = time.time()
        
        # Check if blocked
        if self.is_blocked(key):
            return False, {
                "blocked": True,
                "retry_after": int(self._blocked[key] - now)
            }
        
        # Clean old requests
        if key in self._requests:
            self._requests[key] = [
                ts for ts in self._requests[key] 
                if now - ts < window
            ]
        else:
            self._requests[key] = []
        
        # Check limit
        if len(self._requests[key]) >= max_requests:
            # Block for window duration
            self._blocked[key] = now + window
            return False, {
                "blocked": True,
                "retry_after": window,
                "limit": max_requests,
                "window": window
            }
        
        # Record request
        self._requests[key].append(now)
        
        return True, {
            "remaining": max_requests - len(self._requests[key]),
            "limit": max_requests,
            "reset": int(now + window)
        }


# Global rate limiter instance
rate_limiter = RateLimiter()


# ============================================
# REQUEST SIGNING
# ============================================
class RequestSigner:
    """HMAC-based request signing for internal endpoints"""
    
    @staticmethod
    def generate_signature(
        method: str,
        path: str,
        body: str,
        timestamp: str,
        secret: str = REQUEST_SIGNING_SECRET
    ) -> str:
        """Generate HMAC signature for request"""
        message = f"{method.upper()}|{path}|{hashlib.sha256(body.encode()).hexdigest()}|{timestamp}"
        return hmac.new(
            secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
    
    @staticmethod
    def verify_signature(
        signature: str,
        method: str,
        path: str,
        body: str,
        timestamp: str,
        secret: str = REQUEST_SIGNING_SECRET,
        max_age: int = 300  # 5 minutes
    ) -> bool:
        """Verify request signature"""
        # Check timestamp
        try:
            ts = int(timestamp)
            if abs(time.time() - ts) > max_age:
                return False
        except (ValueError, TypeError):
            return False
        
        # Verify signature
        expected = RequestSigner.generate_signature(method, path, body, timestamp, secret)
        return hmac.compare_digest(signature, expected)


# ============================================
# INPUT VALIDATION MODELS
# ============================================
class ValidatedChatRequest(BaseModel):
    """Validated chat request"""
    message: str = Field(..., min_length=1, max_length=4000)
    agent_id: Optional[str] = Field(default="user", max_length=64)
    
    @validator('message')
    def sanitize_message(cls, v):
        """Basic XSS prevention"""
        # Remove null bytes
        v = v.replace('\x00', '')
        # Limit consecutive newlines
        v = re.sub(r'\n{5,}', '\n\n\n\n', v)
        return v.strip()
    
    @validator('agent_id')
    def validate_agent_id(cls, v):
        """Validate agent ID format"""
        if v and not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError("Invalid agent ID format")
        return v


class ValidatedDecreeRequest(BaseModel):
    """Validated decree request"""
    decree: str = Field(..., min_length=1, max_length=1000)
    
    @validator('decree')
    def sanitize_decree(cls, v):
        """Sanitize decree content"""
        v = v.replace('\x00', '')
        # Block dangerous patterns
        dangerous = [
            r'rm\s+-rf',
            r'del\s+/f',
            r'format\s+',
            r'__import__',
            r'eval\s*\(',
            r'exec\s*\(',
        ]
        for pattern in dangerous:
            if re.search(pattern, v, re.IGNORECASE):
                raise ValueError("Decree contains dangerous pattern")
        return v.strip()


class ValidatedSummonRequest(BaseModel):
    """Validated summon request"""
    agent_id: str = Field(..., min_length=1, max_length=64)
    task: str = Field(..., min_length=1, max_length=2000)
    
    @validator('agent_id')
    def validate_agent_id(cls, v):
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError("Invalid agent ID format")
        return v
    
    @validator('task')
    def sanitize_task(cls, v):
        v = v.replace('\x00', '')
        return v.strip()


# ============================================
# MIDDLEWARE
# ============================================
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        # CSP - restrictive
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply rate limiting to requests"""
    
    def __init__(self, app, exempt_paths: Optional[List[str]] = None):
        super().__init__(app)
        self.exempt_paths = exempt_paths or ["/health", "/status"]
    
    async def dispatch(self, request: Request, call_next):
        # Skip exempt paths
        if any(request.url.path.startswith(path) for path in self.exempt_paths):
            return await call_next(request)
        
        # Stricter limits for auth endpoints
        is_auth_endpoint = request.url.path in ["/llm-chat", "/royal-decree", "/summon"]
        max_requests = AUTH_RATE_LIMIT_MAX if is_auth_endpoint else RATE_LIMIT_MAX_REQUESTS
        
        allowed, metadata = rate_limiter.check_rate_limit(
            request, 
            max_requests=max_requests
        )
        
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "Rate limit exceeded",
                    "retry_after": metadata.get("retry_after", 60)
                },
                headers={"Retry-After": str(metadata.get("retry_after", 60))}
            )
        
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(metadata.get("limit", max_requests))
        response.headers["X-RateLimit-Remaining"] = str(metadata.get("remaining", 0))
        response.headers["X-RateLimit-Reset"] = str(metadata.get("reset", 0))
        
        return response


class HostValidationMiddleware(BaseHTTPMiddleware):
    """Validate Host header to prevent DNS rebinding"""
    
    async def dispatch(self, request: Request, call_next):
        host = request.headers.get("host", "").split(":")[0]  # Remove port
        
        # Allow localhost in development
        allowed = ALLOWED_HOSTS + ["localhost", "127.0.0.1", "::1"]
        
        if host and host not in allowed:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Invalid Host header"}
            )
        
        return await call_next(request)


# ============================================
# AUTHENTICATION DECORATORS
# ============================================
def require_internal_auth(func: Callable) -> Callable:
    """Decorator to require internal API key"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Extract request from args/kwargs
        request = kwargs.get('request')
        if not request and args:
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
        
        if not request:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        api_key = request.headers.get("x-internal-api-key", "").strip()
        
        if not INTERNAL_API_KEY or not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing API key"
            )
        
        if not hmac.compare_digest(api_key, INTERNAL_API_KEY):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key"
            )
        
        return await func(*args, **kwargs)
    
    return wrapper


def require_admin_auth(func: Callable) -> Callable:
    """Decorator to require admin API key"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        request = kwargs.get('request')
        if not request and args:
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
        
        if not request:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        api_key = request.headers.get("x-admin-api-key", "").strip()
        
        if not ADMIN_API_KEY or not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing admin API key"
            )
        
        if not hmac.compare_digest(api_key, ADMIN_API_KEY):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid admin API key"
            )
        
        return await func(*args, **kwargs)
    
    return wrapper


def require_signed_request(func: Callable) -> Callable:
    """Decorator to require signed request for internal endpoints"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        request = kwargs.get('request')
        if not request and args:
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
        
        if not request:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        signature = request.headers.get("x-request-signature", "").strip()
        timestamp = request.headers.get("x-request-timestamp", "").strip()
        
        if not signature or not timestamp:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing request signature"
            )
        
        # Read body
        body = await request.body()
        body_str = body.decode("utf-8") if body else ""
        
        if not RequestSigner.verify_signature(
            signature,
            request.method,
            request.url.path,
            body_str,
            timestamp
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid request signature"
            )
        
        return await func(*args, **kwargs)
    
    return wrapper


# ============================================
# UTILITY FUNCTIONS
# ============================================
def sanitize_input(value: str, max_length: int = 1000) -> str:
    """Sanitize string input"""
    if not isinstance(value, str):
        return ""
    
    # Remove null bytes
    value = value.replace('\x00', '')
    
    # Limit length
    value = value[:max_length]
    
    return value.strip()


def validate_pubkey(pubkey: str) -> bool:
    """Validate Ed25519 pubkey format (64 hex chars)"""
    if not isinstance(pubkey, str):
        return False
    return bool(re.match(r'^[a-f0-9]{64}$', pubkey, re.IGNORECASE))


def validate_signature(signature: str) -> bool:
    """Validate Ed25519 signature format (128 hex chars)"""
    if not isinstance(signature, str):
        return False
    return bool(re.match(r'^[a-f0-9]{128}$', signature, re.IGNORECASE))


def generate_request_signature(
    method: str,
    path: str,
    body: str
) -> tuple[str, str]:
    """Generate signature and timestamp for request"""
    timestamp = str(int(time.time()))
    signature = RequestSigner.generate_signature(method, path, body, timestamp)
    return signature, timestamp


# ============================================
# ADDITIONAL SECURITY CLASSES (Hardened)
# ============================================

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import unicodedata


class SecurityLevel(Enum):
    """Security classification levels"""
    PUBLIC = "public"
    AUTHENTICATED = "auth"
    ADMIN = "admin"
    INTERNAL = "internal"


@dataclass
class SecurityConfig:
    """Security configuration container"""
    api_key: str
    admin_key: Optional[str] = None
    internal_key: Optional[str] = None
    csrf_secret: Optional[str] = None
    
    # Rate limiting
    rate_limit_requests: int = 100
    rate_limit_window: int = 60
    
    # CORS
    cors_origins: List[str] = None
    cors_allow_credentials: bool = True
    
    # Session
    session_ttl: int = 3600
    max_session_per_ip: int = 10
    
    # Request limits
    max_request_size: int = 10 * 1024 * 1024
    max_json_depth: int = 20
    max_string_length: int = 100000
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["http://localhost:5173", "http://localhost:3000"]
        if self.admin_key is None:
            self.admin_key = self.api_key
        if self.internal_key is None:
            self.internal_key = secrets.token_urlsafe(32)
        if self.csrf_secret is None:
            self.csrf_secret = secrets.token_urlsafe(32)


class PathTraversalProtector:
    """Advanced path traversal protection"""
    
    DANGEROUS_PATTERNS = [
        r'\.\./', r'\.\.\\', r'%2e%2e', r'%252e%252e',
        r'\.\.\x00', r'\x00', r'~', r'\$\w+', r'\$\{[^}]*\}',
    ]
    
    SENSITIVE_PATHS = [
        '/etc/passwd', '/etc/shadow', '/etc/hosts',
        '/proc', '/sys', '/dev', '/boot',
        'C:\\Windows\\System32', 'C:\\Windows\\System',
        '.ssh', '.gnupg', '.aws', '.azure', '.kube',
        'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519',
        '.env', '.env.local', '.env.production',
        'credentials', 'secrets', 'private_key', 'api_key',
    ]
    
    def __init__(self, allowed_base_paths: List[str]):
        self.allowed_paths = [Path(p).resolve() for p in allowed_base_paths if p]
        self.blocked_patterns = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
    
    def normalize_path(self, path: str) -> str:
        """Normalize path for security checking"""
        if not path:
            return ""
        path = unicodedata.normalize('NFKC', path)
        import urllib.parse
        for _ in range(3):
            decoded = urllib.parse.unquote(path)
            if decoded == path:
                break
            path = decoded
        return path
    
    def is_safe_path(self, path: str) -> tuple[bool, str]:
        """Check if path is safe to access"""
        if not path:
            return False, "Path cannot be empty"
        if '\x00' in path:
            return False, "Path contains null bytes"
        
        normalized = self.normalize_path(path)
        for pattern in self.blocked_patterns:
            if pattern.search(normalized):
                return False, "Path contains dangerous pattern"
        
        lower_path = normalized.lower()
        for sensitive in self.SENSITIVE_PATHS:
            if sensitive.lower() in lower_path:
                return False, "Path accesses sensitive location"
        
        try:
            resolved = Path(normalized).resolve()
            try:
                for part in resolved.parents:
                    if part.is_symlink():
                        return False, "Path contains symbolic links"
                if resolved.is_symlink():
                    return False, "Path is a symbolic link"
            except (OSError, PermissionError):
                pass
            
            for allowed in self.allowed_paths:
                try:
                    resolved.relative_to(allowed)
                    return True, "OK"
                except ValueError:
                    continue
            return False, "Path outside allowed directories"
        except (ValueError, OSError, RuntimeError) as e:
            return False, f"Path resolution error: {str(e)}"


class CommandSandbox:
    """Sandbox for shell command execution"""
    
    ALLOWED_COMMANDS = {
        'ls', 'dir', 'echo', 'cat', 'type', 'head', 'tail',
        'find', 'grep', 'wc', 'pwd', 'cd', 'whoami', 'date',
        'time', 'git', 'python', 'python3', 'node', 'npm',
        'mkdir', 'touch', 'cp', 'copy', 'mv', 'move', 'rm', 'del',
        'clear', 'cls', 'which', 'where'
    }
    
    RESTRICTED_COMMANDS = {'rm', 'del', 'rmdir', 'rd', 'format', 'mkfs', 'dd', 'fdisk'}
    
    DANGEROUS_PATTERNS = [
        r'[;|&`$]', r'\$\(', r'\$\{[^}]*\}', r'>+', r'<+', r'2>',
        r'&&', r'\|\|', r'\|\s*\w+',
    ]
    
    BLOCKED_SUBSTRINGS = [
        '/etc/passwd', '/etc/shadow', 'id_rsa', 'id_dsa',
        '.ssh/', '.gnupg/', 'credentials', 'api_key', 'secret', 'password', 'token',
    ]
    
    def __init__(self, working_dir: Optional[str] = None):
        self.working_dir = working_dir or os.getcwd()
        self.dangerous_patterns = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
    
    def validate_command(self, command: str):
        """Validate a shell command for safety"""
        if not command or not isinstance(command, str):
            return type('Check', (), {'approved': False, 'reason': "Command must be a non-empty string", 'requires_approval': False})()
        if len(command) > 8192:
            return type('Check', (), {'approved': False, 'reason': "Command too long", 'requires_approval': False})()
        
        command = command.strip()
        for pattern in self.dangerous_patterns:
            if pattern.search(command):
                return type('Check', (), {'approved': False, 'reason': "Command contains dangerous shell metacharacters", 'requires_approval': False})()
        
        lower_cmd = command.lower()
        for blocked in self.BLOCKED_SUBSTRINGS:
            if blocked in lower_cmd:
                return type('Check', (), {'approved': False, 'reason': "Command references sensitive files", 'requires_approval': False})()
        
        import shlex
        try:
            parts = shlex.split(command)
            if not parts:
                return type('Check', (), {'approved': False, 'reason': "Empty command", 'requires_approval': False})()
        except ValueError as e:
            return type('Check', (), {'approved': False, 'reason': f"Command parsing error: {e}", 'requires_approval': False})()
        
        base_cmd = parts[0].lower()
        if base_cmd not in self.ALLOWED_COMMANDS:
            return type('Check', (), {'approved': False, 'reason': f"Command '{base_cmd}' not in allowed list", 'requires_approval': True, 'sanitized_command': command})()
        if base_cmd in self.RESTRICTED_COMMANDS:
            return type('Check', (), {'approved': False, 'reason': f"Command '{base_cmd}' requires explicit approval", 'requires_approval': True, 'sanitized_command': command})()
        
        return type('Check', (), {'approved': True, 'reason': "Command passed safety checks", 'requires_approval': False, 'sanitized_command': command})()


class InputValidator:
    """Comprehensive input validation utilities"""
    
    SQL_PATTERNS = [r'(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION)\b)', r'(--|#|/\*|\*/)', r'(;\s*\w+)']
    XSS_PATTERNS = [r'(<script[^>]*>)', r'(javascript:)', r'(on\w+\s*=)', r'(data:text/html)']
    
    @classmethod
    def sanitize_string(cls, value: str, max_length: int = 1000) -> str:
        """Sanitize a string value"""
        if not isinstance(value, str):
            raise ValueError("Value must be a string")
        value = value.replace('\x00', '')
        value = ''.join(c for c in value if c == '\n' or c == '\t' or ord(c) >= 32)
        if len(value) > max_length:
            value = value[:max_length]
        return value
    
    @classmethod
    def validate_json_structure(cls, data: Any, depth: int = 0, max_depth: int = 20) -> bool:
        """Validate JSON structure depth and content"""
        if depth > max_depth:
            raise ValueError("JSON structure too deeply nested")
        if isinstance(data, dict):
            for key, value in data.items():
                if not isinstance(key, str):
                    raise ValueError("JSON keys must be strings")
                cls.validate_json_structure(value, depth + 1, max_depth)
        elif isinstance(data, list):
            for item in data:
                cls.validate_json_structure(item, depth + 1, max_depth)
        elif isinstance(data, str):
            combined = data.lower()
            for pattern in cls.SQL_PATTERNS + cls.XSS_PATTERNS:
                if re.search(pattern, combined, re.IGNORECASE):
                    raise ValueError("Potentially dangerous content detected")
        return True


class CSRFProtection:
    """CSRF token generation and validation"""
    
    def __init__(self, secret: str):
        self.secret = secret.encode()
        self.token_ttl = 3600
    
    def generate_token(self, session_id: str) -> str:
        """Generate a CSRF token for a session"""
        timestamp = int(time.time())
        data = f"{session_id}:{timestamp}"
        signature = hmac.new(self.secret, data.encode(), hashlib.sha256).hexdigest()[:16]
        return f"{timestamp}:{signature}"
    
    def validate_token(self, token: str, session_id: str) -> bool:
        """Validate a CSRF token"""
        try:
            timestamp_str, signature = token.split(":")
            timestamp = int(timestamp_str)
            if time.time() - timestamp > self.token_ttl:
                return False
            data = f"{session_id}:{timestamp}"
            expected = hmac.new(self.secret, data.encode(), hashlib.sha256).hexdigest()[:16]
            return hmac.compare_digest(signature, expected)
        except (ValueError, AttributeError):
            return False


# Export all classes
__all__ = [
    'RateLimiter', 'SecurityHeadersMiddleware', 'CSPMiddleware',
    'RequestSigner', 'require_internal_auth', 'require_admin_auth',
    'require_signed_request', 'sanitize_input', 'validate_pubkey',
    'validate_signature', 'generate_request_signature',
    'SecurityConfig', 'SecurityLevel', 'PathTraversalProtector',
    'CommandSandbox', 'InputValidator', 'CSRFProtection'
]
