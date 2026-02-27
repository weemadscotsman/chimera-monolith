"""
Safety Layer - Hardened Command Sanitization & Permission System
Safer than OpenClaw through explicit approvals and sandboxing
"""
import re
import os
import subprocess
import asyncio
import logging
import hashlib
import secrets
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import unicodedata

import aiofiles

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    SAFE = "safe"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class SafetyCheck:
    approved: bool
    risk_level: RiskLevel
    reason: str
    sanitized_command: Optional[str] = None
    requires_approval: bool = False
    operation_hash: Optional[str] = None


@dataclass
class SandboxConfig:
    """Sandbox configuration"""
    allowed_paths: List[Path] = field(default_factory=list)
    blocked_paths: List[Path] = field(default_factory=list)
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    max_output_size: int = 1024 * 1024  # 1MB
    command_timeout: int = 30
    max_commands_per_minute: int = 10
    auto_approve_shell: bool = False
    auto_approve_read: bool = True
    auto_approve_write: bool = False


class PathTraversalProtector:
    """Advanced path traversal protection"""
    
    # Dangerous path components
    DANGEROUS_PATTERNS = [
        r'\.\./',           # Unix parent dir
        r'\.\.\\',          # Windows parent dir
        r'%2e%2e',          # URL encoded ..
        r'%252e%252e',      # Double URL encoded
        r'\.\.\x00',        # Null byte after ..
        r'\x00',            # Null bytes
        r'~',               # Home directory expansion
        r'\$\w+',           # Environment variable expansion
        r'\$\{[^}]*\}',     # Braced variable expansion
    ]
    
    # Sensitive paths that should never be accessed
    SENSITIVE_PATHS = [
        '/etc/passwd', '/etc/shadow', '/etc/hosts',
        '/proc', '/sys', '/dev',
        'C:\\Windows\\System32', 'C:\\Windows\\System',
        '\\System32', '\\Windows',
        '.ssh', '.gnupg', '.aws', '.azure',
        'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519',
        '.env', '.env.local', '.env.production',
        'credentials', 'secrets', 'private_key',
    ]
    
    def __init__(self, allowed_base_paths: List[str]):
        self.allowed_paths = [Path(p).resolve() for p in allowed_base_paths if p]
        self.blocked_patterns = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
    
    def normalize_path(self, path: str) -> str:
        """Normalize path for security checking"""
        if not path:
            return ""
        
        # Normalize Unicode
        path = unicodedata.normalize('NFKC', path)
        
        # Decode URL encoding (multiple layers)
        import urllib.parse
        for _ in range(3):  # Handle double/triple encoding
            decoded = urllib.parse.unquote(path)
            if decoded == path:
                break
            path = decoded
        
        return path
    
    def is_safe_path(self, path: str) -> Tuple[bool, str]:
        """Check if path is safe to access"""
        if not path:
            return False, "Path cannot be empty"
        
        # Check for null bytes
        if '\x00' in path:
            return False, "Path contains null bytes"
        
        # Normalize the path
        normalized = self.normalize_path(path)
        
        # Check for dangerous patterns
        for pattern in self.blocked_patterns:
            if pattern.search(normalized):
                return False, f"Path contains dangerous pattern"
        
        # Check for sensitive path components
        lower_path = normalized.lower()
        for sensitive in self.SENSITIVE_PATHS:
            if sensitive.lower() in lower_path:
                return False, f"Path accesses sensitive location"
        
        try:
            # Resolve the path
            resolved = Path(normalized).resolve()
            
            # Check for symlinks - reject if path contains any symlinks
            try:
                for part in resolved.parents:
                    if part.is_symlink():
                        return False, "Path contains symbolic links"
                if resolved.is_symlink():
                    return False, "Path is a symbolic link"
            except (OSError, PermissionError):
                pass
            
            # Check if within allowed paths
            for allowed in self.allowed_paths:
                try:
                    resolved.relative_to(allowed)
                    return True, "OK"
                except ValueError:
                    continue
            
            return False, "Path outside allowed directories"
            
        except (ValueError, OSError, RuntimeError) as e:
            return False, f"Path resolution error: {str(e)}"
    
    def resolve_safe_path(self, path: str) -> Optional[Path]:
        """Resolve path only if it's safe"""
        is_safe, reason = self.is_safe_path(path)
        if not is_safe:
            logger.warning(f"Unsafe path rejected: {path} - {reason}")
            return None
        
        try:
            return Path(path).resolve()
        except Exception:
            return None


