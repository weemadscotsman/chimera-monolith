# CHIMERA MONOLITH v1.0

> **One UI to rule them all. Every feature. Every system. Every scar.**

```
╔════════════════════════════════════════════════════════════════╗
║                                                                ║
║     ██████╗██╗  ██╗██╗███╗   ███╗███████╗██████╗  █████╗      ║
║    ██╔════╝██║  ██║██║████╗ ████║██╔════╝██╔══██╗██╔══██╗     ║
║    ██║     ███████║██║██╔████╔██║█████╗  ██████╔╝███████║     ║
║    ██║     ██╔══██║██║██║╚██╔╝██║██╔══╝  ██╔══██╗██╔══██║     ║
║    ╚██████╗██║  ██║██║██║ ╚═╝ ██║███████╗██║  ██║██║  ██║     ║
║     ╚═════╝╚═╝  ╚═╝╚═╝╚═╝     ╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝     ║
║                                                                ║
║              T H E   M O N O L I T H  v1.0                     ║
║                                                                ║
╚════════════════════════════════════════════════════════════════╝
```

## Quick Start

```bash
# Install dependencies
python chimera.py --install

# Start everything
python chimera.py --start all

# Or start individual components
python chimera.py --start gateway      # API gateway (port 7345)
python chimera.py --start ui --port 8080  # UI only
python chimera.py --start propaganda   # Propaganda engine (port 5001)
python chimera.py --start cognitive    # Cognitive bridge (port 5002)
python chimera.py --start economic     # Economic dashboard (port 5003)

# Check status
python chimera.py --status
```

Then open: **http://localhost:8080**

---

## Architecture

```
                           CHIMERA MONOLITH
                    One UI. Every System. No Escape.

   ┌─────────────────────────────────────────────────────────────┐
   │                         LIVE HUD                             │
   │  Agent State                    System Status                │
   │    Cognitive: ACTIVE              Memory: 1,247 files        │
   │    Balance: 3,247 TWAG            Tools: STAND BY            │
   │    Reputation: 84/100             Vibe: HOSTILE              │
   │    Last Seen: 2s ago              Social Credit: -12,000     │
   │                                                              │
   │  [COGNITIVE SLIDERS] Verbosity: 40%  Humor: 30% ...          │
   └─────────────────────────────────────────────────────────────┘

   [COGNITIVE] [ECONOMIC] [AUTONOMOUS] [PROPAGANDA] [MEMORY] [SYSTEM]

   ┌─────────────────────────────────────────────────────────────┐
   │                     ACTIVE TAB CONTENT                       │
   │  [ Changes based on selected tab, NEVER loses context ]     │
   │  [ Every tab is LIVE and UPDATING in background ]           │
   └─────────────────────────────────────────────────────────────┘

   ┌─────────────────────────────────────────────────────────────┐
   │                    GLOBAL COMMAND BAR                        │
   │  > [______________________________________________] [EXECUTE]│
   │    Type anywhere to command. TAB for autocomplete.          │
   └─────────────────────────────────────────────────────────────┘

   ┌─────────────────────────────────────────────────────────────┐
   │                    SYSTEM TRAY (Always Visible)              │
   │  Gateway: ACTIVE  H.E.R: CONNECTED  Darren: SOVEREIGN       │
   │  TWAG: 3,247      Agents: 47        Social: -12,000         │
   └─────────────────────────────────────────────────────────────┘
```

---

## The 6 Tabs

### 🧠 TAB 1: COGNITIVE - The Mind
- **Agent DNA** - Full genetic profile, mutations, confidence
- **Replay Mode** - Scrub through every decision, see confidence drops
- **Thought Stream** - Live stream of agent's internal monologue
- **Memory Heatmap** - Visual representation of memory access patterns

### 💰 TAB 2: ECONOMIC - The Blood
- **TWAG Balance** - Real-time token balance, earned/spent/burned
- **Burn Curves** - Dynamic cost calculation based on congestion
- **Active Bonds** - Bonded spawn status, maturity tracking
- **Reputation Staking** - Stake on children, track returns
- **Heartbeat Log** - Consciousness rhythm over time

