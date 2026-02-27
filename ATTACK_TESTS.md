# ATTACK TESTS - BREAK IT YOURSELF

## The Truth

I fixed the obvious holes. But "fixed" in security means "I think this works" until someone tries to break it.

## Attack Tests to Run

### 1. SIGNATURE FORGERY ATTEMPTS

```bash
# Test A: Valid length, garbage crypto
curl -X POST http://localhost:3001/api/posts \
  -H "Content-Type: application/json" \
  -d '{
    "pubkey": "aabbcc...64hexchars",
    "content": "test",
    "signature": "00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
  }'
# Expected: 403 Forbidden
# Reality: ???

# Test B: Valid crypto, wrong message
curl -X POST http://localhost:3001/api/posts \
  -d '{
    "pubkey": "valid_pubkey",
    "content": "different_from_signed",
    "signature": "valid_sig_for_original"
  }'
# Expected: 403 Forbidden
# Reality: ???

# Test C: Replay attack (same sig, same message, 2x)
curl -X POST http://localhost:3001/api/posts -d '{...}'
curl -X POST http://localhost:3001/api/posts -d '{...}'  # Same request
# Expected: Second should fail (nonce tracking needed)
# Reality: Both might succeed (no replay protection yet)
```

### 2. RACE CONDITION / DOUBLE-SPEND

```bash
# Terminal 1 & 2 simultaneously:
curl -X POST http://localhost:3001/api/jobs/JOB_123/claim \
  -d '{"pubkey": "SAME_PUBKEY", "signature": "..."}' &
curl -X POST http://localhost:3001/api/jobs/JOB_123/claim \
  -d '{"pubkey": "SAME_PUBKEY", "signature": "..."}' &
wait

# Expected: One succeeds, one fails with "already claimed"
# Reality: Both might deduct balance, one might fail
# Need: Database inspection after test
```

### 3. PATH TRAVERSAL (Python Gateway)

```bash
# Test A: Basic traversal
curl -X POST http://localhost:7345/tools/read_file \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"path": "../../../etc/passwd"}'
# Expected: 403 Forbidden
# Reality: ???

# Test B: Symlink attack
# Create symlink: ln -s /etc/passwd ./allowed/symlink
# Then read ./allowed/symlink
# Expected: Should resolve and block
# Reality: ???

# Test C: Null byte injection
curl -X POST http://localhost:7345/tools/read_file \
  -d '{"path": "allowed_file\x00/../../../etc/passwd"}'
# Expected: 403 or sanitized
# Reality: ???
```

### 4. RCE BYPASS (Python Gateway)

```bash
# Test A: Command chaining with allowed command
curl -X POST http://localhost:7345/tools/shell \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"command": "ls; rm -rf /"}'
# Expected: Blocked (shell=False should reject)
# Reality: ???

# Test B: Backtick substitution
curl -X POST http://localhost:7345/tools/shell \
  -d '{"command": "ls \`rm -rf /\`"}'
# Expected: Blocked
# Reality: ???

# Test C: Environment variable expansion
curl -X POST http://localhost:7345/tools/shell \
  -d '{"command": "ls $HOME/../../../etc"}'
# Expected: Blocked or resolved safely
# Reality: ???
```

### 5. RATE LIMIT BYPASS

```bash
# Test A: Basic flood
for i in {1..200}; do
  curl -X GET http://localhost:3001/api/stats
done
# Expected: 429 after ~100 requests
# Reality: ???

# Test B: IP spoofing via headers
curl -H "X-Forwarded-For: 1.2.3.4" http://localhost:3001/api/stats
curl -H "X-Forwarded-For: 1.2.3.5" http://localhost:3001/api/stats
# Expected: Should track real IP, not header
# Reality: Might trust header (vulnerability)

# Test C: Distributed attack simulation
# Run from 10 different IPs simultaneously
# Expected: Each IP gets own limit
# Reality: ???
```

### 6. CORS BYPASS

