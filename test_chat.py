#!/usr/bin/env python3
import http.client
import json

print('='*60)
print('TESTING NEW SMART CHAT - CHIMERA LOCAL BRAIN')
print('='*60)
print()

conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
headers = {'Content-Type': 'application/json'}

test_messages = [
    'Hello!',
    'What can you do?',
    'How are you?',
    'Tell me a joke',
    'Run the council',
]

for msg in test_messages:
    data = json.dumps({'message': msg})
    conn.request('POST', '/api/v2/chat', body=data, headers=headers)
    resp = conn.getresponse()
    result = json.loads(resp.read().decode())
    
    print('User:', msg)
    print('Chimera:', result['response'][:200])
    print()
    
    conn.close()
    conn = http.client.HTTPConnection('localhost', 8080, timeout=5)

print('='*60)
