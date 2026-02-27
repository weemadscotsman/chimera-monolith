#!/usr/bin/env python3
"""
MoldySpot v2.0 Launcher
Bleeding Edge AI Agent Platform
"""
import sys
import os
import subprocess
import argparse
from pathlib import Path

def check_dependencies():
    """Check if required dependencies are installed"""
    required = ['fastapi', 'uvicorn', 'httpx', 'aiohttp', 'slowapi']
    missing = []
    
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    
    return missing

def install_dependencies():
    """Install required dependencies"""
    print("📦 Installing dependencies...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    print("✅ Dependencies installed")

def setup_environment():
    """Setup environment files if needed"""
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if not env_file.exists() and env_example.exists():
        print("📝 Creating .env file from template...")
        env_example.copy(env_file)
        print("⚠️  Please edit .env and add your API keys")

def main():
    parser = argparse.ArgumentParser(
        description='MoldySpot v2.0 - Bleeding Edge AI Agent Platform',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python start.py                    # Start everything (gateway + UI)
  python start.py gateway            # Start gateway only
  python start.py --host 0.0.0.0     # Bind to all interfaces
  python start.py --port 8080        # Use custom port
        """
    )
    
    parser.add_argument('mode', nargs='?', default='all', 
                       choices=['all', 'gateway', 'setup'],
                       help='Launch mode (default: all)')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=7345, help='Port to bind to')
    parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    parser.add_argument('--setup', action='store_true', help='Run setup only')
    
    args = parser.parse_args()
    
    # Banner
    try:
        print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ███╗   ███╗ ██████╗ ██╗     ████████╗██████╗  ██████╗ ████████╗ ║
║   ████╗ ████║██╔═══██╗██║     ╚══██╔══╝██╔══██╗██╔═══██╗╚══██╔══╝ ║
║   ██╔████╔██║██║   ██║██║        ██║   ██████╔╝██║   ██║   ██║    ║
║   ██║╚██╔╝██║██║   ██║██║        ██║   ██╔══██╗██║   ██║   ██║    ║
║   ██║ ╚═╝ ██║╚██████╔╝███████╗   ██║   ██████╔╝╚██████╔╝   ██║    ║
║   ╚═╝     ╚═╝ ╚═════╝ ╚══════╝   ╚═╝   ╚═════╝  ╚═════╝    ╚═╝    ║
║                                                              ║
║              v2.0 - Bleeding Edge AI Agent Platform          ║
╚══════════════════════════════════════════════════════════════╝
        """)
    except UnicodeEncodeError:
        print("""
============================================================
                                                            
   MoldySpot v2.0 - Bleeding Edge AI Agent Platform         
                                                            
============================================================
        """)
    
    # Setup mode
    if args.setup or args.mode == 'setup':
        print("🔧 Running setup...")
        setup_environment()
        
        missing = check_dependencies()
        if missing:
            print(f"📦 Missing packages: {', '.join(missing)}")
            install_dependencies()
        else:
            print("✅ All dependencies installed")
        
        print("\n✨ Setup complete!")
        print("📝 Next steps:")
        print("   1. Edit .env file and add your API keys")
        print("   2. Run: python start.py")
        return
    
    # Check dependencies
    missing = check_dependencies()
    if missing:
        print(f"⚠️  Missing dependencies: {', '.join(missing)}")
        response = input("Install now? [Y/n]: ").strip().lower()
        if response in ('', 'y', 'yes'):
            install_dependencies()
        else:
            print("❌ Cannot start without dependencies")
            return
    
    # Setup environment
    setup_environment()
    
    # Launch
    if args.mode in ('all', 'gateway'):
        print(f"\n[STARTING] MoldySpot Gateway...")
        print(f"   URL: http://{args.host}:{args.port}")
        print(f"   API Docs: http://{args.host}:{args.port}/docs")
        print(f"   Press Ctrl+C to stop\n")
        
        # Import and run gateway
        sys.path.insert(0, str(Path(__file__).parent))
        
        import uvicorn
        uvicorn.run(
            "gateway.main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
            log_level="info"
        )

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nGoodbye!")
        sys.exit(0)