class CommandSandbox:
    """Sandbox for shell command execution"""
    
    # Allowed commands (whitelist approach)
    ALLOWED_COMMANDS: Set[str] = {
        'ls', 'dir', 'echo', 'cat', 'type', 'head', 'tail',
        'find', 'grep', 'wc', 'pwd', 'cd', 'whoami', 'date',
        'time', 'git', 'python', 'python3', 'node', 'npm',
        'mkdir', 'touch', 'cp', 'copy', 'mv', 'move', 'rm', 'del',
        'clear', 'cls', 'which', 'where'
    }
    
    # Commands that require explicit approval
    RESTRICTED_COMMANDS: Set[str] = {
        'rm', 'del', 'rmdir', 'rd', 'format', 'mkfs',
        'dd', 'fdisk', 'mount', 'umount'
    }
    
    # Dangerous characters/patterns
    DANGEROUS_PATTERNS = [
        r'[;|&`$]',          # Shell metacharacters
        r'\$\(',             # Command substitution
        r'\$\{[^}]*\}',      # Variable expansion
        r'>+',                # Output redirection
        r'<+',                # Input redirection
        r'2>',                # Stderr redirection
        r'\*\*',              # Glob expansion
        r'\?\?',              # Wildcards
        r'curl.*\|',          # Pipe to shell
        r'wget.*\|',
        r'fetch.*\|',
        r'\|\s*\w+',          # Pipe to command
        r'&&',                # AND chaining
        r'\|\|',              # OR chaining
    ]
    
    # Blocked substrings (case-insensitive)
    BLOCKED_SUBSTRINGS = [
        '/etc/passwd', '/etc/shadow', 'id_rsa', 'id_dsa',
        '.ssh/', '.gnupg/', 'credentials', 'api_key', 'apikey',
        'secret', 'password', 'token', 'private_key',
    ]
    
    def __init__(self, working_dir: Optional[str] = None):
        self.working_dir = working_dir or os.getcwd()
        self.dangerous_patterns = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
        self.command_history: List[Dict[str, Any]] = []
        self.max_history = 1000
    
    def validate_command(self, command: str) -> SafetyCheck:
        """Validate a shell command for safety"""
        if not command or not isinstance(command, str):
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.CRITICAL,
                reason="Command must be a non-empty string"
            )
        
        # Length check
        if len(command) > 8192:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.CRITICAL,
                reason="Command too long"
            )
        
        # Normalize
        command = command.strip()
        
        # Check for dangerous patterns
        for pattern in self.dangerous_patterns:
            if pattern.search(command):
                return SafetyCheck(
                    approved=False,
                    risk_level=RiskLevel.CRITICAL,
                    reason="Command contains dangerous shell metacharacters"
                )
        
        # Check for blocked substrings
        lower_cmd = command.lower()
        for blocked in self.BLOCKED_SUBSTRINGS:
            if blocked in lower_cmd:
                return SafetyCheck(
                    approved=False,
                    risk_level=RiskLevel.CRITICAL,
                    reason="Command references sensitive files"
                )
        
        # Parse command
        import shlex
        try:
            parts = shlex.split(command)
        except ValueError as e:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.CRITICAL,
                reason=f"Command parsing error: {e}"
            )
        
        if not parts:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.CRITICAL,
                reason="Empty command"
            )
        
        base_cmd = parts[0].lower()
        
        # Check if command is in allowed list
        if base_cmd not in self.ALLOWED_COMMANDS:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.HIGH,
                reason=f"Command '{base_cmd}' not in allowed list",
                requires_approval=True,
                sanitized_command=command
            )
        
        # Check if command is restricted
        if base_cmd in self.RESTRICTED_COMMANDS:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.HIGH,
                reason=f"Command '{base_cmd}' requires explicit approval",
                requires_approval=True,
                sanitized_command=command
            )
        
        # Generate operation hash for tracking
        op_hash = hashlib.sha256(f"{datetime.now().isoformat()}:{command}".encode()).hexdigest()[:16]
        
        return SafetyCheck(
            approved=True,
            risk_level=RiskLevel.LOW,
            reason="Command passed safety checks",
            sanitized_command=command,
            requires_approval=False,
            operation_hash=op_hash
        )
    
    async def execute(self, command: str, timeout: int = 30, 
                     working_dir: Optional[str] = None) -> Tuple[bool, str, str]:
        """Execute command in sandbox"""
        import shlex
        
        # Validate first
        check = self.validate_command(command)
        if not check.approved:
            return False, "", f"Command rejected: {check.reason}"
        
        cmd_parts = shlex.split(check.sanitized_command or command)
        cwd = working_dir or self.working_dir
        
        # Ensure working directory is safe
        try:
            cwd_path = Path(cwd).resolve()
            allowed_base = Path(self.working_dir).resolve()
            cwd_path.relative_to(allowed_base)
        except (ValueError, RuntimeError):
            return False, "", "Invalid working directory"
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(cwd_path),
                limit=1024 * 1024  # 1MB output limit
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
            
            # Log execution
            self._log_execution(command, process.returncode == 0)
            
            return (
                process.returncode == 0,
                stdout.decode('utf-8', errors='replace')[:100000],  # Limit output
                stderr.decode('utf-8', errors='replace')[:10000]
            )
            
        except asyncio.TimeoutError:
            try:
                process.kill()
            except:
                pass
            return False, "", f"Command timed out after {timeout} seconds"
        except Exception as e:
            return False, "", str(e)
    
    def _log_execution(self, command: str, success: bool):
        """Log command execution"""
        self.command_history.append({
            'command': command[:200],
            'timestamp': datetime.now().isoformat(),
            'success': success
        })
        # Trim history
        if len(self.command_history) > self.max_history:
            self.command_history = self.command_history[-self.max_history:]


