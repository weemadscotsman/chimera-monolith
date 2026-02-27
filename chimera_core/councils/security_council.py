"""
CHIMERA SECURITY COUNCIL
========================
Nightly code review with 3 security agents:
- Code Auditor (vulnerabilities, bugs)
- Network Analyst (ports, services)
- Infrastructure Lead (deps, configs)
"""

import subprocess
import json
import os
from datetime import datetime
from typing import Dict, List
from pathlib import Path

from chimera_core.database import get_database


class SecurityCouncil:
    """Security Council for nightly code/security audits"""
    
    def __init__(self, code_paths: List[str] = None):
        self.code_paths = code_paths or ['.']
        self.db = get_database()
        
        self.agents = [
            {"name": "Code Auditor", "focus": "Vulnerabilities, bugs, code quality"},
            {"name": "Network Analyst", "focus": "Open ports, services, firewall"},
            {"name": "Infrastructure Lead", "focus": "Dependencies, configs, updates"}
        ]
        
        # Ensure logs dir exists
        self.logs_dir = Path("./chimera_data/logs")
        self.logs_dir.mkdir(parents=True, exist_ok=True)
    
    def nightly_review(self) -> Dict:
        """Run nightly security audit across all systems"""
        print(f"[SECURITY COUNCIL] Starting nightly review at {datetime.now()}")
        
        results = {
            "timestamp": datetime.now().isoformat(),
            "code_review": self._review_code(),
            "network_scan": self._scan_network(),
            "dependency_check": self._check_dependencies(),
            "ai_analysis": None,
            "severity": "LOW"
        }
        
        # Determine severity
        if results["code_review"] or results["dependency_check"]:
            results["severity"] = "MEDIUM"
        if any(r.get("severity") == "HIGH" for r in results["code_review"]):
            results["severity"] = "HIGH"
        
        # Save results
        self._save_results(results)
        
        print(f"[SECURITY COUNCIL] Review complete. Severity: {results['severity']}")
        
        return results
    
    def _review_code(self) -> List[Dict]:
        """Review code for security issues"""
        findings = []
        
        for path in self.code_paths:
            if not os.path.exists(path):
                continue
            
            # Run bandit for Python security (if available)
            try:
                result = subprocess.run(
                    ['bandit', '-r', path, '-f', 'json', '-ll'],
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                if result.returncode in [0, 1]:
                    try:
                        bandit_results = json.loads(result.stdout)
                        for issue in bandit_results.get('results', []):
                            findings.append({
                                "type": "bandit",
                                "severity": issue.get('issue_severity', 'LOW'),
                                "file": issue.get('filename', ''),
                                "line": issue.get('line_number', 0),
                                "issue": issue.get('issue_text', ''),
                                "code": issue.get('code', '')[:100]
                            })
                    except:
                        pass
            except (subprocess.TimeoutExpired, FileNotFoundError):
                # Bandit not installed or timed out
                pass
            
            # Check for secrets patterns (basic)
            findings.extend(self._check_for_secrets(path))
        
        return findings
    
    def _check_for_secrets(self, path: str) -> List[Dict]:
        """Check for potential secrets in code"""
        findings = []
        
        secret_patterns = [
            (r'api[_-]?key\s*[=:]\s*["\'][a-zA-Z0-9]{20,}["\']', 'API Key'),
            (r'password\s*[=:]\s*["\'][^"\']{8,}["\']', 'Password'),
            (r'secret\s*[=:]\s*["\'][a-zA-Z0-9]{16,}["\']', 'Secret'),
            (r'AKIA[0-9A-Z]{16}', 'AWS Access Key'),
            (r'ghp_[a-zA-Z0-9]{36}', 'GitHub Token'),
            (r'sk-[a-zA-Z0-9]{48}', 'OpenAI API Key'),
        ]
        
        try:
            for root, dirs, files in os.walk(path):
                # Skip common non-code dirs
                dirs[:] = [d for d in dirs if d not in ['.git', 'node_modules', 'venv', '__pycache__']]
                
                for file in files:
                    if file.endswith(('.py', '.js', '.ts', '.json', '.yaml', '.yml', '.env')):
                        filepath = os.path.join(root, file)
                        try:
                            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read()
                                lines = content.split('\n')
                                
                                for line_num, line in enumerate(lines, 1):
                                    for pattern, secret_type in secret_patterns:
                                        if re.search(pattern, line, re.IGNORECASE):
                                            findings.append({
                                                "type": "secret",
                                                "severity": "HIGH",
                                                "file": filepath,
                                                "line": line_num,
                                                "issue": f"Potential {secret_type} detected",
                                                "code": line[:100].strip()
                                            })
                        except:
                            pass
        except:
            pass
        
        return findings
    
    def _scan_network(self) -> List[str]:
        """Scan for open ports/services"""
        open_ports = []
        
        try:
            # Windows - netstat
            result = subprocess.run(
                ['netstat', '-an'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            lines = result.stdout.split('\n')
            for line in lines:
                if 'LISTENING' in line or 'ESTABLISHED' in line:
                    # Extract port
                    match = re.search(r':(\d+)\s', line)
                    if match:
                        port = match.group(1)
                        service = self._identify_service(port)
                        entry = f"Port {port} ({service})"
                        if entry not in open_ports:
                            open_ports.append(entry)
        except:
            pass
        
        return open_ports[:20]  # Limit results
    
    def _identify_service(self, port: str) -> str:
        """Identify common services by port"""
        services = {
            '22': 'SSH', '80': 'HTTP', '443': 'HTTPS',
            '3306': 'MySQL', '5432': 'PostgreSQL', '6379': 'Redis',
            '8080': 'HTTP-Alt', '3000': 'Dev Server', '5000': 'Flask',
            '7345': 'Chimera Gateway', '8081': 'Chimera Orchestrator',
            '9001': 'Chimera API', '8090': 'Globe Server'
        }
        return services.get(port, 'Unknown')
    
    def _check_dependencies(self) -> List[Dict]:
        """Check for outdated/vulnerable dependencies"""
        findings = []
        
        # Python - pip list outdated
        try:
            result = subprocess.run(
                ['pip', 'list', '--outdated', '--format=json'],
                capture_output=True,
                text=True,
                timeout=30
            )
            outdated = json.loads(result.stdout)
            for pkg in outdated[:10]:  # Top 10
                findings.append({
                    "type": "outdated_python",
                    "package": pkg['name'],
                    "current": pkg['version'],
                    "latest": pkg['latest_version'],
                    "severity": "LOW"
                })
        except:
            pass
        
        # Check requirements.txt for pinned versions
        req_file = Path("requirements.txt")
        if req_file.exists():
            try:
                with open(req_file) as f:
                    for line in f:
                        if '==' in line:
                            pkg, version = line.strip().split('==')
                            findings.append({
                                "type": "pinned_dependency",
                                "package": pkg,
                                "version": version,
                                "severity": "INFO",
                                "note": "Consider updating regularly"
                            })
            except:
                pass
        
        return findings
    
    def _save_results(self, results: Dict):
        """Save security review results"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = self.logs_dir / f"security_review_{timestamp}.json"
        
        with open(log_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        # Also log to database
        self.db.log(
            level="WARNING" if results["severity"] in ["HIGH", "CRITICAL"] else "INFO",
            component="security_council",
            message=f"Nightly review: {results['severity']} severity, {len(results['code_review'])} code issues, {len(results['dependency_check'])} dependency issues"
        )
    
    def get_latest_report(self) -> Dict:
        """Get most recent security report"""
        reports = sorted(self.logs_dir.glob("security_review_*.json"), reverse=True)
        if reports:
            with open(reports[0]) as f:
                return json.load(f)
        return {"error": "No reports found"}
    
    def format_for_telegram(self, results: Dict) -> str:
        """Format results for Telegram notification"""
        emoji = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🔴", "CRITICAL": "🚨"}
        sev = results.get("severity", "LOW")
        
        lines = [
            f"{emoji.get(sev, '⚪')} *SECURITY COUNCIL REPORT*",
            f"Severity: *{sev}*",
            "",
            f"📁 Code Issues: {len(results['code_review'])}",
            f"🌐 Open Ports: {len(results['network_scan'])}",
            f"📦 Dependencies: {len(results['dependency_check'])}",
        ]
        
        # Show high severity items
        high_items = [c for c in results['code_review'] if c.get('severity') == 'HIGH']
        if high_items:
            lines.extend(["", "*🔴 HIGH PRIORITY:*"])
            for item in high_items[:3]:
                lines.append(f"• {item['issue'][:50]}...")
        
        return "\n".join(lines)


import re

# Singleton
_security_council = None

def get_security_council(code_paths: List[str] = None) -> SecurityCouncil:
    """Get security council singleton"""
    global _security_council
    if _security_council is None:
        _security_council = SecurityCouncil(code_paths)
    return _security_council


if __name__ == "__main__":
    # Test run
    council = get_security_council(['.'])
    results = council.nightly_review()
    print(json.dumps(results, indent=2))
