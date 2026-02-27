#!/usr/bin/env python3
import sys
sys.path.insert(0, '.')

print('='*60)
print('SECURITY COUNCIL - LIVE EXECUTION PROOF')
print('='*60)
print()

from chimera_core.councils.security_council import get_security_council
sec = get_security_council(['.'])

print('Running security audit...')
print('  - Code review (bandit + secrets)')
print('  - Network scan (open ports)')
print('  - Dependency check')
print()

report = sec.nightly_review()

print('RESULTS:')
print(f'  Timestamp: {report["timestamp"][:19]}')
print(f'  Severity: {report["severity"]}')
print(f'  Code issues: {len(report["code_review"])}')
print(f'  Dependency issues: {len(report["dependency_check"])}')
print(f'  Open ports: {len(report["network_scan"])}')
print()

if report['network_scan']:
    print('OPEN PORTS DETECTED:')
    for port in report['network_scan'][:10]:
        print(f'  - {port}')

print()
print('Report saved to: chimera_data/logs/')
print('='*60)
