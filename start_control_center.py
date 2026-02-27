#!/usr/bin/env python3
"""
Quick launcher for Chimera Control Center
"""
import os
import sys
import subprocess

def main():
    # Check for OpenRouter key
    api_key = os.environ.get('OPENROUTER_API_KEY', '')
    
    if not api_key:
        print("=" * 60)
        print("CHIMERA CONTROL CENTER")
        print("=" * 60)
        print()
        print("No OPENROUTER_API_KEY found in environment.")
        print()
        print("You can still use the system with basic features:")
        print("  - Multi-agent orchestration")
        print("  - Shell commands")
        print("  - File operations")
        print()
        print("To enable AI features (40+ models), get a free key:")
        print("  https://openrouter.ai/keys")
        print()
        key = input("Enter OpenRouter key (or press Enter to skip): ").strip()
        if key:
            os.environ['OPENROUTER_API_KEY'] = key
            print("Key set for this session.")
        print()
    
    port = input("Enter port (default 8080): ").strip() or "8080"
    
    print()
    print("Starting Chimera Control Center...")
    print(f"URL: http://localhost:{port}")
    print()
    
    # Start the server
    subprocess.run([
        sys.executable, 
        "chimera_control_center.py",
        "--port", port
    ])

if __name__ == "__main__":
    main()
