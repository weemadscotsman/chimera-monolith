# CHIMERA CONTROL CENTER

**One UI to rule them all.**

The Chimera Control Center unifies all your systems into a single web interface:
- Real Multi-Agent System (spawn, kill, task management)
- AI Chat (40+ models via OpenRouter)
- Cognitive Controls (sliders, DNA, thought stream)
- Task Queue (shell, code generation, analysis, review)
- Real-time Logs and Monitoring

---

## Quick Start

```bash
# Option 1: Interactive launcher
python start_control_center.py

# Option 2: Direct with custom port
python chimera_control_center.py --port 8080

# Option 3: With OpenRouter API key
python chimera_control_center.py --openrouter-key YOUR_KEY
```

Then open: **http://localhost:8080**

---

## Features

### 1. Dashboard
- Real-time system stats
- Agent count, tasks completed, AI models available
- Quick command reference

### 2. Agent Management
- View all active agents
- Spawn new agents with custom capabilities
- Kill agents
- Monitor agent health

### 3. Task Queue
- Submit tasks to the system
- Track task progress
- View results

### 4. AI Chat
- Chat with 40+ AI models via OpenRouter
- Persistent sessions
- Model fallback automatically

### 5. Cognitive State
- View Agent DNA (generation, confidence, mutations)
- Adjust cognitive sliders in real-time
- Monitor thought stream

### 6. System Logs
- Real-time log streaming
- Filter by level (info, success, error)

---

## Commands

Use the command bar at the bottom of the screen:

| Command | Description | Example |
|---------|-------------|---------|
| `shell <cmd>` | Execute shell command | `shell ls -la` |
| `review <file>` | Code review (AI if key set) | `review main.py` |
| `code "<instruction>"` | Generate code with AI | `code "fibonacci function"` |
| `think "<question>"` | AI analysis/thinking | `think "explain quantum computing"` |
| `analyze [path]` | Analyze directory/file | `analyze ./src` |
| `spawn <caps>` | Spawn new agent | `spawn shell,analyze` |
| `kill <id>` | Kill agent | `kill agent_123` |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    WEB UI (Port 8080)                        │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐           │
│  │Dashboard│ │ Agents  │ │  Chat   │ │  Logs   │           │
│  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘           │
│       └─────────────┴─────────┴─────────────┘               │
│                        │                                     │
│              Command Bar (Global)                           │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│              CHIMERA CONTROL CENTER                          │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │
│  │Multi-Agent  │ │   AI Chat   │ │  Cognitive  │           │
│  │Orchestrator │ │   Bridge    │ │   System    │           │
│  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘           │
│         │               │               │                   │
│         └───────────────┼───────────────┘                   │
│                         │                                   │
│  ┌──────────────────────▼──────────────────────┐           │
│  │         Integration Layer (Optional)         │           │
│  │  • Family System  • Memory  • Gateway       │           │
│  └─────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────┘
```

---

## API Endpoints

### System
- `GET /api/status` - System status
- `GET /api/logs` - System logs

### Agents
- `GET /api/agents` - List agents
- `POST /api/agents/spawn` - Spawn agent
- `DELETE /api/agents/{id}` - Kill agent

### Tasks
- `POST /api/tasks` - Submit task
- `GET /api/tasks/{id}` - Task status
- `GET /api/tasks/{id}/result` - Task result

### AI
- `POST /api/chat` - Chat with AI
- `POST /api/command` - Execute command

### Cognitive
- `GET /api/dna` - Agent DNA
- `GET /api/sliders` - Get sliders
- `POST /api/sliders` - Update sliders
- `GET /api/thoughts` - Thought stream

### WebSocket
- `WS /ws` - Real-time updates

---

## OpenRouter Integration

Get a free API key: https://openrouter.ai/keys

With OpenRouter, you get access to:
- Google Gemini 2.0 (Flash, Pro)
- DeepSeek (V3, R1)
- Meta Llama 3.3 70B
- Qwen 2.5 Coder
- Mistral Codestral
- Microsoft Phi 4
- And 30+ more...

All free models with automatic fallback.

---

## Without OpenRouter

The system works without an API key:
- Multi-agent orchestration ✓
- Shell commands ✓
- File operations ✓
- Basic code review ✓
- Agent spawning ✓

You just won't have AI-powered features (code generation, AI review, etc.)

---

## File Structure

```
moldyspot/
├── chimera_control_center.py    # Main server (60KB)
├── start_control_center.py      # Easy launcher
├── CONTROL_CENTER_README.md     # This file
│
├── chimera_real_agents/         # Real multi-agent system
│   ├── core/orchestrator.py
│   ├── core/worker_agent_ai.py
│   ├── bridge/openrouter_bridge.py
│   └── ...
│
├── chimera_integration.py       # Integration layer
├── chimera_ui.html              # Original monolith UI
└── frontend/                    # React frontend (TWAGBOTS)
```

---

## Troubleshooting

### Port already in use
```bash
python chimera_control_center.py --port 8888
```

### Import errors
Make sure you're in the project root:
```bash
cd "E:\god folder\moldyspot"
python chimera_control_center.py
```

### OpenRouter not working
Check your key:
```bash
echo %OPENROUTER_API_KEY%
```

---

## Next Steps

1. **Start the server**: `python start_control_center.py`
2. **Open browser**: http://localhost:8080
3. **Try commands**:
   - `shell ls -la`
   - `spawn shell,analyze`
   - `code "hello world function"` (if OpenRouter key set)
4. **Explore tabs**: Agents, Chat, Cognitive, Logs

---

## Integration with Existing Systems

The Control Center integrates with:
- `chimera_real_agents/` - Multi-agent system
- `chimera_integration.py` - Family/memory/gateway
- `main_secured.py` - Gateway (if running)
- `lair_orchestrator.py` - Family system (if running)

If those systems aren't running, the Control Center operates in standalone mode with the multi-agent system.

---

**NO REFUNDS.**

> "Either outcome is acceptable."
