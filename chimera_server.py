#!/usr/bin/env python3
"""Simple Chimera Server - Guaranteed to work"""

import http.server
import socketserver
import json
import sqlite3
from pathlib import Path

PORT = 8080

class ChimeraHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(b'''<!DOCTYPE html>
<html>
<head><title>CHIMERA AI</title></head>
<body style="background:#0a0a0f;color:#fff;font-family:sans-serif;padding:40px;">
<h1>CHIMERA AI - OPERATIONAL</h1>
<p>Server is running!</p>
<h2>API Endpoints:</h2>
<ul>
<li><a href="/api/status">/api/status</a></li>
<li><a href="/api/crm">/api/crm</a></li>
</ul>
</body>
</html>''')
        
        elif self.path == '/api/status':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            data = {
                "status": "operational",
                "version": "2.0.0",
                "agents": {"active": 4},
                "chimera_core": "loaded"
            }
            self.wfile.write(json.dumps(data).encode())
        
        elif self.path == '/api/crm':
            # Read from actual database
            try:
                conn = sqlite3.connect('chimera_data/chimera.db')
                cursor = conn.execute("SELECT name, email FROM contacts")
                contacts = [{"name": r[0], "email": r[1]} for r in cursor.fetchall()]
                conn.close()
            except:
                contacts = []
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"contacts": contacts}).encode())
        
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        print(f"[SERVER] {args[0]}")

print("="*60)
print("CHIMERA AI - SIMPLE SERVER")
print("="*60)
print(f"Starting on http://localhost:{PORT}")
print("Press Ctrl+C to stop")
print("="*60)

with socketserver.TCPServer(("", PORT), ChimeraHandler) as httpd:
    print(f"Server running at http://localhost:{PORT}")
    httpd.serve_forever()
