# OpenRouter Integration Setup

## Quick Start

### 1. Get Your API Key

Get your free OpenRouter API key from: https://openrouter.ai/keys

### 2. Launch the AI-Enabled System

```bash
# Interactive mode with AI
python -m chimera_real_agents.launcher --api-key YOUR_API_KEY

# Or set env var first
set OPENROUTER_API_KEY=your_key_here
python -m chimera_real_agents.launcher --api-key %OPENROUTER_API_KEY%
```

### 3. Use AI Commands

Once running, try these commands:

```
[chimera-ai] > status
[chimera-ai] > agents
[chimera-ai] > models

# AI-powered tasks
[chimera-ai] > code "Write a function to calculate prime numbers"
[chimera-ai] > think "Explain quantum computing in simple terms"
[chimera-ai] > review myfile.py

# Regular tasks
[chimera-ai] > shell ls -la
[chimera-ai] > analyze ./src
```

## Available AI Models (40+)

### Coding Models
- `qwen/qwen-2.5-coder-32b-instruct:free` - Best for code
- `mistralai/codestral-2501:free` - Code specialist
- `deepseek/deepseek-r1:free` - Reasoning + code
- `google/gemini-2.0-flash-thinking-exp:free` - Fast coding

### Analysis Models
- `google/gemini-2.0-pro-exp-02-05:free` - Best analysis
- `meta-llama/llama-3.3-70b-instruct:free` - General purpose
- `deepseek/deepseek-chat:free` - Great reasoning

### Fast Models
- `qwen/qwen-2.5-7b-instruct:free` - Quick responses
- `microsoft/phi-3.5-mini-instruct:free` - Lightweight
- `mistralai/mistral-7b-instruct:free` - Fast & capable

## Task Types

### AI Tasks (require OpenRouter key)
- `ai_code` - Generate code
- `ai_review` - AI-powered code review
- `ai_think` - Analysis and reasoning

### Regular Tasks
- `shell` - Execute shell commands
- `code_review` - Basic code review (no AI)
- `analyze` - File/directory analysis
- `read_file` - Read files
- `write_file` - Write files

## Architecture

```
User Command
     ↓
[MultiAgentOrchestrator]
     ↓ (routes by capability)
[AIEnabledAgentWorker] ← OpenRouter API ← 40+ Free Models
     ↓
Task Execution → Results
```

## Environment Variables

```bash
# Required
OPENROUTER_API_KEY=sk-or-v1-...

# Optional
OPENROUTER_SITE_URL=https://your-site.com
OPENROUTER_SITE_NAME=Your App Name
```

## Testing Without API Key

If you don't have an API key yet, the system still works with regular tasks:

```bash
python -m chimera_real_agents

[chimera-real] > shell echo "Hello"
[chimera-real] > review myfile.py  # Basic review, no AI
```

## Troubleshooting

### "AI not available"
- Check your API key is set correctly
- Verify key with: `echo %OPENROUTER_API_KEY%`

### Rate limits
- The system automatically falls back to other free models
- Wait a few seconds between requests

### Import errors
```bash
pip install httpx  # Required for OpenRouter
```

## NO REFUNDS

> "Either outcome is acceptable."

All 40+ models are FREE via OpenRouter. Enjoy your AI-powered multi-agent swarm!
