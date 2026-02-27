"""
Advanced Safety Layer with Risk Assessment
"""
import re
import os
from pathlib import Path
from typing import Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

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

class SafetyLayer:
    """Comprehensive safety checks for all operations"""
    
    # Dangerous patterns that are always blocked
    BLOCKED_PATTERNS = [
        r"rm\s+-rf\s+/",
        r"rm\s+-rf\s+[/\\]",
        r"format\s+",
        r"mkfs\.",
        r">\s*/dev/[sh]da",
        r"dd\s+if=.*of=/dev/[sh]da",
        r"rd\s+/s\s+/q\s+c:\\\\",
        r"del\s+/f\s+/s\s+/q\s+c:\\\\",
        r"format\s+[a-zA-Z]:",
        r"curl\s+.*\s*\|\s*bash",
        r"wget\s+.*\s*\|\s*bash",
        r"eval\s*\(",
        r"exec\s*\(",
        r"__import__\s*\(",
        r"os\.system",
        r"subprocess\.call",
        r"subprocess\.Popen",
    ]
    
    # Allowed shell commands
    ALLOWED_COMMANDS = {
        'dir', 'ls', 'echo', 'cat', 'type', 'head', 'tail', 'find', 'grep',
        'wc', 'pwd', 'cd', 'whoami', 'date', 'time', 'python', 'python3',
        'pip', 'pip3', 'node', 'npm', 'git', 'curl', 'wget', 'code',
        'nvim', 'vim', 'mkdir', 'touch', 'cp', 'copy', 'mv', 'move',
        'rm', 'del', 'rmdir', 'rd', 'tar', 'zip', 'unzip', 'rg', 'fd'
    }
    
    # Blocked file patterns
    BLOCKED_FILES = [
        r'.*\.ssh/id_[^/]+$',  # SSH keys
        r'.*\.aws/credentials$',  # AWS credentials
        r'.*\.env$',  # Environment files
        r'.*password.*',  # Password files
        r'.*secret.*',  # Secret files
        r'.*token.*',  # Token files
    ]
    
    def __init__(self):
        self.blocked_patterns = [re.compile(p, re.IGNORECASE) for p in self.BLOCKED_PATTERNS]
        self.blocked_files = [re.compile(p, re.IGNORECASE) for p in self.BLOCKED_FILES]
        self.allowed_paths = self._get_allowed_paths()
    
    def _get_allowed_paths(self) -> list:
        """Get allowed file system paths"""
        paths = []
        
        # Current working directory
        paths.append(Path('.').resolve())
        
        # User home
        home = Path.home()
        if home.exists():
            paths.append(home)
        
        # Full PC access if enabled
        if os.getenv('FULL_PC_ACCESS', 'false').lower() == 'true':
            for drive in ['C:/', 'D:/', 'E:/']:
                p = Path(drive)
                if p.exists():
                    paths.append(p)
        
        return paths
    
    async def check_file_access(self, path: str, operation: str = 'read') -> Tuple[bool, str]:
        """Check if file operation is safe"""
        try:
            resolved = Path(path).resolve()
            
            # Check blocked file patterns
            path_str = str(resolved)
            for pattern in self.blocked_files:
                if pattern.match(path_str):
                    return False, f"Access to {path} is blocked for security"
            
            # Check if within allowed paths
            in_allowed = any(
                resolved.is_relative_to(allowed) or resolved == allowed
                for allowed in self.allowed_paths
            )
            
            if not in_allowed:
                return False, f"Path {path} is outside allowed directories"
            
            # Additional checks for write operations
            if operation == 'write':
                parent = resolved.parent
                parent_allowed = any(
                    parent.is_relative_to(allowed) or parent == allowed
                    for allowed in self.allowed_paths
                )
                if not parent_allowed:
                    return False, f"Cannot write to {path}: parent directory not allowed"
            
            return True, "OK"
            
        except Exception as e:
            return False, f"Path validation error: {e}"
    
    async def check_shell_command(self, command: str) -> SafetyCheck:
        """Analyze shell command for safety"""
        if not command or not isinstance(command, str):
            return SafetyCheck(False, RiskLevel.CRITICAL, "Empty or invalid command")
        
        # Check against blocked patterns
        for pattern in self.blocked_patterns:
            if pattern.search(command):
                return SafetyCheck(
                    False, RiskLevel.CRITICAL,
                    f"Command contains dangerous pattern: {pattern.pattern}"
                )
        
        # Check for command chaining
        dangerous_chars = [';', '&', '|', '`', '$(']
        for char in dangerous_chars:
            if char in command:
                return SafetyCheck(
                    False, RiskLevel.HIGH,
                    f"Command contains dangerous character: {char}"
                )
        
        # Extract base command
        parts = command.split()
        if not parts:
            return SafetyCheck(False, RiskLevel.CRITICAL, "Empty command")
        
        base_cmd = parts[0].lower()
        
        # Check if in allowed list
        if base_cmd not in self.ALLOWED_COMMANDS:
            return SafetyCheck(
                False, RiskLevel.MEDIUM,
                f"Command '{base_cmd}' not in allowed list",
                sanitized_command=command
            )
        
        # Assess risk level
        high_risk = ['rm', 'del', 'rmdir', 'rd', 'format']
        medium_risk = ['cp', 'copy', 'mv', 'move', 'curl', 'wget']
        
        if base_cmd in high_risk:
            risk = RiskLevel.HIGH
        elif base_cmd in medium_risk:
            risk = RiskLevel.MEDIUM
        else:
            risk = RiskLevel.LOW
        
        return SafetyCheck(True, risk, "Command approved", sanitized_command=command)
    
    async def check_code_execution(self, code: str, language: str = 'python') -> SafetyCheck:
        """Check if code is safe to execute"""
        dangerous_imports = [
            'os.system', 'subprocess.call', 'subprocess.Popen',
            'eval', 'exec', 'compile', '__import__',
            'importlib', 'imp', 'marshal', 'pickle'
        ]
        
        dangerous_builtins = [
            'open', 'input', 'raw_input', 'reload'
        ]
        
        code_lower = code.lower()
        
        for imp in dangerous_imports:
            if imp in code_lower:
                return SafetyCheck(
                    False, RiskLevel.CRITICAL,
                    f"Code contains dangerous import: {imp}"
                )
        
        # Check for file operations
        file_ops = ['open(', 'file(', 'read(', 'write(']
        has_file_ops = any(op in code for op in file_ops)
        
        # Check for network operations
        network_ops = ['socket', 'urllib', 'http.client', 'requests']
        has_network = any(op in code_lower for op in network_ops)
        
        if has_file_ops and has_network:
            return SafetyCheck(
                False, RiskLevel.CRITICAL,
                "Code has both file and network operations - potential exfiltration risk"
            )
        elif has_file_ops or has_network:
            return SafetyCheck(
                True, RiskLevel.MEDIUM,
                "Code has file/network operations - use with caution"
            )
        
        return SafetyCheck(True, RiskLevel.LOW, "Code appears safe")