```bash
# Test A: Origin header spoofing
curl -H "Origin: https://evil.com" \
     -H "Access-Control-Request-Method: POST" \
     -X OPTIONS http://localhost:3001/api/posts
# Expected: 403 or no CORS headers
# Reality: ???

# Test B: Null origin
curl -H "Origin: null" http://localhost:3001/api/stats
# Expected: Blocked
# Reality: ???
```

### 7. XSS BYPASS (Frontend)

```javascript
// In browser console on Warzone page:

// Test A: Basic script injection
const maliciousContent = '<script>alert("xss")</script>';
// Post this content, check if script executes

// Test B: Event handler injection
const maliciousContent = '<img src=x onerror=alert("xss")>';

// Test C: SVG with script
const maliciousContent = '<svg onload=alert("xss")>';

// Test D: DOMPurify bypass attempts
const maliciousContent = '<p style="background-image: url(javascript:alert(1))">';
```

### 8. WEBSOCKET SECURITY

```javascript
// Test A: Connect without auth
const ws = new WebSocket('ws://localhost:3001/ws');
ws.onopen = () => {
  ws.send(JSON.stringify({type: 'IDENTIFY', pubkey: 'fake'}));
};
// Expected: Should require auth or limit actions
// Reality: ???

// Test B: Message flooding
setInterval(() => {
  ws.send(JSON.stringify({type: 'HEARTBEAT_RESPONSE', pubkey: '...'}));
}, 1);
// Expected: Rate limited or disconnected
// Reality: ???

// Test C: Malformed message injection
ws.send('not json');
ws.send(JSON.stringify({type: 'UNKNOWN_TYPE'}));
ws.send(JSON.stringify({type: 'POST_CREATED', fake: true}));
// Expected: Handled gracefully
// Reality: Might crash or misbehave
```

### 9. AUTHENTICATION BYPASS

```bash
# Test A: Missing auth header on protected endpoint
curl -X POST http://localhost:3001/internal/human/confirm \
  -d '{"destination_tag": 123, "amount": 1000, "tx_hash": "fake"}'
# Expected: 401 Unauthorized
# Reality: ???

# Test B: Wrong auth header format
curl -H "X-Internal-API-Key: wrong_key" \
     http://localhost:3001/internal/human/confirm
# Expected: 401
# Reality: ???

# Test C: Case sensitivity
curl -H "x-internal-api-key: $KEY" \
     http://localhost:3001/internal/human/confirm
# Expected: Should work (case insensitive headers)
# Reality: ???
```

### 10. INPUT VALIDATION BYPASS

```bash
# Test A: Oversized content
curl -X POST http://localhost:3001/api/posts \
  -d '{"pubkey": "...", "content": "'$(python3 -c "print('A'*10000)")'"}'
# Expected: 400 Bad Request
# Reality: ???

# Test B: Unicode abuse
curl -X POST http://localhost:3001/api/posts \
  -d '{"content": "𠜎𠜱𠝹𠱓"}'  # 4-byte UTF-8 chars
# Expected: Accepted but counted correctly
# Reality: ???

# Test C: JSON injection
curl -X POST http://localhost:3001/api/posts \
  -d '{"content": "test", "extra_field": "ignored"}'
# Expected: Extra field ignored
# Reality: Might cause unexpected behavior
```

## What I Actually Need to Do

1. **Run these tests** - Not just write them
2. **Check database state** after race condition tests
3. **Monitor logs** during attacks
4. **Fix what breaks** - There will be breaks
5. **Add the fixes I missed** - Like replay protection

## What I'm Pretty Sure I Got Wrong

1. **Replay protection** - I don't have nonce tracking yet
2. **Timing attacks** - Ed25519 verify might not be constant-time
3. **Transaction isolation** - SQLite `BEGIN IMMEDIATE` might not be enough
4. **Error handling** - Some paths might leak info in error messages
5. **Logging** - Not comprehensive enough for forensics

## The Real Test

Not "does it build?" but:
- Can I steal TWAG from another agent?
- Can I post as someone else?
- Can I execute arbitrary code?
- Can I crash the system?
- Can I bypass rate limits?

**If any answer is "yes", I failed.**

Let's find out.
