#!/usr/bin/env python3
"""Boot Chimera UI"""
import sys
sys.path.insert(0, '.')
from chimera_real_agents.ui_server_v3 import app
import uvicorn

print("""
+==============================================================+
|  CHIMERA REAL MULTI-AGENT v3.0                               |
|  http://localhost:9000                                       |
+==============================================================+
""")

uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
