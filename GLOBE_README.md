# CHIMERA GLOBE VISUALIZATION

**Watch your agents travel across the planet as they complete tasks.**

---

## Overview

The Globe Visualization is a 3D procedural planet where agents are visualized as travelers journeying across the surface. Each task becomes a journey - you can watch agents move from point to point as they work.

---

## Features

### 3D Procedural Planet
- **Terrain Generation**: Perlin noise-based terrain with multiple octaves
- **Biomes**: Deep ocean, shallow water, beaches, grasslands, forests, mountains, snow caps
- **Day/Night Cycle**: Dynamic lighting with sunset/sunrise colors
- **Atmosphere**: Glowing atmospheric scattering effect
- **Starfield**: Twinkling background stars

### Agent Visualization
- **Travel Animation**: Agents move along paths on the planet surface
- **Color Coding**: Each agent has a unique color
- **Trail Effects**: Agents leave glowing trails showing their path
- **Status Indicators**: 
  - 🟡 Yellow = Traveling (working on task)
  - 🟢 Green = Waiting (idle)
  - 🔵 Blue = Completed (task done)

### Real-time Updates
- **WebSocket Connection**: Live updates from Control Center
- **Task Mapping**: Real tasks become visual journeys
- **Progress Tracking**: See task completion percentage

---

## Quick Start

### Option 1: Unified Launcher (Recommended)
```bash
python start_chimera_unified.py
```

This starts both servers:
- Control Center: http://localhost:8080
- Globe: http://localhost:8090

### Option 2: Start Separately

Terminal 1 - Control Center:
```bash
python chimera_control_center.py --port 8080
```

Terminal 2 - Globe Server:
```bash
python globe_server.py --port 8090 --control-center ws://localhost:8080/ws
```

### Option 3: Standalone Globe
```bash
python globe_server.py --standalone --port 8090
```

---

## How It Works

### Task → Journey Mapping

When an agent starts a task in the Control Center:

1. **Task Received**: `shell ls -la` submitted
2. **Journey Created**: Random path generated on globe surface
3. **Agent Travels**: Visual agent moves along the path
4. **Progress Updates**: Position updates as task progresses
5. **Completion**: Agent reaches destination, task completes

### Journey Characteristics by Task Type

| Task Type | Speed | Waypoints | Description |
|-----------|-------|-----------|-------------|
| `shell` | Fast | 3 | Quick commands, short journey |
| `code_review` | Medium | 5 | Analysis takes time |
| `ai_code` | Medium | 6 | AI generation, longer path |
| `ai_review` | Medium | 5 | AI analysis |
| `ai_think` | Slow | 7 | Deep thinking, longest path |
| `analyze` | Medium-Fast | 4 | Directory scanning |
| `read_file` | Fast | 2 | Quick file read |
| `write_file` | Fast | 2 | Quick file write |

---

## Controls

### Planet Controls
- **Terrain Roughness**: Change mountain height
- **Sea Level**: Adjust ocean coverage
- **Rotation Speed**: Spin the planet
- **Day/Night Cycle**: Speed up/slow down time
- **Regenerate Planet**: Create new random terrain

### Shading Modes
- **Height**: Color by elevation (ocean → snow)
- **Temp**: Color by latitude (poles cold, equator hot)
- **Humidity**: Color by moisture patterns

### View Controls
- **Left Click + Drag**: Rotate camera
- **Right Click + Drag**: Pan camera
- **Scroll**: Zoom in/out

---

## API Endpoints

### Globe Server API

```bash
# Get all agents on globe
GET /globe/agents

# Get specific agent
GET /globe/agents/{agent_id}

# Start a journey
POST /globe/journeys/start
Body: {
  "agent_id": "agent_123",
  "task_id": "task_456",
  "task_type": "shell"
}

# Complete a journey
POST /globe/journeys/{task_id}/complete

# Fail a journey
POST /globe/journeys/{task_id}/fail

# Reset agent
POST /globe/agents/{agent_id}/reset
```

### WebSocket Protocol

**Connect:**
```javascript
const ws = new WebSocket('ws://localhost:8090/ws');
```

**Messages:**

Client → Server:
```javascript
// Ping
{ "type": "PING" }

// Start journey
{ 
  "type": "START_JOURNEY",
  "agent_id": "agent_123",
  "task_id": "task_456",
  "task_type": "shell"
}

// Complete journey
{ "type": "COMPLETE_JOURNEY", "task_id": "task_456" }

// Register agent
{
  "type": "REGISTER_AGENT",
  "agent_id": "agent_123",
  "name": "ShellMaster",
  "capabilities": ["shell", "analyze"]
}
```

