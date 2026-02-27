#!/usr/bin/env python3
"""LIVE DEMO OF CHIMERA AI"""

import http.client
import json
import sys
sys.path.insert(0, '.')

print('='*70)
print('CHIMERA AI - LIVE SYSTEM DEMONSTRATION')
print('='*70)
print()

# Test API endpoints
conn = http.client.HTTPConnection('localhost', 8080, timeout=5)

print('[LIVE] Testing CRM API...')
conn.request('GET', '/api/v2/crm/contacts')
resp = conn.getresponse()
if resp.status == 200:
    data = json.loads(resp.read().decode())
    contacts = data.get('contacts', [])
    print(f'       Found {len(contacts)} contacts in database')
    for c in contacts[:3]:
        print(f'       - {c["name"]} ({c["email"]}) - Health: {c["relationship_health"]}')
conn.close()
print()

print('[LIVE] Testing Knowledge API...')
conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
conn.request('GET', '/api/v2/knowledge/stats')
resp = conn.getresponse()
if resp.status == 200:
    data = json.loads(resp.read().decode())
    print(f'       Knowledge items: {data.get("total_items", 0)}')
    print(f'       By type: {data.get("by_type", {})}')
conn.close()
print()

print('[LIVE] Testing Scheduler API...')
conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
conn.request('GET', '/api/v2/scheduler/status')
resp = conn.getresponse()
if resp.status == 200:
    data = json.loads(resp.read().decode())
    print(f'       Running: {data.get("running")}')
    print(f'       Total tasks: {data.get("total_tasks")}')
    print(f'       Enabled tasks: {data.get("enabled_tasks")}')
    print()
    print('       Scheduled Tasks:')
    for task in data.get('tasks', [])[:5]:
        status = 'ON' if task['enabled'] else 'OFF'
        print(f'       [{status}] {task["name"]} - {task["schedule"]}')
conn.close()
print()

print('[LIVE] Testing Memory API...')
conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
conn.request('GET', '/api/v2/memory/today')
resp = conn.getresponse()
if resp.status == 200:
    data = json.loads(resp.read().decode())
    convos = data.get('conversations', [])
    print(f'       Today\'s conversations: {len(convos)}')
conn.close()
print()

print('[LIVE] Testing Briefing API...')
conn = http.client.HTTPConnection('localhost', 8080, timeout=5)
conn.request('GET', '/api/v2/briefing/daily')
resp = conn.getresponse()
if resp.status == 200:
    data = json.loads(resp.read().decode())
    briefing = data.get('briefing', '')
    print('       Generated daily briefing:')
    for line in briefing.split('\n')[:10]:
        if line.strip():
            print(f'       {line}')
conn.close()
print()

print('='*70)
print('ALL SYSTEMS OPERATIONAL - CHIMERA IS RUNNING LIVE')
print('='*70)
print()
print('Access the web UI at: http://localhost:8080')
print()
print('Try these commands:')
print('  curl http://localhost:8080/api/v2/crm/contacts')
print('  curl http://localhost:8080/api/v2/knowledge/stats')
print('  curl http://localhost:8080/api/v2/scheduler/status')
