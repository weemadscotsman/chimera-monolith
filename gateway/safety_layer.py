"""
Safety Layer - Command Sanitization & Permission System
Safer than OpenClaw through explicit approvals and sandboxing
"""
import re
import os
import subprocess
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import aiofiles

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

class SafetyLayer:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.blocked_patterns = self._load_blocked_patterns()
        self.allowed_paths = [Path(p).resolve() for p in config.get('sandbox_paths', [])]
        self.approved_hashes = set()  # Cache of approved operations
        self.session_approvals = {}  # Temporary session-wide approvals

    def _load_blocked_patterns(self) -> List[re.Pattern]:
        """Load dangerous command patterns"""
        patterns = [
            # Destructive commands
            r"rm\s+-rf\s+/",
            r"rm\s+-rf\s+[/\\]",
            r"format\s+",
            r"mkfs\.",
            r">\s+/dev/[sh]da",
            r"dd\s+if=.*of=/dev/[sh]da",
            # Windows destructive
            r"rd\s+/s\s+/q\s+c:\\",
            r"del\s+/f\s+/s\s+/q\s+c:\\",
            r"format\s+[a-zA-Z]:",
            # Network exfiltration (basic check)
            r"curl\s+.*\s*\|\s*bash",
            r"wget\s+.*\s*\|\s*bash",
            # Sensitive file access
            r"cat\s+.*[/\\]\.ssh[/\\]id_[^.]+",
            r"type\s+.*[/\\]\.ssh[/\\]id_[^.]+",
        ]

        # Add user-defined blocked commands from config
        user_blocked = self.config.get('blocked_commands', [])
        for cmd in user_blocked:
            patterns.append(re.escape(cmd))

        return [re.compile(p, re.IGNORECASE) for p in patterns]

    async def check_shell_command(self, command: str, session_id: str) -> SafetyCheck:
        """Analyze shell command for safety"""
        # Check against blocked patterns
        for pattern in self.blocked_patterns:
            if pattern.search(command):
                return SafetyCheck(
                    approved=False,
                    risk_level=RiskLevel.CRITICAL,
                    reason=f"Blocked pattern matched: dangerous operation detected",
                    requires_approval=False
                )

        # Parse command components
        cmd_parts = command.split()
        if not cmd_parts:
            return SafetyCheck(approved=False, risk_level=RiskLevel.SAFE, reason="Empty command")

        base_cmd = cmd_parts[0].lower()

        # Check allowed commands whitelist
        allowed = self.config.get('auto_approve_shell', False)
        whitelist = self.config.get('extensions', {}).get('shell', {}).get('allowed_commands', [])

        if whitelist and base_cmd not in whitelist:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.MEDIUM,
                reason=f"Command '{base_cmd}' not in whitelist. Allowed: {', '.join(whitelist)}",
                requires_approval=True,
                sanitized_command=command
            )

        # Check for file operations outside sandbox
        if any(op in command for op in ['>', '>>', '<']):
            risk = RiskLevel.MEDIUM
            requires = not self.config.get('auto_approve_write', False)
        elif base_cmd in ['rm', 'del', 'rmdir', 'rd']:
            risk = RiskLevel.HIGH
            requires = True
        elif base_cmd in ['cp', 'copy', 'mv', 'move']:
            risk = RiskLevel.LOW
            requires = not self.config.get('auto_approve_write', False)
        else:
            risk = RiskLevel.SAFE
            requires = False

        # Generate command hash for approval caching
        cmd_hash = hashlib.sha256(f"{session_id}:{command}".encode()).hexdigest()[:16]

        if cmd_hash in self.approved_hashes:
            return SafetyCheck(
                approved=True,
                risk_level=risk,
                reason="Previously approved in this session",
                sanitized_command=command,
                requires_approval=False
            )

        return SafetyCheck(
            approved=not requires,
            risk_level=risk,
            reason=f"Shell command requires verification (risk: {risk.value})",
            sanitized_command=command,
            requires_approval=requires
        )

    async def check_file_operation(self, operation: str, path: str, 
                                  content: Optional[str] = None) -> SafetyCheck:
        """Check file read/write operations"""
        target_path = Path(path).resolve()

        # Check if path is within allowed sandbox
        in_sandbox = any(target_path.is_relative_to(sandbox) for sandbox in self.allowed_paths)

        if not in_sandbox:
            return SafetyCheck(
                approved=False,
                risk_level=RiskLevel.HIGH,
                reason=f"Path '{path}' outside sandbox. Allowed: {self.allowed_paths}",
                requires_approval=True
            )

        # Check file size for writes
        if content and operation == 'write':
            max_size = self.config.get('max_file_size', 10*1024*1024)  # 10MB default
            if len(content.encode('utf-8')) > max_size:
                return SafetyCheck(
                    approved=False,
                    risk_level=RiskLevel.HIGH,
                    reason=f"Content exceeds max file size ({max_size} bytes)",
                    requires_approval=False
                )

        # Determine risk level
        if operation == 'read':
            risk = RiskLevel.SAFE
            requires = not self.config.get('auto_approve_read', True)
        elif operation == 'write':
            risk = RiskLevel.MEDIUM if in_sandbox else RiskLevel.HIGH
            requires = not self.config.get('auto_approve_write', False)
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

    async def revoke_approval(self, operation_hash: str):
        """Remove cached approval"""
        self.approved_hashes.discard(operation_hash)

    def sanitize_path(self, path: str) -> str:
        """Sanitize and normalize file path"""
        # Remove null bytes
        path = path.replace('\x00', '')
        # Normalize path traversal
        return str(Path(path).resolve())

    async def execute_sandboxed_shell(self, command: str, 
                                     working_dir: Optional[str] = None,
                                     timeout: int = 30) -> Tuple[bool, str, str]:
        """Execute shell command with safety restrictions"""
        try:
            # Set working directory
            cwd = working_dir or str(self.allowed_paths[0]) if self.allowed_paths else None

            # Execute with timeout
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                limit=1024*1024  # 1MB output limit
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(), 
                timeout=timeout
            )

            success = process.returncode == 0
            return success, stdout.decode('utf-8', errors='replace'), stderr.decode('utf-8', errors='replace')

        except asyncio.TimeoutError:
            process.kill()
            return False, "", f"Command timed out after {timeout} seconds"
        except Exception as e:
            return False, "", str(e)

# Risk assessment helpers
def assess_code_risk(code: str) -> RiskLevel:
    """Assess risk level of generated code"""
    dangerous imports = ['os.system', 'subprocess.call', 'eval', 'exec', '__import__']
    dangerous_calls = ['open(', 'socket.', 'requests.post', 'urllib']

    code_lower = code.lower()

    # Check for dangerous patterns
    has_imports = any(imp in code_lower for imp in dangerous_imports)
    has_calls = any(call in code_lower for call in dangerous_calls)

    if has_imports and has_calls:
        return RiskLevel.HIGH
    elif has_imports or has_calls:
        return RiskLevel.MEDIUM
    else:
        return RiskLevel.LOW
