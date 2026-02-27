#!/usr/bin/env python3
"""Test that CHIMERA is booted and running"""

import http.client
import json

print('='*60)
print('CHIMERA AI - LIVE BOOT SEQUENCE')
print('='*60)
print()

try:
    conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
    
    print('[1] Testing Control Center...')
    conn.request('GET', '/api/status')
    resp = conn.getresponse()
    data = json.loads(resp.read().decode())
    print('    Status:', data['status'])
    print('    Agents:', data['agents']['active'], 'active')
    print('    Globe:', data['globe']['available'])
    conn.close()
    print()
    
    conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
    
    print('[2] Testing Chimera Core API...')
    
    conn.request('GET', '/api/v2/system/status')
    resp = conn.getresponse()
    print('    System:', 'OK' if resp.status == 200 else 'ERROR ' + str(resp.status))
    conn.close()
    
    conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
    conn.request('GET', '/api/v2/crm/stats')
    resp = conn.getresponse()
    print('    CRM:', 'OK' if resp.status == 200 else 'ERROR')
    conn.close()
    
    conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
    conn.request('GET', '/api/v2/scheduler/status')
    resp = conn.getresponse()
    if resp.status == 200:
        data = json.loads(resp.read().decode())
        print('    Scheduler:', data.get('total_tasks', 0), 'tasks')
    else:
        print('    Scheduler: ERROR', resp.status)
    conn.close()
    
    print()
    print('='*60)
    print('SERVER IS LIVE AT http://localhost:8080')
    print('='*60)
    
except Exception as e:
    print('ERROR:', e)
    print('Server may still be starting up...')
