#!/usr/bin/env python3
"""
Setup Ollama for MoldySpot - FREE LOCAL MODELS
No API keys needed, no credits, completely free!
"""
import os
import sys
import subprocess
import platform

def print_banner():
    print("""
============================================================
                    FREE ONLY MODE
           Ollama Setup - No Paid APIs!
============================================================
""")

def check_ollama():
    """Check if Ollama is installed"""
    try:
        result = subprocess.run(['ollama', '--version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(f"[OK] Ollama found: {result.stdout.strip()}")
            return True
    except:
        pass
    return False

def install_ollama():
    """Install Ollama"""
    system = platform.system()
    print(f"[INFO] Installing Ollama on {system}...")
    
    if system == "Windows":
        print("""
[WINDOWS INSTALL]
1. Download from: https://ollama.com/download/windows
2. Run the installer
3. Restart this script after installation

Or use winget:
   winget install Ollama.Ollama
        """)
        return False
    elif system == "Darwin":  # macOS
        print("[INSTALL] Running: brew install ollama")
        try:
            subprocess.run(['brew', 'install', 'ollama'], check=True)
            return True
        except:
            print("[ERROR] Failed to install. Try manually:")
            print("        brew install ollama")
            return False
    else:  # Linux
        print("[INSTALL] Running install script...")
        try:
            subprocess.run(['curl', '-fsSL', 'https://ollama.com/install.sh'], 
                         capture_output=True, check=True)
            return True
        except:
            print("[ERROR] Failed to install. Try manually:")
            print("        curl -fsSL https://ollama.com/install.sh | sh")
            return False

def pull_model(model_name="llama3.2"):
    """Pull a model"""
    print(f"\n[PULL] Downloading {model_name}...")
    print("       This may take a few minutes (3-5 GB download)")
    try:
        result = subprocess.run(['ollama', 'pull', model_name], 
                              capture_output=False, text=True)
        if result.returncode == 0:
            print(f"[OK] {model_name} downloaded!")
            return True
        else:
            print(f"[ERROR] Failed to pull {model_name}")
            return False
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def test_ollama():
    """Test Ollama is working"""
    print("\n[TEST] Testing Ollama...")
    try:
        import requests
        resp = requests.get('http://localhost:11434/api/tags', timeout=5)
        if resp.status_code == 200:
            models = resp.json().get('models', [])
            print(f"[OK] Ollama running with {len(models)} models:")
            for m in models:
                print(f"       - {m.get('name', 'unknown')}")
            return True
    except Exception as e:
        print(f"[ERROR] Ollama not responding: {e}")
    return False

def main():
    print_banner()
    
    # Check if Ollama is installed
    if not check_ollama():
        print("[INFO] Ollama not found")
        response = input("Install Ollama now? [Y/n]: ").strip().lower()
        if response in ('', 'y', 'yes'):
            if not install_ollama():
                print("\n[FAIL] Please install Ollama manually from https://ollama.com")
                sys.exit(1)
        else:
            print("[CANCEL] Ollama required for free mode")
            sys.exit(1)
    
    # Start Ollama if not running
    if not test_ollama():
        print("\n[START] Starting Ollama service...")
        try:
            # Try to start Ollama
            if platform.system() == "Windows":
                subprocess.Popen(['ollama', 'serve'], 
                               creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                subprocess.Popen(['ollama', 'serve'], 
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
            print("[INFO] Waiting for Ollama to start...")
            import time
            time.sleep(3)
        except Exception as e:
            print(f"[ERROR] Could not start Ollama: {e}")
    
    # Test again
    if not test_ollama():
        print("[ERROR] Ollama not running. Please start it manually:")
        print("        ollama serve")
        sys.exit(1)
    
    # Pull recommended model
    print("\n[SETUP] Pulling recommended model (llama3.2)...")
    print("        This is a one-time download (~2GB)")
    response = input("Download now? [Y/n]: ").strip().lower()
    if response in ('', 'y', 'yes'):
        if pull_model("llama3.2"):
            print("\n" + "="*60)
            print("[SUCCESS] Ollama ready!")
            print("          Model: llama3.2")
            print("          Cost: FREE")
            print("="*60)
        else:
            print("[WARN] Model pull failed, but Ollama is running")
    
    print("\n[READY] You can now start MoldySpot:")
    print("        python start_free.py")

if __name__ == '__main__':
    main()
