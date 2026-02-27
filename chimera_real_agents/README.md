# CHIMERA REAL MULTI-AGENT SYSTEM v3.0

> **No edemoo. No mocks. This is the real thing.**

## What This Is

This is a **real** multi-agent system, replacing the edemoo (demo) components of Chimera v1 with actual working agents.

### What's Different from v1 (Edemoo)

| Feature | v1 (Edemoo) | v3 (Real) |
|---------|-------------|-----------|
| Agents | Mock UI only | Real subprocesses |
| Task Execution | Fake progress bars | Real execution |
| Communication | None | Agent Mesh message bus |
| Capabilities | Badges | Actual code execution |
| Results | Simulated | Real stdout/files |

### What's Different from v2 (Soul Engine)

Chimera v2 has:
- Soul Engine (emotions, identity)
- NMD Memory (long-context)
- Goal Orchestrator
- TWAG economics

**v3 adds:**
- Real agent processes (not just the main orchestrator)
- Agent-to-agent communication (Mesh)
- Capability-based task routing
- Load balancing across agents
- Real distributed execution

## Architecture

```
CHIMERA REAL MULTI-AGENT v3
│
├── Core
│   ├── MultiAgentOrchestrator    # Swarm commander
│   └── AgentWorker                 # Real agent process
│
├── Mesh
│   └── AgentMesh                   # Inter-agent messaging
│
├── Spawner
│   └── RealAgentSpawner            # Process lifecycle
│
└── API
    └── REST API                    # External interface
```

## Quick Start

### Interactive Mode

```bash
python -m chimera_real_agents
```

Commands:
- `status` - System status
- `agents` - List all agents
- `spawn shell,analyze` - Spawn new agent
- `shell ls -la` - Run shell command
- `review file.py` - Review code
- `exit` - Shutdown

### API Mode

```bash
python -m chimera_real_agents --api
```

Then access:
- `http://localhost:9001/` - API info
- `http://localhost:9001/agents` - List agents
- `http://localhost:9001/orchestrator/stats` - Stats

### Single Task

```bash
python -m chimera_real_agents --task 'shell:{"command":"ls"}'
```

## API Endpoints

### Agents
- `GET /agents` - List all agents
- `POST /agents/spawn` - Spawn new agent
- `GET /agents/{id}` - Get agent details
- `DELETE /agents/{id}` - Kill agent

### Tasks
- `GET /tasks` - List tasks
- `POST /tasks` - Submit task
- `GET /tasks/{id}` - Get task status
- `POST /tasks/{id}/result` - Get result

### Orchestrator
- `GET /orchestrator/stats` - Get statistics
- `POST /orchestrator/command` - Send command

## Agent Capabilities

Real agents can have these capabilities:

- `shell` - Execute shell commands
- `code_review` - Review code for issues
- `analyze` - Analyze directories/files
- `read_file` - Read file contents
- `write_file` - Write files
- `echo` - Test capability

## Task Types

### shell
```json
{
  "type": "shell",
  "payload": {
    "command": "ls -la",
    "cwd": "/tmp",
    "timeout": 60
  }
}
```

### code_review
```json
{
  "type": "code_review",
  "payload": {
    "file_path": "src/main.py"
  }
}
```

### analyze
```json
{
  "type": "analyze",
  "payload": {
    "path": "./src",
    "pattern": "*.py"
  }
}
```

## How It Works

1. **Orchestrator** starts and maintains agent pool
2. **Agents** run as independent subprocesses
3. **Mesh** handles agent discovery and messaging
4. **Tasks** are routed to agents by capability
5. **Results** are written to shared filesystem
6. **Monitor** collects results and updates status

## Integration with v2

The system integrates with Chimera v2's:
- Soul Engine (agent identity)
- NMD Memory (persistence)
- Goal Orchestrator (task planning)
- TWAG economics (spawn costs)

## File Structure

```
chimera_real_agents/
├── __init__.py
├── __main__.py              # CLI entry point
├── README.md
├── core/
│   ├── __init__.py
│   ├── orchestrator.py      # Multi-agent orchestrator
│   └── worker_agent.py      # Agent worker process
├── mesh/
│   ├── __init__.py
│   └── message_bus.py       # Inter-agent messaging
├── spawner/
│   ├── __init__.py
│   └── process_spawner.py   # Process management
└── api/
    ├── __init__.py
    └── server.py            # FastAPI server
```

## NO REFUNDS

> "Either outcome is acceptable."

This is real software executing real code. Use with caution.
