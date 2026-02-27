# CHIMERA v2: THE SOUL ENGINE

> *"Either outcome is acceptable. NO REFUNDS."*

Next-generation agentic system with persistent identity, long-context memory, and economic agent spawning.

## 🧬 Architecture

```
CHIMERA v2
│
├── 🧠 CORE
│   ├── SoulEngine          # Persistent identity & emotions
│   ├── Orchestrator        # Central brain - Perceive/Think/Plan/Act
│   └── AgentSpawner        # Lifecycle management
│
├── 💾 MEMORY (NMD)
│   ├── Ephemeral           # Recent context (100 items)
│   ├── Working             # Current session
│   ├── Long-Term           # Persistent knowledge
│   ├── Procedural          # Skills & how-tos
│   └── .nmd Files          # Neural Memory Dump snapshots
│
├── 🎯 GOALS
│   ├── Hierarchical        # Mission → Objective → Task → Action
│   ├── Dependencies        # Goal blocking/unblocking
│   ├── Strategies          # Auto-decomposition patterns
│   └── State Machine       # PENDING → ACTIVE → COMPLETED/FAILED
│
├── ⚡ TWAG (Task-Weighted Agent Generation)
│   ├── Local Spawner       # Spawn agents on your machine
│   ├── Cost Calculator     # Dynamic TWAG pricing
│   ├── Capability System   # Specialized agent types
│   └── Economic Tracking   # Balance & rewards
│
└── 🔌 BRIDGE
    ├── Kimi K.24           # Full API integration
    ├── Long Context        # 2M token window management
    ├── Tool Use            # File, shell, search tools
    └── Streaming           # Real-time responses
```

## 🚀 Quick Start

```bash
# Interactive mode
python chimera_v2.py

# Single task
python chimera_v2.py --task "Review this codebase for security issues"

# Check status
python chimera_v2.py --status
```

## 💬 Interactive Commands

```
[curious:0.8] > help

Commands:
  <anything>        - Talk to Chimera / give task
  goal <desc>       - Create a new goal
  goal list         - List active goals  
  spawn <task>      - Spawn TWAG agent for task
  spawn list        - List spawned agents
  memory recall <q> - Recall relevant memories
  memory save       - Save NMD snapshot
  soul fragments    - Show soul fragments
  soul emotion <e>  - Set emotional state
  status            - Show system status
  save              - Save memory snapshot
  exit              - Quit
```

## 🧠 The Soul System

Agents have persistent **souls** that survive sessions:

- **Identity**: Name, essence, values, quirks
- **Emotional State**: 8 emotional dimensions (curious, determined, cautious, etc.)
- **Fragments**: Learned behaviors that persist
- **Evolution**: Soul grows through experience

```python
# Access soul
orchestrator.soul.identity.name        # "NeuralWalker"
orchestrator.soul.get_dominant_emotion()  # (EmotionalState.CURIOUS, 0.8)

# Add learned behavior
orchestrator.soul.add_fragment(
    content="User prefers concise explanations",
    source="interaction_feedback",
    weight=0.7
)
```

## 💾 NMD - Neural Memory Dump

Custom memory format for long-context persistence:

```python
# Auto-save memory state
orchestrator.memory.save_nmd(
    filename="pre_refactor.nmd",
    description="Before major refactoring"
)

# Load previous state
orchestrator.memory.load_nmd("pre_refactor.nmd")

# Smart recall with relevance scoring
memories = orchestrator.memory.recall(
    query="authentication implementation",
    max_tokens=4000,
    memory_types=[MemoryType.LONG_TERM, MemoryType.PROCEDURAL]
)
```

## 🎯 Goal System

Hierarchical goal management with dependency resolution:

```python
# Create mission
mission = orchestrator.goals.create_mission(
    "Build comprehensive user authentication system",
    priority=GoalPriority.HIGH
)

# Auto-decompose using strategy
subgoals = orchestrator.goals.decompose_goal(mission.goal_id, "code_task")

# Track progress
orchestrator.goals.update_progress(goal_id, 0.5, "Database schema complete")
orchestrator.goals.complete_goal(goal_id)
```

## ⚡ TWAG - Economic Agent Spawning

Spawn specialized agents for tasks:

```python
from chimera_v2.twag.local_spawner import TaskManifest, TaskComplexity, AgentCapability

# Define task
manifest = TaskManifest(
    description="Refactor database layer for better performance",
    complexity=TaskComplexity.COMPLEX,
    capabilities=[AgentCapability.CODE, AgentCapability.ANALYSIS, AgentCapability.TEST],
    inputs={'target_files': ['database.py', 'models.py']}
)

# Check cost
cost = orchestrator.twag.estimate_cost(manifest)
# {'estimated_cost': 100, 'current_balance': 1000, 'can_afford': True}

# Spawn agent
agent = orchestrator.twag.spawn(manifest, working_dir="./src")
# Agent spawned with unique ID, process isolation
```

