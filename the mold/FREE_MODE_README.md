# MoldySpot v2.0 - FREE ONLY MODE

## NO PAID APIs - COMPLETELY FREE!

Your MoldySpot is now locked to **FREE ONLY** mode. It will NEVER spend money on API calls.

---

## What Changed?

### Before (Cost Money):
- ❌ OpenRouter (needed credits)
- ❌ Kimi (invalid key)
- ❌ Anthropic (would cost $$$)
- ❌ OpenAI (would cost $$$)

### After (FREE):
- ✅ Ollama (local models, 100% FREE)
- ✅ 5 models available
- ✅ Unlimited usage
- ✅ No API keys needed

---

## How to Use

### Step 1: Install Ollama
```bash
# Windows: Download from https://ollama.com/download/windows
# Or use winget:
winget install Ollama.Ollama

# macOS:
brew install ollama

# Linux:
curl -fsSL https://ollama.com/install.sh | sh
```

Or run our setup script:
```bash
python setup_ollama.py
```

### Step 2: Download a Model (One-time ~2GB)
```bash
ollama pull llama3.2
```

### Step 3: Start Ollama
```bash
ollama serve
```

### Step 4: Start MoldySpot (FREE MODE)
```bash
python start_free.py
```

---

## Available Models (FREE)

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| llama3.2 | 2GB | Fast | Good |
| llama3.1 | 4GB | Medium | Better |
| phi3 | 2GB | Very Fast | Good |
| mistral | 4GB | Medium | Better |
| gemma2 | 3GB | Fast | Good |

---

## Safety Features

1. **All paid API keys are BLOCKED** - even if set in .env
2. **Only Ollama models load** - no external API calls
3. **Router refuses paid providers** - returns error if somehow requested

---

## Troubleshooting

### "Cannot connect to Ollama"
- Make sure Ollama is running: `ollama serve`
- Check it's working: `ollama list`

### "Model not found"
- Pull the model first: `ollama pull llama3.2`

### "Out of memory"
- Use smaller model: `ollama pull phi3` (only 2GB)
- Close other applications

---

## Cost: $0.00 FOREVER

Enjoy your completely free AI assistant! 🎉
