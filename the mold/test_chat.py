#!/usr/bin/env python3
import urllib.request
import json

# Test chat API directly
req = urllib.request.Request(
    'http://127.0.0.1:7345/api/chat',
    data=json.dumps({'messages': [{'role': 'user', 'content': 'Hello'}]}).encode(),
    headers={
        'Content-Type': 'application/json',
        'Authorization': 'Bearer moldy-local-dev-key-12345'
    },
    method='POST'
)

try:
    response = urllib.request.urlopen(req, timeout=30)
    data = json.loads(response.read())
    print('Chat API WORKS!')
    print('Response:', data.get('response', 'N/A')[:100])
except Exception as e:
    print('Chat API ERROR:', e)