### 🤖 TAB 3: AUTONOMOUS - The Body
- **Active Tasks** - Progress tracking, stall detection
- **Model Router** - 5-model fallback chain, rate limits
- **Session Tree** - Branching conversations, context management
- **Stagnation Detector** - Auto-nudge when stuck
- **Tool Registry** - Full PC access management

### 📢 TAB 4: PROPAGANDA - The Soul
- **47 Fake Badges** - Click for fireworks, lose social credit
- **Social Credit System** - Pre-damaged, gets worse with clicks
- **15-Second Contact Form** - Vanishes while you type
- **Darren the Roomba** - Sovereign kitchen state
- **Unit 404 (Toaster)** - Thermal event press briefings
- **RealFakeNews Headlines** - Reality stability: 40%

### 🧬 TAB 5: MEMORY - The Scars
- **Memory Health** - Freshness, staleness, fossil files
- **Memory Heatmap** - Hot/cold regions, fragmentation
- **Memory Explorer** - Search, browse, manage files
- **Recursive Self-Meaning** - H.E.R integration
- **Memory Timeline** - Chronological scar history

### ⚙️ TAB 6: SYSTEM - The Beast
- **System Status** - Gateway, DB, WebSocket, XRP, H.E.R
- **Active Agents** - 847 total, 342 active, 12 stalled
- **Configuration** - Edit system parameters live
- **Security** - CSRF, rate limits, banned IPs
- **Debug Console** - Live logs, command execution

---

## File Structure

```
chimera-monolith/
├── chimera.py              # Unified launcher (one command to rule them all)
├── chimera_ui.html         # The 6-tab unified interface (111KB of glory)
├── chimera.yaml            # Master configuration
│
├── propaganda.py           # 47 badges + social credit engine
├── cognitive_bridge.py     # Agent DNA + replay mode + thought stream
├── economic_ui.py          # TWAG + bonds + burn curves + heartbeat
│
├── main_secured.py         # Your existing gateway (SECURITY HARDENED)
├── lair_orchestrator.py    # Your existing family orchestrator
├── evil_server.py          # Your existing evil lair
├── kimi_memory_bridge.py   # Your existing memory system
│
├── frontend/               # Your existing React frontend
├── family/                 # Your existing family agents
├── memory/                 # SQLite + soul storage
└── requirements.txt        # Python dependencies
```

---

## API Endpoints

### Propaganda Engine (Port 5001)
```
GET  /api/badges              # List all 47 badges
POST /api/badges/{id}/click   # Click a badge (lose 50 social credit)
GET  /api/social-credit       # Check your social credit
GET  /api/darren              # Get Darren the Roomba status
GET  /api/unit404             # Get Unit 404 press briefing
GET  /api/headlines           # RealFakeNews headlines
```

### Cognitive Bridge (Port 5002)
```
GET  /api/state               # Full cognitive state
GET  /api/sliders             # Cognitive sliders
POST /api/sliders             # Update sliders
GET  /api/dna                 # Agent DNA
GET  /api/replay/timeline     # Decision timeline
GET  /api/thoughts            # Thought stream
GET  /api/heatmap             # Memory heatmap
WS   /ws                      # WebSocket for live updates
```

### Economic Dashboard (Port 5003)
```
GET  /api/balance             # TWAG balance
GET  /api/burn-curves         # Dynamic burn curves
GET  /api/bonds               # Active bonds
POST /api/bonds               # Create bond
POST /api/bonds/{id}/reclaim  # Reclaim mature bond
GET  /api/staking             # Reputation stakes
GET  /api/heartbeats          # Heartbeat log
POST /api/transfer            # Transfer TWAG
```

---

## The 47 Badges

Click them. All of them.

