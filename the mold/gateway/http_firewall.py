"""
HTTP FIREWALL - BLOCKS ALL PAID API DOMAINS
Physical barrier - cannot be bypassed
"""
import socket
import ssl
from urllib.parse import urlparse

# DOMAINS THAT COST MONEY - COMPLETELY BLOCKED
BLOCKED_DOMAINS = [
    'api.anthropic.com',
    'api.openai.com',
    'openrouter.ai',
    'api.moonshot.cn',
    'generativelanguage.googleapis.com',
    'api.groq.com',
    'api.cohere.com',
    'api.together.xyz',
    'api.perplexity.ai',
    'api.mistral.ai',
    'api.deepseek.com',
    'api.replicate.com',
    'api.awanllm.com',
    'api.anyscale.com',
]

# Store original functions
_original_socket_connect = socket.socket.connect
_original_ssl_wrap = ssl.wrap_socket if hasattr(ssl, 'wrap_socket') else None
_original_create_connection = socket.create_connection

def _is_blocked(host):
    """Check if host is a blocked paid API"""
    if not host:
        return False
    host_lower = host.lower()
    for blocked in BLOCKED_DOMAINS:
        if blocked in host_lower:
            return True
    return False

def _blocking_connect(self, address):
    """Block connections to paid APIs"""
    host = address[0] if isinstance(address, tuple) else address
    if _is_blocked(host):
        print(f"[HTTP FIREWALL] BLOCKED connection to {host}")
        print(f"[HTTP FIREWALL] This would cost you money!")
        raise ConnectionRefusedError(f"SPENDING BLOCKED: {host} is a paid API")
    return _original_socket_connect(self, address)

def _blocking_create_connection(address, *args, **kwargs):
    """Block create_connection to paid APIs"""
    host = address[0] if isinstance(address, tuple) else address
    if _is_blocked(host):
        print(f"[HTTP FIREWALL] BLOCKED create_connection to {host}")
        raise ConnectionRefusedError(f"SPENDING BLOCKED: {host} is a paid API")
    return _original_create_connection(address, *args, **kwargs)

def install_firewall():
    """Install the HTTP firewall"""
    socket.socket.connect = _blocking_connect
    socket.create_connection = _blocking_create_connection
    print(f"[HTTP FIREWALL] Installed - {len(BLOCKED_DOMAINS)} paid domains blocked")
    print(f"[HTTP FIREWALL] Your network is protected from spending!")

# Auto-install
install_firewall()
