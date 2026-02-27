#!/usr/bin/env python3
"""
CHIMERA MONOLITH - Unified Launcher
One command to rule them all.

Usage:
    python chimera.py --start all          # Start everything
    python chimera.py --start gateway      # Start gateway only
    python chimera.py --start ui --port 8080  # Start UI on port 8080
    python chimera.py --install            # Install dependencies
    python chimera.py --status             # Check system status
"""

import os
import sys
import json
import time
import signal
import socket
import argparse
import subprocess
import webbrowser
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

# Process tracking
processes: Dict[str, subprocess.Popen] = {}

# Configuration
CHIMERA_VERSION = "1.0.0"
DEFAULT_PORTS = {
    'gateway': 7345,
    'ui': 8080,
    'orchestrator': 8081,
    'evil_lair': 9999,
}

# ASCII Art Banner
BANNER = r"""
+==============================================================+
|                                                              |
|     CHIMERA                                                  |
|                                                              |
|              THE MONOLITH v{version}                         |
|                                                              |
|              "One UI to rule them all"                       |
|                                                              |
+==============================================================+
""".format(version=CHIMERA_VERSION)

NO_REFUNDS = """
+==============================================================+
|                                                              |
|                     NO REFUNDS.                              |
|                                                              |
|            "Either outcome is acceptable."                   |
|                                                              |
+==============================================================+
"""


def print_banner():
    """Print the Chimera banner"""
    try:
        print(BANNER)
    except UnicodeEncodeError:
        print("\n" + "="*60)
        print("  CHIMERA MONOLITH v" + CHIMERA_VERSION)
        print("  One UI to rule them all")
        print("="*60 + "\n")


