#!/usr/bin/env python3
"""Quick server boot"""
import os
import sys
sys.path.insert(0, '.')

print("""
+==============================================================+
|                                                              |
|     CHIMERA REAL MULTI-AGENT SYSTEM v3.0                     |
|     BOOTING...                                               |
|                                                              |
+==============================================================+
""")

os.system("python -m chimera_real_agents.ui_server")
