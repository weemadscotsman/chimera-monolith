"""Serve the Royal Throne Room UI"""
import http.server
import socketserver
import webbrowser
import threading
import time
import os

PORT = 8080

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()
    
    def log_message(self, format, *args):
        pass  # Suppress logs

print("=" * 60)
print("  👑 ROYAL THRONE ROOM - UI SERVER 👑")
print("=" * 60)
print()
print(f"Starting server on http://localhost:{PORT}")
print(f"Opening browser automatically...")
print()
print("Features:")
print("  - View all 5 agents in the Royal Court")
print("  - Family chat with real-time updates")
print("  - Issue Royal Decrees")
print("  - Summon agents for tasks")
print("  - Hold Court")
print()
print("Press CTRL+C to stop")
print("=" * 60)

# Open browser after short delay
def open_browser():
    time.sleep(1.5)
    webbrowser.open(f'http://localhost:{PORT}/royal_throne.html')

threading.Thread(target=open_browser, daemon=True).start()

# Start server
os.chdir(os.path.dirname(os.path.abspath(__file__)))
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\nServer stopped. Long live the King!")