class FileSandbox:
    """Sandbox for file operations"""
    
    def __init__(self, config: SandboxConfig):
        self.config = config
        self.path_protector = PathTraversalProtector([str(p) for p in config.allowed_paths])
        self.operation_log: List[Dict[str, Any]] = []
    
    async def read_file(self, path: str, max_size: Optional[int] = None) -> Tuple[bool, str]:
        """Read file contents safely"""
        max_size = max_size or self.config.max_file_size
        
        # Validate path
        safe_path = self.path_protector.resolve_safe_path(path)
        if not safe_path:
            return False, "Path not allowed"
        
        try:
            # Check file size
            stat = safe_path.stat()
            if stat.st_size > max_size:
                return False, f"File too large (max {max_size} bytes)"
            
            # Read file
            async with aiofiles.open(safe_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = await f.read(max_size + 1)
                
            if len(content) > max_size:
                content = content[:max_size]
            
            self._log_operation('read', str(safe_path), True)
            return True, content
            
        except Exception as e:
            self._log_operation('read', path, False)
            return False, str(e)
    
    async def write_file(self, path: str, content: str) -> Tuple[bool, str]:
        """Write file contents safely"""
        # Validate path
        safe_path = self.path_protector.resolve_safe_path(path)
        if not safe_path:
            return False, "Path not allowed"
        
        # Check content size
        if len(content.encode('utf-8')) > self.config.max_file_size:
            return False, f"Content too large (max {self.config.max_file_size} bytes)"
        
        try:
            # Ensure parent directory exists
            safe_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write file
            async with aiofiles.open(safe_path, 'w', encoding='utf-8') as f:
                await f.write(content)
            
            self._log_operation('write', str(safe_path), True)
            return True, f"Written {len(content)} bytes"
            
        except Exception as e:
            self._log_operation('write', path, False)
            return False, str(e)
    
    async def list_directory(self, path: str = ".") -> Tuple[bool, List[Dict]]:
        """List directory contents safely"""
        safe_path = self.path_protector.resolve_safe_path(path)
        if not safe_path:
            return False, []
        
        try:
            items = []
            for item in safe_path.iterdir():
                try:
                    stat = item.stat()
                    items.append({
                        "name": item.name,
                        "type": "dir" if item.is_dir() else "file",
                        "size": stat.st_size if item.is_file() else 0,
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
                    })
                except (OSError, PermissionError):
                    continue
                
                if len(items) >= 1000:
                    break
            
            self._log_operation('list', str(safe_path), True)
            return True, items
            
        except Exception as e:
            self._log_operation('list', path, False)
            return False, []
    
    def _log_operation(self, operation: str, path: str, success: bool):
        """Log file operation"""
        self.operation_log.append({
            'operation': operation,
            'path': path[:200],
            'timestamp': datetime.now().isoformat(),
            'success': success
        })


class SafetyLayer:
    """Main safety layer coordinating all sandboxes"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Initialize sandbox config
        sandbox_paths = config.get('sandbox_paths', [os.getcwd()])
        self.sandbox_config = SandboxConfig(
            allowed_paths=[Path(p) for p in sandbox_paths],
            max_file_size=config.get('max_file_size', 10 * 1024 * 1024),
            command_timeout=config.get('command_timeout', 30),
            auto_approve_shell=config.get('auto_approve_shell', False),
            auto_approve_read=config.get('auto_approve_read', True),
            auto_approve_write=config.get('auto_approve_write', False)
        )
        
        # Initialize sandboxes
        self.file_sandbox = FileSandbox(self.sandbox_config)
        self.command_sandbox = CommandSandbox(os.getcwd())
        
        # Approval tracking
        self.approved_hashes: Set[str] = set()
        self.approval_ttl = 3600  # 1 hour
        self.approval_timestamps: Dict[str, datetime] = {}
    
    async def check_shell_command(self, command: str, session_id: str) -> SafetyCheck:
        """Check shell command safety"""
        check = self.command_sandbox.validate_command(command)
        
        # Check if already approved
        cmd_hash = hashlib.sha256(f"{session_id}:{command}".encode()).hexdigest()[:16]
        
        if cmd_hash in self.approved_hashes:
            # Check TTL
            if cmd_hash in self.approval_timestamps:
                age = (datetime.now() - self.approval_timestamps[cmd_hash]).total_seconds()
                if age < self.approval_ttl:
                    return SafetyCheck(
                        approved=True,
                        risk_level=check.risk_level,
                        reason="Previously approved",
                        sanitized_command=check.sanitized_command,
                        requires_approval=False,
                        operation_hash=cmd_hash
                    )
                else:
                    # Expired
                    self.approved_hashes.discard(cmd_hash)
                    del self.approval_timestamps[cmd_hash]
        
        return SafetyCheck(
            approved=check.approved and not check.requires_approval,
            risk_level=check.risk_level,
            reason=check.reason,
            sanitized_command=check.sanitized_command,
            requires_approval=check.requires_approval,
            operation_hash=cmd_hash
        )
    
    async def check_file_operation(self, operation: str, path: str,
                                   content: Optional[str] = None) -> SafetyCheck:
        """Check file operation safety"""
        # Validate path
        is_safe, reason = self.file_sandbox.path_protector.is_safe_path(path)
        
        if not is_safe:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.CRITICAL,
                reason=reason
            )
        
        # Determine risk level and approval requirement
        if operation == 'read':
            risk = RiskLevel.SAFE
            requires = not self.sandbox_config.auto_approve_read
        elif operation == 'write':
            risk = RiskLevel.MEDIUM
            requires = not self.sandbox_config.auto_approve_write
            
            # Check content size
            if content and len(content.encode('utf-8')) > self.sandbox_config.max_file_size:
                return SafetyCheck(
                    approved=False,
                    risk_level=RiskLevel.HIGH,
                    reason=f"Content exceeds max size ({self.sandbox_config.max_file_size} bytes)"
                )
        elif operation == 'delete':
            risk = RiskLevel.HIGH
            requires = True
        else:
            risk = RiskLevel.LOW
            requires = True
        
        return SafetyCheck(
            approved=not requires,
            risk_level=risk,
            reason=f"File {operation} operation",
            requires_approval=requires
        )
    
    async def approve_operation(self, operation_hash: str):
        """Cache approval for operation"""
        self.approved_hashes.add(operation_hash)
        self.approval_timestamps[operation_hash] = datetime.now()
    
    async def revoke_approval(self, operation_hash: str):
        """Remove cached approval"""
        self.approved_hashes.discard(operation_hash)
        self.approval_timestamps.pop(operation_hash, None)
    
    async def execute_sandboxed_shell(self, command: str,
                                     working_dir: Optional[str] = None,
                                     timeout: int = 30) -> Tuple[bool, str, str]:
        """Execute shell command in sandbox"""
        return await self.command_sandbox.execute(command, timeout, working_dir)
    
    async def read_file(self, path: str) -> Tuple[bool, str]:
        """Read file through sandbox"""
        return await self.file_sandbox.read_file(path)
    
    async def write_file(self, path: str, content: str) -> Tuple[bool, str]:
        """Write file through sandbox"""
        return await self.file_sandbox.write_file(path, content)
    
    async def list_directory(self, path: str = ".") -> Tuple[bool, List[Dict]]:
        """List directory through sandbox"""
        return await self.file_sandbox.list_directory(path)
    
    def cleanup_expired_approvals(self):
        """Remove expired approvals"""
        now = datetime.now()
        expired = [
            h for h, t in self.approval_timestamps.items()
            if (now - t).total_seconds() > self.approval_ttl
        ]
        for h in expired:
            self.approved_hashes.discard(h)
            del self.approval_timestamps[h]


# Risk assessment helpers
def assess_code_risk(code: str) -> RiskLevel:
    """Assess risk level of generated code"""
    dangerous_imports = ['os.system', 'subprocess.call', 'eval', 'exec', '__import__',
                        'compile', 'open(os', 'socket.socket']
    dangerous_calls = ['open(', 'socket.', 'requests.post', 'urllib', 'http.client']
    network_ops = ['requests.', 'urllib', 'http.', 'ftp.', 'socket.']
    file_ops = ['open(', 'file(', 'os.remove', 'os.rmdir', 'shutil.rmtree']
    
    code_lower = code.lower()
    
    risk_score = 0
    
    # Check for dangerous imports
    if any(imp in code_lower for imp in dangerous_imports):
        risk_score += 3
    
    # Check for dangerous calls
    if any(call in code_lower for call in dangerous_calls):
        risk_score += 2
    
    # Check for network operations
    if any(op in code_lower for op in network_ops):
        risk_score += 1
    
    # Check for file operations
    if any(op in code_lower for op in file_ops):
        risk_score += 1
    
    # Determine risk level
    if risk_score >= 5:
        return RiskLevel.CRITICAL
    elif risk_score >= 3:
        return RiskLevel.HIGH
    elif risk_score >= 1:
        return RiskLevel.MEDIUM
    else:
        return RiskLevel.LOW


def sanitize_filename(filename: str) -> str:
    """Sanitize a filename for safe usage"""
    # Remove path components
    filename = os.path.basename(filename)
    
    # Remove null bytes
    filename = filename.replace('\x00', '')
    
    # Remove dangerous characters
    dangerous = '<>:"/\\|?*'
    for char in dangerous:
        filename = filename.replace(char, '_')
    
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255 - len(ext)] + ext
    
    # Ensure not empty
    if not filename or filename.startswith('.'):
        filename = 'file_' + filename
    
    return filename