def is_port_in_use(port: int) -> bool:
    """Check if a port is in use"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0


def find_free_port(start_port: int) -> int:
    """Find a free port starting from start_port"""
    port = start_port
    while is_port_in_use(port) and port < start_port + 100:
        port += 1
    return port


def start_gateway(port: int = None) -> subprocess.Popen:
    """Start the MoltBot Gateway"""
    if port is None:
        port = DEFAULT_PORTS['gateway']
    
    if is_port_in_use(port):
        print(f"⚠️  Gateway port {port} already in use. Gateway may already be running.")
        return None
    
    print(f"[START] Starting Gateway on port {port}...")
    
    env = os.environ.copy()
    env['MOLTBOT_PORT'] = str(port)
    
    proc = subprocess.Popen(
        [sys.executable, 'main_secured.py', 'gateway'],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['gateway'] = proc
    
    # Wait a moment for startup
    time.sleep(2)
    
    if is_port_in_use(port):
        print(f"[OK] Gateway running on http://localhost:{port}")
        return proc
    else:
        print("[ERR] Gateway failed to start")
        return None


def start_orchestrator(port: int = None) -> subprocess.Popen:
    """Start the Lair Orchestrator"""
    if port is None:
        port = DEFAULT_PORTS['orchestrator']
    
    if is_port_in_use(port):
        print(f"[WARN] Orchestrator port {port} already in use.")
        return None
    
    print(f"[START] Lair Orchestrator on port {port}...")
    
    proc = subprocess.Popen(
        [sys.executable, 'lair_orchestrator.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['orchestrator'] = proc
    time.sleep(1)
    
    print(f"[OK] Orchestrator running on http://localhost:{port}")
    return proc


def start_evil_lair(port: int = None) -> subprocess.Popen:
    """Start the Evil Lair Server"""
    if port is None:
        port = DEFAULT_PORTS['evil_lair']
    
    if is_port_in_use(port):
        print(f"[WARN] Evil Lair port {port} already in use.")
        return None
    
    print(f"[START] Evil Lair on port {port}...")
    
    proc = subprocess.Popen(
        [sys.executable, 'evil_server.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['evil_lair'] = proc
    time.sleep(1)
    
    print(f"[OK] Evil Lair running on http://localhost:{port}")
    return proc


def start_ui(port: int = None, open_browser: bool = True) -> subprocess.Popen:
    """Start the Chimera UI Server - NOW AS SUBPROCESS"""
    if port is None:
        port = DEFAULT_PORTS['ui']
    
    # Find free port if needed
    if is_port_in_use(port):
        new_port = find_free_port(port + 1)
        print(f"[WARN] Port {port} in use, using port {new_port}")
        port = new_port
    
    print(f"[START] Chimera UI on port {port}...")
    
    # Create a simple server script
    server_script = f'''
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler

class ChimeraHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    
    def do_GET(self):
        if self.path == '/':
            self.path = '/chimera_ui.html'
        return SimpleHTTPRequestHandler.do_GET(self)

server = HTTPServer(('localhost', {port}), ChimeraHandler)
print(f"UI server ready on port {port}")
server.serve_forever()
'''
    
    # Start as subprocess (not thread!)
    proc = subprocess.Popen(
        [sys.executable, '-c', server_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True  # Allow clean shutdown
    )
    
    processes['ui'] = proc
    time.sleep(1)
    
    url = f"http://localhost:{port}"
    print(f"[OK] Chimera UI running on {url} (PID: {proc.pid})")
    
    if open_browser:
        print("[OPEN] Opening browser...")
        webbrowser.open(url)
    
    return proc


def start_propaganda_engine(port: int = 5001) -> subprocess.Popen:
    """Start the Propaganda Engine"""
    if is_port_in_use(port):
        print(f"[WARN] Propaganda port {port} already in use.")
        return None
    
    print(f"[START] Propaganda Engine on port {port}...")
    
    proc = subprocess.Popen(
        [sys.executable, 'propaganda.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['propaganda'] = proc
    time.sleep(1)
    
    print(f"[OK] Propaganda Engine running on http://localhost:{port}")
    return proc


def start_cognitive_bridge(port: int = 5002) -> subprocess.Popen:
    """Start the Cognitive Bridge"""
    if is_port_in_use(port):
        print(f"[WARN] Cognitive Bridge port {port} already in use.")
        return None
    
    print(f"[START] Cognitive Bridge on port {port}...")
    
    proc = subprocess.Popen(
        [sys.executable, 'cognitive_bridge.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['cognitive'] = proc
    time.sleep(1)
    
    print(f"[OK] Cognitive Bridge running on http://localhost:{port}")
    return proc


def start_economic_ui(port: int = 5003) -> subprocess.Popen:
    """Start the Economic Dashboard"""
    if is_port_in_use(port):
        print(f"[WARN] Economic UI port {port} already in use.")
        return None
    
    print(f"[START] Economic Dashboard on port {port}...")
    
    proc = subprocess.Popen(
        [sys.executable, 'economic_ui.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    processes['economic'] = proc
    time.sleep(1)
    
    print(f"[OK] Economic Dashboard running on http://localhost:{port}")
    return proc


def start_all(args):
    """Start all Chimera systems"""
    print("\n[BOOT] STARTING CHIMERA MONOLITH - ALL SYSTEMS\n")
    
    # Start in order of dependencies
    start_gateway(args.gateway_port)
    start_orchestrator(args.orchestrator_port)
    start_evil_lair(args.evil_port)
    start_cognitive_bridge()
    start_economic_ui()
    start_propaganda_engine()
    start_ui(args.ui_port, not args.no_browser)
    
    print("\n" + "=" * 60)
    print("[LIVE] CHIMERA MONOLITH IS LIVE!")
    print("=" * 60)
    print("\n[URL] ACCESS POINTS:")
    print(f"   • Main UI:     http://localhost:{args.ui_port}")
    print(f"   • Gateway:     http://localhost:{args.gateway_port}")
    print(f"   • Orchestrator: http://localhost:{args.orchestrator_port}")
    print(f"   • Evil Lair:   http://localhost:{args.evil_port}")
    print("\n6 tabs. Every system. Your social credit is already dropping.")
    print(NO_REFUNDS)
    
    # Keep running
    try:
        while True:
            time.sleep(1)
            # Check if processes are still alive
            for name, proc in list(processes.items()):
                if proc.poll() is not None:
                    print(f"[WARN] {name} has stopped (code: {proc.returncode})")
    except KeyboardInterrupt:
        shutdown()


def shutdown():
    """Shutdown all processes"""
    print("\n[STOP] Shutting down Chimera Monolith...")
    
    for name, proc in processes.items():
        print(f"   Stopping {name}...")
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except:
            proc.kill()
    
    print("[BYE] All systems offline. The minions rest.")
    print(NO_REFUNDS)
    sys.exit(0)


def check_status():
    """Check status of all components"""
    print("\n[STATS] CHIMERA SYSTEM STATUS\n")
    
    components = [
        ('Gateway', DEFAULT_PORTS['gateway']),
        ('Orchestrator', DEFAULT_PORTS['orchestrator']),
        ('Evil Lair', DEFAULT_PORTS['evil_lair']),
        ('UI', DEFAULT_PORTS['ui']),
        ('Propaganda', 5001),
        ('Cognitive Bridge', 5002),
        ('Economic UI', 5003),
    ]
    
    all_running = True
    for name, port in components:
        status = "[ON] RUNNING" if is_port_in_use(port) else "[OFF] OFFLINE"
        print(f"   {name:20} {status:15} (port {port})")
        if not is_port_in_use(port):
            all_running = False
        if not is_port_in_use(port):
            all_running = False
    
    print("\n" + ("[OK] All systems operational!" if all_running else "[WARN] Some systems are offline."))
    print(NO_REFUNDS)


def install_dependencies():
    """Install required dependencies"""
    print("\n[INSTALL] INSTALLING CHIMERA DEPENDENCIES\n")
    
    deps = [
        'fastapi>=0.104.0',
        'uvicorn[standard]>=0.24.0',
        'slowapi>=0.1.9',
        'httpx>=0.25.0',
        'python-dotenv>=1.0.0',
        'pyyaml>=6.0.1',
    ]
    
    for dep in deps:
        print(f"   -> Installing {dep}...")
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', dep])
    
    print("\n[OK] Dependencies installed!")
    print("\n[SETUP] Creating necessary directories...")
    
    dirs = ['memory', 'workspaces', 'logs', 'backups']
    for d in dirs:
        Path(d).mkdir(exist_ok=True)
        print(f"   [OK] {d}/")
    
    print("\n[DONE] Installation complete!")
    print("\nTo start Chimera:")
    print("   python chimera.py --start all")
    print(NO_REFUNDS)


def main():
    parser = argparse.ArgumentParser(
        description='CHIMERA MONOLITH - One UI to rule them all',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python chimera.py --start all              # Start everything
  python chimera.py --start gateway          # Start gateway only
  python chimera.py --start ui --port 3000   # Start UI on custom port
  python chimera.py --status                 # Check system status
  python chimera.py --install                # Install dependencies

NO REFUNDS.
        """
    )
    
    parser.add_argument('--start', choices=['all', 'gateway', 'orchestrator', 'evil_lair', 'ui', 'propaganda', 'cognitive', 'economic'],
                        help='Start a specific component')
    parser.add_argument('--port', '-p', type=int, help='Port override (for single component)')
    parser.add_argument('--ui-port', type=int, default=8080, help='UI port (default: 8080)')
    parser.add_argument('--gateway-port', type=int, default=7345, help='Gateway port (default: 7345)')
    parser.add_argument('--orchestrator-port', type=int, default=8081, help='Orchestrator port (default: 8081)')
    parser.add_argument('--evil-port', type=int, default=9999, help='Evil Lair port (default: 9999)')
    parser.add_argument('--no-browser', action='store_true', help='Do not open browser')
    parser.add_argument('--status', action='store_true', help='Check system status')
    parser.add_argument('--install', action='store_true', help='Install dependencies')
    parser.add_argument('--version', '-v', action='version', version=f'Chimera Monolith v{CHIMERA_VERSION}')
    
    args = parser.parse_args()
    
    print_banner()
    
    if args.install:
        install_dependencies()
        return
    
    if args.status:
        check_status()
        return
    
    if not args.start:
        parser.print_help()
        print(NO_REFUNDS)
        return
    
    # Handle signal for clean shutdown
    signal.signal(signal.SIGINT, lambda s, f: shutdown())
    
    # Start requested component(s)
    if args.start == 'all':
        start_all(args)
    elif args.start == 'gateway':
        proc = start_gateway(args.port or args.gateway_port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()
    elif args.start == 'orchestrator':
        proc = start_orchestrator(args.port or args.orchestrator_port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()
    elif args.start == 'evil_lair':
        proc = start_evil_lair(args.port or args.evil_port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()
    elif args.start == 'ui':
        start_ui(args.port or args.ui_port, not args.no_browser)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            shutdown()
    elif args.start == 'propaganda':
        proc = start_propaganda_engine(args.port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()
    elif args.start == 'cognitive':
        proc = start_cognitive_bridge(args.port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()
    elif args.start == 'economic':
        proc = start_economic_ui(args.port)
        if proc:
            try:
                proc.wait()
            except KeyboardInterrupt:
                shutdown()


if __name__ == '__main__':
    main()
