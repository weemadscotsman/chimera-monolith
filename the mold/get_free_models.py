import urllib.request
import json
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

try:
    req = urllib.request.Request('https://openrouter.ai/api/v1/models')
    with urllib.request.urlopen(req, context=ctx, timeout=30) as response:
        data = json.loads(response.read().decode())
        free_models = [m for m in data.get('data', []) if ':free' in m.get('id', '')]
        print(f'Found {len(free_models)} free models:\n')
        for m in free_models:
            cid = m.get('context_length', 'N/A')
            print(f"{m['id']} | ctx:{cid}")
except Exception as e:
    print(f'Error: {e}')
