# 🤖 MoldySpot v2.0 - Bleeding Edge AI Agent Platform

> **The most advanced AI agent system you've ever used.**
> 
> Now with EXTREME capabilities - Full system control at your fingertips.

MoldySpot v2.0 is a cutting-edge, fully-featured AI agent platform with multi-model support, real-time streaming, RAG (Retrieval-Augmented Generation), multi-agent orchestration, and a stunning modern web interface.

**⚠️ WARNING: EXTREME MODE gives the AI full control over your system including mouse, keyboard, screen capture, and process manipulation. Use with extreme caution.**

![Version](https://img.shields.io/badge/version-2.0.0-blue)
![Python](https://img.shields.io/badge/python-3.10+-green)
![License](https://img.shields.io/badge/license-MIT-yellow)

## ✨ Features

### 🧠 **Multi-Model Intelligence**
- **Smart Routing**: Automatically falls back between models when rate limits hit
- **Supported Providers**: Anthropic Claude, OpenAI GPT-4, Google Gemini, OpenRouter, Ollama (local)
- **Streaming Support**: Real-time token streaming for responsive interactions
- **Cost Optimization**: Budget mode prioritizes free/cheap models

### 🤖 **Multi-Agent Orchestration**
- Create specialized agents for different tasks
- Agent-to-agent communication and delegation
- Visual agent management interface
- Custom system prompts and tool access per agent

### 📚 **RAG (Retrieval-Augmented Generation)**
- Create multiple knowledge bases
- Ingest documents from files or URLs
- Semantic search with vector similarity
- Automatic context injection into conversations

### 🛠️ **Advanced Tools**
- **File System**: Read, write, list directories with safety checks
- **Code Editor**: Built-in CodeMirror editor with syntax highlighting
- **Shell**: Execute commands with allowlist/blocklist protection
- **Search**: Grep/ripgrep integration for code search
- **WebSocket**: Real-time bidirectional communication

### 🔥 **EXTREME CAPABILITIES** (Optional)
> **⚠️ DANGER ZONE - Enable only if you understand the risks**

| Capability | Description | Risk Level |
|------------|-------------|------------|
| **Screen Capture** | Capture full screen, regions, or specific windows | Low |
| **Mouse Control** | Move, click, scroll, drag | High |
| **Keyboard Control** | Type text, press keys, hotkeys | High |
| **Process Control** | List, kill, spawn processes | Critical |
| **Memory Reading** | Read process memory (admin only) | Critical |
| **Audio Capture** | Record system audio, microphone | High |
| **Camera Capture** | Capture from webcams | High |
| **Text-to-Speech** | Make the computer speak | Low |
| **Network Scanning** | Port scans, packet capture | Critical |
| **Screen Recording** | Record video of screen | Medium |

### 🎨 **Modern Web UI**
- Dark theme with beautiful gradients
- Responsive design (works on desktop and tablet)
- Real-time system monitoring dashboard
- Live log streaming
- Toast notifications
- Modal dialogs for all operations

### 🔒 **Security & Safety**
- Path traversal protection
- Command injection prevention
- API key authentication
- Rate limiting
- Configurable auto-approval levels
- Blocked patterns for dangerous operations
- **Complete audit logging for extreme capabilities**
- Permission escalation required for dangerous operations

### 🔌 **Plugin System**
- Dynamic plugin loading
- Hot-reload support
- Install from URL or local files
- Hook system for extending functionality

## 🚀 Quick Start

### Prerequisites
- Python 3.10 or higher
- Windows, Linux, or macOS
- **Administrator/Root privileges (for extreme capabilities)**

### Installation

```bash
# Clone or download the repository
cd moldyspot

# Run setup
python start.py --setup

# Edit .env and add your API keys
# At minimum, add one of: OPENROUTER_API_KEY, ANTHROPIC_API_KEY, or OPENAI_API_KEY

# Start MoldySpot (normal mode)
python start.py

# Or with extreme capabilities (DANGEROUS!)
ENABLE_EXTREME=true python start.py
```

Or on Windows, simply double-click:
```
moldyspot.bat
```

Then open http://localhost:7345 in your browser.

## 🔥 Enabling Extreme Capabilities

### ⚠️ WARNING
Extreme capabilities give the AI **FULL CONTROL** over your system. This includes:
- Moving your mouse and clicking
- Typing on your keyboard
- Capturing your screen and webcam
- Recording audio
- Killing processes
- Scanning networks

**ONLY ENABLE IF:**
- You understand the security implications
- You trust the AI completely
- You're in an isolated environment
- You have admin privileges

### Configuration

Edit `.env`:

```env
# Enable extreme capabilities
ENABLE_EXTREME=true

# Control level:
# OBSERVE = Screen capture only (safest)
# INTERACT = Mouse and keyboard
# FULL = Everything including process injection
EXTREME_CONTROL_LEVEL=OBSERVE

# Restrict mouse to specific screen regions
EXTREME_ALLOWED_REGIONS=[[0,0,1920,1080]]

# Block dangerous key combinations
EXTREME_BLOCKED_KEYS=["alt+f4", "ctrl+alt+delete"]
```

### Permission Levels

| Level | Capabilities | Admin Required |
|-------|--------------|----------------|
| **OBSERVE** | Screen capture, window capture, find on screen | No |
| **INTERACT** | + Mouse control, keyboard typing | Yes |
| **FULL** | + Process kill, memory read, packet capture | Yes |

## 📖 Usage Guide

### Chat Interface
1. Open the web UI at http://localhost:7345
2. Type your message in the chat input
3. Press Enter to send (Shift+Enter for new line)
4. Toggle tools and knowledge base as needed

### Creating Agents
1. Click "Agent Management" in the sidebar
2. Click "Create Agent"
3. Configure name, type, model, and tools
4. Use the agent for specialized tasks

### Knowledge Bases
1. Go to "Knowledge Bases"
2. Click "New Knowledge Base"
3. Ingest documents (files or text)
4. Enable "Use Knowledge Base" in chat

### Code Editor
1. Navigate to files and click a file
2. Or go to "Code Editor" directly
3. Edit with syntax highlighting
4. Save changes back to disk

### System Monitor
1. Go to "System Monitor"
2. View real-time metrics
3. Watch live logs
4. Monitor model usage

### Extreme Controls (if enabled)

**Screen Capture:**
```bash
curl -X POST http://localhost:7345/api/extreme/screen/capture \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{"region": [0, 0, 1920, 1080]}'
```

**Mouse Control (Admin only):**
```bash
curl -X POST http://localhost:7345/api/extreme/mouse/move \
  -H "Authorization: Bearer YOUR_ADMIN_KEY" \
  -d '{"x": 500, "y": 300}'
```

**Process List:**
```bash
curl http://localhost:7345/api/extreme/processes \
  -H "Authorization: Bearer YOUR_API_KEY"
```

## ⚙️ Configuration

Edit `.env` file to configure:

```env
# Required: At least one API key
OPENROUTER_API_KEY=your-key-here
ANTHROPIC_API_KEY=your-key-here
OPENAI_API_KEY=your-key-here

# Security
MOLDYSPOT_API_KEY=your-secure-key
ADMIN_KEY=your-admin-key
FULL_PC_ACCESS=false
AUTO_APPROVE_READS=true

# Extreme (DANGER ZONE)
ENABLE_EXTREME=false
EXTREME_CONTROL_LEVEL=OBSERVE

# Network
HOST=0.0.0.0
PORT=7345
```

## 🔌 API Endpoints

### Chat
- `POST /api/chat` - Standard chat completion
- `POST /api/chat/stream` - Streaming chat (SSE)
- `WS /ws` - WebSocket for real-time chat

### Agents
- `POST /api/agents/create` - Create new agent
- `GET /api/agents` - List agents
- `POST /api/agents/{id}/run` - Run agent task
- `POST /api/agents/{id}/chat` - Chat with agent

### Tools
- `POST /api/tools/read_file` - Read file
- `POST /api/tools/write_file` - Write file
- `POST /api/tools/list_dir` - List directory
- `POST /api/tools/shell` - Execute shell command
- `POST /api/tools/search_files` - Search with grep

### Extreme (if enabled)
- `GET /api/extreme/status` - Check extreme capabilities status
- `POST /api/extreme/screen/capture` - Capture screen
- `POST /api/extreme/screen/window` - Capture window
- `POST /api/extreme/mouse/move` - Move mouse (admin)
- `POST /api/extreme/mouse/click` - Click mouse (admin)
- `POST /api/extreme/keyboard/type` - Type text (admin)
- `POST /api/extreme/keyboard/press` - Press key (admin)
- `GET /api/extreme/processes` - List processes
- `GET /api/extreme/processes/{pid}` - Process details
- `POST /api/extreme/processes/{pid}/kill` - Kill process (admin)
- `POST /api/extreme/processes/spawn` - Spawn process (admin)
- `POST /api/extreme/media/speak` - Text to speech
- `POST /api/extreme/media/beep` - Play beep
- `GET /api/extreme/network/connections` - Network connections
- `POST /api/extreme/network/ping` - Ping host
- `POST /api/extreme/network/portscan` - Port scan (admin)

See `/docs` for full API documentation.

## 🛡️ Security

MoldySpot includes multiple safety layers:

1. **Path Validation**: All file operations are checked against allowed paths
2. **Command Filtering**: Shell commands are validated against allowlists
3. **Rate Limiting**: Prevents API abuse
4. **Authentication**: API key required for all endpoints
5. **Auto-Approval**: Configurable levels of automation
6. **Extreme Capabilities**: Require explicit opt-in and admin key for dangerous operations
7. **Audit Logging**: Every extreme action is logged with full details

### Security Recommendations

- **Never** run with `ENABLE_EXTREME=true` on production systems
- Use strong, unique API keys
- Restrict network access with firewall rules
- Run in isolated environments when using extreme capabilities
- Regularly review audit logs
- Keep the system updated

## 🧩 Plugin Development

Create a plugin by adding a Python file to the `plugins/` directory:

```python
# plugins/my_plugin.py
NAME = "My Plugin"
VERSION = "1.0.0"
DESCRIPTION = "Does cool things"
AUTHOR = "Your Name"

ACTIONS = {
    'greet': lambda name: f"Hello, {name}!"
}

def on_hook(hook_name, context):
    if hook_name == 'before_chat':
        print(f"Chat starting: {context}")
```

## 🐳 Docker (Optional)

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 7345

CMD ["python", "start.py"]
```

## 🤝 Contributing

Contributions welcome! Areas to help:
- Additional LLM providers
- New tools and capabilities
- UI improvements
- Documentation
- Bug fixes

## ⚠️ Disclaimer

**EXTREME CAPABILITIES ARE PROVIDED AS-IS WITH NO WARRANTY.**

The developers are not responsible for:
- Data loss or corruption
- Unauthorized access to your system
- Damage caused by automated actions
- Network security violations
- Any other harm resulting from use of this software

**USE AT YOUR OWN RISK.**

## 📜 License

MIT License - See LICENSE file

## 🙏 Credits

- FastAPI - Web framework
- CodeMirror - Code editor
- Font Awesome - Icons
- PyAutoGUI - System automation
- OpenCV - Computer vision
- All the amazing LLM providers

---

**Made with ❤️ for the AI community**

*Warning: This is bleeding-edge software. Extreme capabilities can cause system damage. Use at your own risk.*
