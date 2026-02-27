#!/usr/bin/env python3
"""Quick server startup for testing"""
import os
import sys
from dotenv import load_dotenv

os.chdir(r'E:\god folder\moldyspot\the mold')
sys.path.insert(0, '.')

# Load keys from .env file (if not already set)
load_dotenv()

# Only set defaults if not already in environment
if not os.getenv('MOLDYSPOT_API_KEY'):
    os.environ['MOLDYSPOT_API_KEY'] = 'test-key-12345'
if not os.getenv('ADMIN_KEY'):
    os.environ['ADMIN_KEY'] = 'admin-key-12345'
os.environ['ENABLE_EXTREME'] = 'true'
os.environ['OPENROUTER_API_KEY'] = 'test'

from gateway.main import app
import uvicorn

print('='*60)
print('MOLDYSPOT GATEWAY v2.0')
print('='*60)
print('URL: http://127.0.0.1:7345')
print('API Key: test-key-12345')
print('Admin Key: admin-key-12345')
print('Extreme Mode: ENABLED')
print('='*60)
print('Press Ctrl+C to stop')
print('')

uvicorn.run(app, host='127.0.0.1', port=7345, log_level='warning')
