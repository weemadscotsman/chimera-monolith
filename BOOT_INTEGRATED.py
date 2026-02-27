#!/usr/bin/env python3
"""
BOOT CHIMERA INTEGRATED
=======================
Original UI + Real Multi-Agent System
"""
import sys
sys.path.insert(0, '.')

print("""
+==============================================================+
|                                                              |
|     CHIMERA MONOLITH v3.0 - INTEGRATED                       |
|                                                              |
|     Original UI + Real Multi-Agent Processes                 |
|                                                              |
+==============================================================+
""")

from chimera_integrated_server import app, setup
import uvicorn

# Setup the system
setup()

# Start server
print("[BOOT] Starting server on http://localhost:8080")
print("[BOOT] Open your browser to see the REAL Chimera")
print("[BOOT] Press Ctrl+C to stop\n")

try:
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
except KeyboardInterrupt:
    print("\n\n[SHUTDOWN] NO REFUNDS.")