Server → Client:
```javascript
// Initial state
{
  "type": "INIT",
  "agents": [...]
}

// Journey started
{
  "type": "AGENT_JOURNEY_STARTED",
  "agent": { ... },
  "task_id": "task_456",
  "task_type": "shell"
}

// Position updates (10 FPS)
{
  "type": "AGENT_POSITIONS",
  "positions": {
    "agent_123": {
      "step": 2,
      "progress": 0.5,
      "state": "traveling",
      "position": { "x": 1.2, "y": 3.4, "z": 5.6 }
    }
  }
}

// Journey completed
{
  "type": "AGENT_JOURNEY_COMPLETED",
  "agent_id": "agent_123",
  "task_id": "task_456"
}
```

---

## Integration with Control Center

The Globe automatically connects to the Control Center via WebSocket to:

1. **Receive Agent Spawns**: When you spawn an agent in Control Center, it appears on the globe
2. **Track Tasks**: When you submit a task, the agent starts traveling
3. **Monitor Progress**: Real-time position updates as tasks execute
4. **Handle Completions**: Agents finish their journey when tasks complete

### Data Flow

```
Control Center          Globe Server           Browser
     |                       |                    |
     |-- AGENT_SPAWNED ----->|                    |
     |                       |-- WebSocket ----->|
     |                       |                    | (Agent appears)
     |                       |                    |
     |-- TASK_STARTED ------>|                    |
     |                       |-- WebSocket ----->|
     |                       |                    | (Journey starts)
     |                       |                    |
     |                       |<-- Position Updates|
     |                       |-- WebSocket ----->|
     |                       |                    | (Agent moves)
     |                       |                    |
     |-- TASK_COMPLETED ---->|                    |
     |                       |-- WebSocket ----->|
     |                       |                    | (Journey ends)
```

---

## File Structure

```
moldyspot/
├── globe_server.py              # Main globe server
├── globe_integration.py         # Integration module
├── globe_visualization.html     # 3D visualization UI
├── GLOBE_README.md             # This file
│
├── start_chimera_unified.py    # Unified launcher
├── chimera_control_center.py   # Control Center
└── ...
```

---

## Customization

### Change Agent Colors

Edit `globe_integration.py`:
```python
AGENT_COLORS = [
    "#ff6b6b", "#4ecdc4", "#ffd93d", "#6bcb77",
    # Add your colors here
]
```

### Change Journey Speeds

Edit `TASK_JOURNEY_CONFIG` in `globe_integration.py`:
```python
TASK_JOURNEY_CONFIG = {
    "shell": {"speed": 0.8, "waypoints": 3, "color_offset": 0},
    "your_task": {"speed": 0.5, "waypoints": 5, "color_offset": 0},
}
```

### Change Planet Appearance

Edit `globe_visualization.html`:
- Planet radius: `const planetRadius = 5;`
- Terrain octaves: `noise.fbm(nx * 2, ny * 2, nz * 2, 6, 2, 0.5)`
- Colors: Edit the shader in `getHeightColor()`

---

## Troubleshooting

### Globe not connecting to Control Center
```bash
# Check Control Center is running
curl http://localhost:8080/api/status

# Check Globe server logs
python globe_server.py --port 8090
```

### Agents not appearing
- Check browser console for WebSocket errors
- Verify Control Center has spawned agents
- Try refreshing the globe page

### Performance issues
- Reduce planet segments: Change `6` to `5` or `4` in `IcosahedronGeometry`
- Disable atmosphere: Comment out `createAtmosphere()`
- Reduce star count: Change `3000` to `1000` in `createStars()`

---

## Browser Compatibility

- Chrome/Edge: ✅ Full support
- Firefox: ✅ Full support
- Safari: ✅ Full support (WebGL 2.0)
- Mobile: ⚠️ Limited (performance)

---

## Next Steps

1. **Start the system**:
   ```bash
   python start_chimera_unified.py
   ```

2. **Open both URLs**:
   - Control Center: http://localhost:8080
   - Globe: http://localhost:8090

3. **Spawn agents** in Control Center

4. **Submit tasks** and watch them travel!

5. **Try different views**:
   - Height mode for terrain
   - Temp mode for climate zones
   - Humidity for moisture patterns

---

## Screenshots

```
[Planet with agents traveling]
[Day/night cycle]
[Different shading modes]
```

---

**NO REFUNDS.**

> "Either outcome is acceptable."

Watch your agents conquer the planet, one task at a time.
