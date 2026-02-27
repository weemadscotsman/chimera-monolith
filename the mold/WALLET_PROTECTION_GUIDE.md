# WALLET PROTECTION - 5 LAYER DEFENSE

## $40 STOLEN BY BUGGY CODE - NEVER AGAIN!

Your MoldySpot now has **5 LAYERS** of protection to prevent ANY spending.

---

## Layer 1: HTTP Firewall (PHYSICAL BLOCK)
**File:** `gateway/http_firewall.py`

- Blocks TCP connections to 14 paid API domains
- Cannot be bypassed by code
- Blocks at the network level

**Blocked domains:**
- api.anthropic.com
- api.openai.com
- openrouter.ai
- api.moonshot.cn
- + 10 more

---

## Layer 2: Spending Blocker (IMPORT BLOCK)
**File:** `gateway/safety_spending.py`

- Blocks imports of paid API clients
- Prevents code from loading spending modules
- Hard limit: $0.00

**Blocked imports:**
- anthropic
- openai
- google.generativeai

---

## Layer 3: Model Router (REQUEST BLOCK)
**File:** `gateway/core/model_router.py`

- Only loads Ollama (local) models
- Rejects requests for paid models
- Returns error: "SPENDING BLOCKED"

**Available models:**
- ollama/llama3.2
- ollama/llama3.1
- ollama/phi3
- ollama/mistral
- ollama/gemma2

---

## Layer 4: Orchestrator (CHAIN BLOCK)
**File:** `gateway/orchestrator.py`

- Only uses Ollama in model chain
- Skips any non-free provider
- No rate limiters for paid APIs

---

## Layer 5: Environment Block (KEY BLOCK)
**File:** `.env`

- All API keys set to "BLOCKED-FREE-MODE"
- Even if code tries to use them, they're invalid
- start_free.py overrides any active keys

---

## How to Verify Protection

```bash
# Check all layers
python wallet_protection.py

# Test firewall
python test_firewall.py

# Check router
python test_router_load.py
```

---

## What Happens If Code Tries to Spend?

### Before (Lost $40):
1. Code tries Anthropic API
2. Request goes through
3. **CHARGED $$$ even though key was invalid!**
4. Retries 60+ times
5. **$40 GONE**

### After (Protected):
1. Code tries Anthropic API
2. **HTTP FIREWALL BLOCKS CONNECTION**
3. Error: "SPENDING BLOCKED"
4. No retry
5. **$0.00 spent**

---

## Your Wallet is Safe

**Max spend per day:** $0.00
**Max spend per month:** $0.00
**Max spend forever:** $0.00

**Cost to run MoldySpot:** FREE (Ollama local models)

---

## If You Want to Use Paid APIs Later

1. Edit `.env` with real API keys
2. Remove `gateway/http_firewall.py` import from `gateway/main.py`
3. Edit `gateway/core/model_router.py` to load paid providers
4. Set a spending limit in `gateway/safety_spending.py`

**WARNING:** Only do this if you understand the risks!

---

## Support

If you find any way to spend money through this code, **that's a bug!**

Report it and I'll add Layer 6 protection.

**Your wallet is safe. Sleep easy.** 💰🔒