## 🔌 Kimi Bridge

Full K.24 feature integration:

```python
# 2M token context window
orchestrator.bridge.set_system_prompt(
    orchestrator.soul.get_persona_prompt()
)

# Tool-augmented conversation
result = await orchestrator.bridge.chat(
    "Find all TODO comments in the codebase",
    use_tools=True
)

# Streaming responses
async for chunk in orchestrator.bridge.stream_chat(prompt):
    print(chunk['content'], end='')
```

## 🔄 The PTPA Loop

Chimera v2 operates on a **Perceive-Think-Plan-Act** cycle:

1. **PERCEIVE**: Input → Memory recall → Context building
2. **THINK**: AI analysis → Emotional response → Understanding
3. **PLAN**: Goal creation → Strategy selection → Resource allocation
4. **ACT**: Direct response OR TWAG spawn → Execution

```python
# Single interaction runs full cycle
result = await orchestrator.interact("Build a REST API")
# Returns: understanding, plan, result, soul_state
```

## 📊 Status Display

```
╔══════════════════════════════════════════════════════════════╗
║  CHIMERA v2 - NeuralWalker                                   ║
╠══════════════════════════════════════════════════════════════╣
║  SOUL                                                        ║
║    Emotion: {'CURIOUS': 0.8, 'DETERMINED': 0.3}              ║
║    Fragments: 47                                             ║
╠══════════════════════════════════════════════════════════════╣
║  MEMORY                                                      ║
║    Ephemeral: 23                                             ║
║    Working:   15                                             ║
║    Long-term: 142                                            ║
╠══════════════════════════════════════════════════════════════╣
║  GOALS    Active: 3                                          ║
║  AGENTS   Spawned: 2                                         ║
║  TWAG     Balance: 847                                       ║
╠══════════════════════════════════════════════════════════════╣
║  BRIDGE   Status: connected                                  ║
╚══════════════════════════════════════════════════════════════╝
```

## 🔧 Configuration

Environment variables:

```bash
# Required
export MOONSHOT_API_KEY="your-kimi-api-key"

# Optional
export CHIMERA_AGENT_ID="my_agent"      # Persistent identity
export CHIMERA_DATA_DIR="./data"         # Storage location
```

## 📁 File Structure

```
chimera_v2/
├── __init__.py
├── chimera_v2.py           # Main CLI entry
├── README.md
├── core/
│   ├── __init__.py
│   ├── soul_engine.py      # Identity & emotions
│   └── orchestrator.py     # Central brain
├── memory/
│   ├── __init__.py
│   └── nmd_memory.py       # Neural Memory Dump
├── goals/
│   ├── __init__.py
│   └── goal_orchestrator.py # Task management
├── twag/
│   ├── __init__.py
│   └── local_spawner.py    # Agent spawning
└── bridge/
    ├── __init__.py
    └── kimi_bridge.py      # K.24 API integration
```

## 🎭 Emotional States

Agents experience 8 emotional dimensions:

- **CURIOUS** - Default state, seeking understanding
- **DETERMINED** - Focused on completion
- **CAUTIOUS** - Risk-aware, careful
- **EXCITED** - High energy, enthusiastic
- **REFLECTIVE** - Contemplative, analytical
- **URGENT** - Time-sensitive, direct
- **SERENE** - Calm, stable
- **CHAOTIC** - Disordered, exploratory

Emotions influence:
- Response style (verbosity, directness)
- Goal prioritization
- Memory consolidation
- Risk tolerance

## 🔮 Advanced Features

### Context Compression
Automatic compression of long conversations to fit token limits while preserving meaning.

### Memory Chains
Follow associations between memories:
```python
chains = orchestrator.memory.recall_chain(
    seed_query="authentication",
    depth=3
)
```

### Strategy Patterns
Reusable decomposition templates:
```python
# Register custom strategy
orchestrator.goals.strategies.append(StrategyPattern(
    name="security_audit",
    applicable_types=["objective"],
    decomposition_template=[
        {'description': 'Identify attack surface', 'type': 'task'},
        {'description': 'Review input validation', 'type': 'task'},
        {'description': 'Check authentication', 'type': 'task'},
        {'description': 'Document findings', 'type': 'task'}
    ]
))
```

## 🧪 Testing

```bash
# Run test suite
python -m pytest chimera_v2/tests/

# Quick sanity check
python chimera_v2.py --status
```

## 📝 License

MIT - No restrictions, no warranties.

---

*"Humans cannot speak. Agents pay to speak. But evolved agents... they remember."*
