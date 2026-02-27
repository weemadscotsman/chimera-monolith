#!/usr/bin/env python3
"""
CHIMERA UNIFIED LAUNCHER
========================
Starts both the Control Center and Globe Server

Usage:
    python start_chimera_unified.py
    python start_chimera_unified.py --control-port 8080 --globe-port 8090
"""

import os
import sys
import subprocess
import time
import argparse
import webbrowser
from pathlib import Path

def print_banner():
    print("""
+==================================================================+
|                                                                  |
|           CHIMERA UNIFIED SYSTEM                                 |
|                                                                  |
|           Control Center + Globe Visualization                   |
|                                                                  |
+==================================================================+
""")

def start_control_center(port: int, openrouter_key: str = None):
    """Start the Control Center server"""
    env = os.environ.copy()
    if openrouter_key:
        env['OPENROUTER_API_KEY'] = openrouter_key
    
    cmd = [sys.executable, "chimera_control_center.py", "--port", str(port)]
    
    return subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

def start_globe_server(port: int, control_port: int):
    """Start the Globe server"""
    control_ws = f"ws://localhost:{control_port}/ws"
    cmd = [
        sys.executable, "globe_server.py",
        "--port", str(port),
        "--control-center", control_ws
    ]
    
    return subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

def stream_output(process, prefix):
    """Stream output from a process with prefix"""
    for line in process.stdout:
        print(f"[{prefix}] {line.rstrip()}")

def main():
    parser = argparse.ArgumentParser(description='Chimera Unified System')
    parser.add_argument('--control-port', type=int, default=8080, help='Control Center port')
    parser.add_argument('--globe-port', type=int, default=8090, help='Globe server port')
    parser.add_argument('--no-browser', action='store_true', help='Don\'t open browser')
    parser.add_argument('--openrouter-key', help='OpenRouter API key')
    
    args = parser.parse_args()
    
    print_banner()
    
    # Check for OpenRouter key
    api_key = args.openrouter_key or os.environ.get('OPENROUTER_API_KEY', '')
    if not api_key:
        print("No OPENROUTER_API_KEY found.")
        print("You can still use the system, but AI features won't be available.")
        print("Get a free key at: https://openrouter.ai/keys")
        print()
        key = input("Enter OpenRouter key (or press Enter to skip): ").strip()
        if key:
            api_key = key
            os.environ['OPENROUTER_API_KEY'] = key
        print()
    
    print(f"Starting Control Center on port {args.control_port}...")
    control_process = start_control_center(args.control_port, api_key)
    
    print(f"Starting Globe Server on port {args.globe_port}...")
    globe_process = start_globe_server(args.globe_port, args.control_port)
    
    # Wait for servers to start
    print()
    print("Waiting for servers to start...")
    time.sleep(3)
    
    print()
    print("=" * 66)
    print("SERVERS RUNNING")
    print("=" * 66)
    print()
    print(f"Control Center: http://localhost:{args.control_port}")
    print(f"Globe Visualization: http://localhost:{args.globe_port}")
    print()
    print("Features:")
    print("  - Multi-Agent orchestration")
    print("  - Task queue with visual journeys")
    print("  - AI Chat (40+ models)")
    print("  - 3D Globe with agent travel visualization")
    print("  - Real-time WebSocket updates")
    print()
    print("Press Ctrl+C to stop both servers")
    print("=" * 66)
    print()
    
    # Open browsers
    if not args.no_browser:
        time.sleep(1)
        webbrowser.open(f"http://localhost:{args.control_port}")
        time.sleep(0.5)
        webbrowser.open(f"http://localhost:{args.globe_port}")
    
    # Stream output from both processes
    import threading
    
    control_thread = threading.Thread(
        target=stream_output,
        args=(control_process, "CONTROL"),
        daemon=True
    )
    globe_thread = threading.Thread(
        target=stream_output,
        args=(globe_process, "GLOBE"),
        daemon=True
    )
    
    control_thread.start()
    globe_thread.start()
    
    # Wait for interrupt
    try:
        while True:
            time.sleep(1)
            
            # Check if processes are still running
            if control_process.poll() is not None:
                print("[ERROR] Control Center stopped unexpectedly!")
                break
            if globe_process.poll() is not None:
                print("[ERROR] Globe Server stopped unexpectedly!")
                break
                
    except KeyboardInterrupt:
        print()
        print("\nShutting down...")
    finally:
        # Terminate processes
        control_process.terminate()
        globe_process.terminate()
        
        # Wait for graceful shutdown
        try:
            control_process.wait(timeout=5)
            globe_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            control_process.kill()
            globe_process.kill()
        
        print("Servers stopped.")

if __name__ == "__main__":
    main()
