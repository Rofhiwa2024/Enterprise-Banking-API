import json
import urllib.request

body = {
    'email': 'newuser@example.com',
    'username': 'newuser',
    'full_name': 'New User',
    'password': 'Password123'
}
req = urllib.request.Request(
    'http://127.0.0.1:8001/api/auth/register',
    data=json.dumps(body).encode(),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
with urllib.request.urlopen(req) as resp:
    print(resp.status)
    print(resp.read().decode())
