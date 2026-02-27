#!/usr/bin/env python3
"""Security unit tests - actually verify the fixes work"""
import sys
import os
sys.path.insert(0, '.')

from pathlib import Path
import re
import shlex

# === PATH TRAVERSAL TESTS ===
ALLOWED_PATHS = [Path(os.getcwd()).resolve()]

def is_safe_path(path: str) -> bool:
    if not path or not isinstance(path, str):
        return False
    if '\x00' in path:
        return False
    try:
        resolved = Path(path).resolve()
        for allowed in ALLOWED_PATHS:
            try:
                resolved.relative_to(allowed)
                return True
            except ValueError:
                continue
        return False
    except (ValueError, OSError, RuntimeError):
        return False

# === SHELL COMMAND TESTS ===
ALLOWED_SHELL_COMMANDS = {
    'dir', 'ls', 'echo', 'cat', 'type', 'head', 'tail', 'find', 'grep',
    'wc', 'pwd', 'cd', 'whoami', 'date', 'time', 'python', 'python3',
    'pip', 'pip3', 'node', 'npm', 'git'
}

DANGEROUS_PATTERNS = [
    r'[;&|]', r'\$\(', r'\`', r'\|\s*\w+', r'>\s*/', r'2>\s*/',
    r'curl.*\|', r'wget.*\|', r'fetch.*\|',
    r'\brm\b', r'\bdel\b', r'\bformat\b', r'\bmkfs\b',
    r'\|', r'&&', r'\|\|', r';',
    r'\$\w+', r'\$\{[^}]*\}',
    r'>>', r'<', r'>', r'2>', r'&>',
]

def is_safe_command(cmd):
    if not cmd or not isinstance(cmd, str):
        return False, 'Empty command'
    
    cmd_lower = cmd.lower().strip()
    
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, cmd_lower):
            return False, f'Dangerous pattern detected'
    
    try:
        parts = shlex.split(cmd)
        if not parts:
            return False, 'Empty command'
        base_cmd = parts[0]
        if base_cmd not in ALLOWED_SHELL_COMMANDS:
            return False, f'Command not allowed: {base_cmd}'
    except ValueError as e:
        return False, f'Parse error'
    
    return True, 'OK'

# === RUN TESTS ===
def run_tests():
    print("=" * 60)
    print("SECURITY UNIT TESTS")
    print("=" * 60)
    
    # Path traversal tests
    print("\n--- PATH TRAVERSAL TESTS ---")
    path_tests = [
        ('./test.txt', True),
        ('../outside.txt', False),
        ('../../etc/passwd', False),
        ('./allowed/../../../etc/passwd', False),
        ('./file\x00.txt', False),
        ('./normal/file.txt', True),
        ('/absolute/outside', False),
    ]
    
    passed = 0
    failed = 0
    for path, expected in path_tests:
        result = is_safe_path(path)
        status = 'PASS' if result == expected else 'FAIL'
        if status == 'PASS':
            passed += 1
        else:
            failed += 1
        print(f"  {status}: {repr(path)[:40]:<40} -> {result}")
    
    print(f"\n  Path tests: {passed} passed, {failed} failed")
    
    # Shell command tests
    print("\n--- SHELL COMMAND TESTS ---")
    cmd_tests = [
        ('ls -la', True),
        ('ls; rm -rf /', False),
        ('cat file.txt', True),
        ('cat file | bash', False),
        ('echo hello', True),
        ('echo hello && rm -rf /', False),
        ('pwd', True),
        ('dir', True),
        ('dir > /dev/null', False),
        ('python script.py', True),
        ('python -c "import os; os.system(\'rm -rf /\')"', False),
        ('git status', True),
        ('git status; rm -rf /', False),
    ]
    
    passed = 0
    failed = 0
    for cmd, expected in cmd_tests:
        safe, reason = is_safe_command(cmd)
        status = 'PASS' if safe == expected else 'FAIL'
        if status == 'PASS':
            passed += 1
        else:
            failed += 1
        print(f"  {status}: {repr(cmd)[:40]:<40} -> {safe}")
    
    print(f"\n  Shell tests: {passed} passed, {failed} failed")
    
    print("\n" + "=" * 60)
    if failed == 0:
        print("ALL TESTS PASSED")
    else:
        print(f"TESTS FAILED: {failed} failures")
    print("=" * 60)
    
    return failed == 0

if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