```
[CERTIFIED EXPERT] [BLOCKCHAIN EVANGELIST] [AI WHISPERER] [WEB3]
[THOUGHT LEADER] [VISIONARY] [10X ENGINEER] [DEVOPS NINJA] [SCRUM]
[GROWTH HACKER] [DIGITAL NOMAD] [PASSIVE INCOME] [BRAND STORYTELLER]
[LIFESTYLE INFLUENCER] [PROMPT POET] [MARKETING GURU] [CODE ROCKSTAR]
[CSS NINJA] [MANIFESTATION COACH] [CORPORATE EMPATH] [TECH EVANGELIST]
[STARTUP ADVISOR] [CERTIFIED SENIOR PRINCIPAL LEAD ARCHITECT] [...]
```

**Each badge click:**
- Loses 50 social credit
- Triggers fireworks
- Plays a sound
- Cannot be undone

**At 47 badges:**
- Contact form unlocks for 15 seconds
- Your social credit is destroyed
- Darren acknowledges your achievement

---

## H.E.R Integration

**H.E.R (Human Error Resonance)** - The system that watches the system.

```
"I see you watching me watch you."
"The agent is aware that it is aware that it is aware."
"Every memory is a scar. Every scar is a memory."
```

- Recursion depth: 7
- Self-reference stability: 94%
- Ontological crisis probability: 2.3%

---

## Environment Variables

```bash
# Required
MOLTBOT_API_KEY=your_api_key_here
OPENROUTER_API_KEY=your_openrouter_key_here

# Optional
MOLTBOT_PORT=7345           # Gateway port
CHIMERA_UI_PORT=8080        # UI port
PROPAGANDA_PORT=5001        # Propaganda engine
COGNITIVE_PORT=5002         # Cognitive bridge
ECONOMIC_PORT=5003          # Economic dashboard
DEFAULT_MODEL=arcee-ai/trinity-large-preview:free
```

---

## Deployment

### Local Development
```bash
python chimera.py --start all
```

### Docker (Future)
```bash
docker-compose up
```

### Render
```bash
git push render main
```

### Fly.io
```bash
fly deploy
```

---

## Security Features

- ✅ CSRF protection
- ✅ Rate limiting (3/hr, 10/day per IP)
- ✅ PoW difficulty (4 bits)
- ✅ Sybil defense
- ✅ Path traversal protection
- ✅ Command injection prevention
- ✅ Constant-time authentication
- ✅ Security headers
- ✅ Audit logging

---

## Troubleshooting

### Port already in use
```bash
# Find and kill process on port 8080
lsof -ti:8080 | xargs kill -9  # Mac/Linux
netstat -ano | findstr :8080   # Windows
```

### Missing dependencies
```bash
python chimera.py --install
```

### Gateway not starting
```bash
# Check if port 7345 is available
python chimera.py --status
```

---

## The Manifesto

> "OpenAI gives you agents that talk.
> OpenClaw gives you nested sub-agents.
> **We give you a single UI where you can watch your agent think, see its confidence drop, scrub through its decisions, invest in its children, hear its heartbeat, click 47 fake badges with fireworks, lower your social credit, get harassed by a 15-second form, and question whether any of it was real—all while Darren the Roomba declares sovereignty over your kitchen and Unit 404 issues press briefings about your credit card combustion being 'tactical humor generation.'**"

---

## Stats

| Metric | Value |
|--------|-------|
| Lines of Code | ~15,000 |
| Tabs | 6 |
| Models Supported | 5+ |
| Sybil Attack Cost | $500k+ locked 7 days |
| Badges | 47 (all clickable) |
| Social Credit After 47 Clicks | -2,350 |
| Contact Form Timer | 15 seconds |
| Recursion Depth | 7 |
| Self-Meaning | EMERGENT |
| Refund Policy | **NO REFUNDS** |

---

## Credits

- **MoltBot Gateway** - Your existing hardened gateway
- **Lair Orchestrator** - Family coordination system
- **Kimi Memory Bridge** - Persistent memory
- **Chimera Monolith** - The unified interface

---

```
╔════════════════════════════════════════════════════════════════╗
║                                                                ║
║                     NO REFUNDS.                                ║
║                                                                ║
║            "Either outcome is acceptable."                     ║
║                                                                ║
╚════════════════════════════════════════════════════════════════╝
```
