from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import subprocess
import shlex
import os
import sys

# Add parent directory to path to import from main
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

tool_router = APIRouter()

# Security Configuration - must match main.py
API_KEY = os.getenv("MOLTBOT_API_KEY")
if not API_KEY:
    import secrets
    API_KEY = secrets.token_urlsafe(32)

security = HTTPBearer()

async def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify API key authentication."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    if credentials.credentials != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return credentials.credentials

# Strict allowlist for shell commands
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
    r'\*',              # Wildcards
    r'&&',              # AND chaining
    r'\|\|',           # OR chaining
]

# Shell metacharacters that are dangerous in any argument position
SHELL_METACHARACTERS = set(';|&$`<>*{}[]()\\!#~?\'"\n\r')


def validate_argument(arg: str) -> tuple[bool, str]:
    """Validate a single argument for shell metacharacters.
    
    Args:
        arg: The argument to validate
        
    Returns:
        (is_valid, error_message)
    """
    import re
    
    # Check for shell metacharacters in the argument
    for char in arg:
        if char in SHELL_METACHARACTERS:
            return False, f"Argument contains shell metacharacter: {repr(char)}"
    
    # Also check for dangerous patterns that might bypass simple char checks
    for pattern in DANGEROUS_SHELL_PATTERNS:
        if re.search(pattern, arg):
            return False, f"Argument contains dangerous pattern"
    
    return True, "OK"


@tool_router.post("/shell")
async def shell(
    payload: dict,
    _: str = Depends(verify_api_key)
):
    cmd = payload.get("command", "")
    if not cmd:
        raise HTTPException(status_code=400, detail="No command provided")
    
    import re
    
    # Validate command against dangerous patterns (preliminary check)
    for pattern in DANGEROUS_SHELL_PATTERNS:
        if re.search(pattern, cmd):
            raise HTTPException(status_code=403, detail="Command contains dangerous characters")
    
    # Extract base command and validate against allowlist
    cmd_lower = cmd.lower().strip()
    base_cmd = cmd_lower.split()[0] if cmd_lower.split() else ''
    
    if base_cmd not in ALLOWED_SHELL_COMMANDS:
        raise HTTPException(status_code=403, detail=f"Command '{base_cmd}' not in allowed commands list")
    
    # Use shell=False with properly split command for security
    try:
        cmd_parts = shlex.split(cmd)
        if not cmd_parts:
            raise HTTPException(status_code=400, detail="Empty command")
        
        # CRITICAL FIX: Validate each argument individually after shlex.split()
        # This prevents injection attacks like: 'echo' '$(id)' which passes
        # the raw string check but contains shell metacharacters in arguments
        for i, arg in enumerate(cmd_parts):
            valid, error = validate_argument(arg)
            if not valid:
                raise HTTPException(status_code=403, detail=f"Invalid argument {i}: {error}")
        
        p = subprocess.run(
            cmd_parts,
            shell=False,  # CRITICAL: shell=False prevents shell injection
            capture_output=True,
            text=True,
            timeout=30
        )
        return {"stdout": p.stdout, "stderr": p.stderr, "returncode": p.returncode}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Command execution failed: {str(e)}")
