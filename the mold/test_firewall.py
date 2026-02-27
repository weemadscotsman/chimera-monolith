#!/usr/bin/env python3
"""Test that the HTTP firewall blocks paid APIs"""
import sys
sys.path.insert(0, 'gateway')
from http_firewall import _is_blocked, BLOCKED_DOMAINS

print("="*60)
print("TESTING HTTP FIREWALL")
print("="*60)

print(f"\n[BLOCKED DOMAINS] {len(BLOCKED_DOMAINS)} domains:")
for d in BLOCKED_DOMAINS:
    print(f"  - {d}")

print("\n[TESTING] Connection blocking...")

# Test blocked domains
import socket
test_hosts = [
    ('api.anthropic.com', 443),
    ('openrouter.ai', 443),
    ('api.moonshot.cn', 443),
    ('localhost', 11434),  # Should be allowed
]

for host, port in test_hosts:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        sock.connect((host, port))
        print(f"  [!] {host} - CONNECTED (not blocked?)")
        sock.close()
    except ConnectionRefusedError as e:
        if "SPENDING BLOCKED" in str(e):
            print(f"  [OK] {host} - BLOCKED by firewall")
        else:
            print(f"  [!] {host} - Connection refused (not firewall)")
    except Exception as e:
        print(f"  [OK] {host} - Blocked ({type(e).__name__})")

print("\n" + "="*60)
print("FIREWALL TEST COMPLETE")
print("="*60)
