#!/usr/bin/env python3
"""Debug server startup"""
import os
import sys
import traceback

os.chdir(r'E:\god folder\moldyspot\the mold')
sys.path.insert(0, '.')

os.environ['MOLDYSPOT_API_KEY'] = 'test-key-12345'
os.environ['ADMIN_KEY'] = 'admin-key-12345'
os.environ['ENABLE_EXTREME'] = 'true'
os.environ['OPENROUTER_API_KEY'] = 'test'

print('='*60)
print('MOLDYSPOT GATEWAY v2.0 - DEBUG MODE')
print('='*60)

try:
    from gateway.main import app
    print('✅ App imported')
    
    import uvicorn
    print('✅ Uvicorn ready')
    print('')
    print('URL: http://127.0.0.1:7345')
    print('API Key: test-key-12345')
    print('Admin Key: admin-key-12345')
    print('='*60)
    
    uvicorn.run(app, host='127.0.0.1', port=7345, log_level='debug')
    
except Exception as e:
    print(f'❌ ERROR: {e}')
    traceback.print_exc()
    input('Press Enter to exit...')
