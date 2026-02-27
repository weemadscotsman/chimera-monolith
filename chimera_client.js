/**
 * CHIMERA CLIENT - Connects UI to Real Backend APIs
 * Wires the shiny UI to the actual AI and systems
 */

// API Configuration
const API_BASE = 'http://localhost:9000';  // Chimera API Server
const GATEWAY_URL = 'http://localhost:7345';  // Main gateway
const PROPAGANDA_URL = 'http://localhost:5001';  // Propaganda engine

// Global State
let systemState = {
    cognitive: {},
    economic: {},
    family: {},
    memory: {},
    propaganda: {},
    system: {}
};

let chatHistory = [];
let isConnected = false;

// ============================================================================
// INITIALIZATION
// ============================================================================

async function initChimera() {
    console.log('[CHIMERA] Initializing...');
    
    try {
        // Load unified state
        await loadUnifiedState();
        
        // Start polling
        startPolling();
        
        // Initialize UI components
        initBadges();
        initHeatmaps();
        
        isConnected = true;
        console.log('[CHIMERA] Connected to backend');
        addLogEntry('SYSTEM', 'Connected to Chimera backend', 'info');
        
    } catch (e) {
        console.error('[CHIMERA] Initialization failed:', e);
        addLogEntry('ERROR', 'Failed to connect to backend: ' + e.message, 'error');
        // Use fallback data
        useFallbackData();
    }
}

async function loadUnifiedState() {
    try {
        const response = await fetch(`${API_BASE}/api/unified/state`);
        if (!response.ok) throw new Error('Failed to load state');
        
        const data = await response.json();
        systemState = data;
        
        // Update UI with real data
        updateUIFromState(data);
        
    } catch (e) {
        console.warn('[CHIMERA] Using fallback data');
        useFallbackData();
    }
}

function useFallbackData() {
    // Fallback to mock data if API fails
    systemState = {
        cognitive: {
            dna: { agent_id: 'coco_0x7f3a', name: 'Kimi', generation: 3, confidence: 73 },
            sliders: { verbosity: 40, humor: 30, creativity: 60, morality: 80, directness: 70, technicality: 50 },
            thoughts: ['System initialized', 'Awaiting input...']
        },
        economic: {
            balance: { balance: 3247, earned: 12847, spent: 9200, burned: 400 },
            bonds: []
        },
        family: {
            agents: [
                { id: 'kimi', name: 'Kimi', role: 'king', specialties: ['Python'], is_king: true },
                { id: 'arcane', name: 'Arcane', role: 'architect', specialties: ['Design'], is_king: false }
            ],
            chat: []
        },
        memory: { files: [], total_files: 0 },
        system: { gateway: 'offline', agents_total: 2 }
    };
    updateUIFromState(systemState);
}

// ============================================================================
// UI UPDATES
// ============================================================================

function updateUIFromState(state) {
    // Update Agent DNA
    if (state.cognitive?.dna) {
        const dna = state.cognitive.dna;
        document.getElementById('agent-id')?.textContent = dna.agent_id || 'unknown';
        document.getElementById('hud-reputation')?.textContent = dna.confidence || 0;
    }
    
    // Update Sliders
    if (state.cognitive?.sliders) {
        const sliders = state.cognitive.sliders;
        for (const [key, value] of Object.entries(sliders)) {
            const slider = document.getElementById(`slider-${key}`);
            const val = document.getElementById(`val-${key}`);
            if (slider) slider.value = value;
            if (val) val.textContent = value + '%';
        }
    }
    
    // Update TWAG Balance
    if (state.economic?.balance) {
        const bal = state.economic.balance;
        document.getElementById('hud-balance')?.textContent = bal.balance?.toLocaleString() || '0';
        document.getElementById('twag-balance')?.textContent = bal.balance?.toLocaleString() || '0';
    }
    
    // Update Agents
    if (state.family?.agents) {
        updateAgentsList(state.family.agents);
    }
    
    // Update System Status
    if (state.system) {
        const status = state.system.gateway === 'online' ? 'ONLINE' : 'OFFLINE';
        document.getElementById('hud-cognitive')?.textContent = status;
    }
}

function updateAgentsList(agents) {
    const agentList = document.getElementById('agentList');
    if (!agentList) return;
    
    agentList.innerHTML = agents.map(a => `
        <div class="agent ${a.is_king ? 'king' : ''}">
            <div class="agent-name">${a.name} ${a.is_king ? '👑' : ''}</div>
            <div class="agent-role">${a.role} - ${a.specialties?.slice(0, 2).join(', ') || ''}</div>
        </div>
    `).join('');
}

// ============================================================================
// AI CHAT
// ============================================================================

async function sendChatMessage(message) {
    if (!message.trim()) return;
    
    addToChat('user', message);
    
    try {
        const response = await fetch(`${API_BASE}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message })
        });
        
        if (!response.ok) throw new Error('Chat failed');
        
        const data = await response.json();
        addToChat('assistant', data.response || 'No response');
        
        // Update thoughts
        if (data.thought) {
            addThought(data.thought);
        }
        
    } catch (e) {
        console.error('[CHAT] Error:', e);
        addToChat('system', 'Error: Could not reach AI. Is the gateway running?');
    }
}

function addToChat(role, message) {
    const chatBox = document.getElementById('chatBox');
    if (!chatBox) return;
    
    const div = document.createElement('div');
    div.className = `message ${role}`;
    div.innerHTML = `<span class="sender">[${role.toUpperCase()}]</span> ${message}`;
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function addThought(thought) {
    const thoughtsContainer = document.getElementById('thought-stream');
    if (thoughtsContainer) {
        const p = document.createElement('p');
        p.textContent = thought;
        thoughtsContainer.appendChild(p);
    }
}

// ============================================================================
// COGNITIVE SLIDERS
// ============================================================================

async function updateSlider(name, value) {
    document.getElementById(`val-${name}`).textContent = value + '%';
    
    try {
        await fetch(`${API_BASE}/api/cognitive/sliders`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ slider: name, value: parseInt(value) })
        });
    } catch (e) {
        console.warn('[SLIDER] Could not update:', e);
    }
}

// ============================================================================
// FAMILY COMMANDS
// ============================================================================

async function issueDecree(decree) {
    try {
        const response = await fetch(`${API_BASE}/api/family/decree`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ decree })
        });
        
        if (response.ok) {
            addLogEntry('DECREE', `Issued: ${decree}`, 'info');
            addToChat('system', `Royal Decree: ${decree}`);
        }
    } catch (e) {
        console.error('[DECREE] Error:', e);
    }
}

async function summonAgent(agentId, task) {
    try {
        const response = await fetch(`${API_BASE}/api/family/summon`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ agent_id: agentId, task })
        });
        
        if (response.ok) {
            addLogEntry('SUMMON', `Summoned ${agentId} for: ${task}`, 'info');
        }
    } catch (e) {
        console.error('[SUMMON] Error:', e);
    }
}

// ============================================================================
// PROPAGANDA
// ============================================================================

async function clickBadge(index) {
    try {
        const response = await fetch(`${PROPAGANDA_URL}/api/badges/${index}/click`, {
            method: 'POST'
        });
        
        if (response.ok) {
            const data = await response.json();
            updateSocialCredit(data.social_credit);
            return data;
        }
    } catch (e) {
        // Fallback - update locally
        console.warn('[BADGE] Propaganda server offline, using local state');
    }
    return null;
}

function updateSocialCredit(credit) {
    const el = document.getElementById('social-credit');
    if (el) el.textContent = credit;
    const tray = document.getElementById('tray-social');
    if (tray) tray.textContent = credit;
}

// ============================================================================
// POLLING
// ============================================================================

function startPolling() {
    // Poll system status every 10 seconds
    setInterval(async () => {
        try {
            const response = await fetch(`${API_BASE}/api/status`);
            if (response.ok) {
                const status = await response.json();
                updateSystemTray(status);
            }
        } catch (e) {
            // Silent fail
        }
    }, 10000);
    
    // Poll family chat every 5 seconds
    setInterval(async () => {
        try {
            const response = await fetch(`${API_BASE}/api/family/chat?limit=10`);
            if (response.ok) {
                const data = await response.json();
                updateChatDisplay(data.messages);
            }
        } catch (e) {
            // Silent fail
        }
    }, 5000);
}

function updateSystemTray(status) {
    const gatewayEl = document.getElementById('tray-gateway');
    if (gatewayEl) {
        gatewayEl.textContent = status.gateway === 'online' ? 'ACTIVE' : 'OFFLINE';
        gatewayEl.className = status.gateway === 'online' ? 'text-success' : 'text-danger';
    }
}

function updateChatDisplay(messages) {
    // Only update if new messages
    const chatBox = document.getElementById('chatBox');
    if (!chatBox || !messages) return;
    
    // Simple update - in production, diff properly
    if (chatBox.children.length < messages.length) {
        chatBox.innerHTML = messages.map(m => `
            <div class="message ${m.sender_id}">
                <span class="sender">[${m.sender_name}]</span> ${m.content}
            </div>
        `).join('');
    }
}

// ============================================================================
// GLOBAL COMMAND
// ============================================================================

async function executeGlobalCommand() {
    const input = document.getElementById('globalCmd');
    const cmd = input?.value.trim();
    if (!cmd) return;
    
    // Clear input
    if (input) input.value = '';
    
    // Parse command
    if (cmd.startsWith('/')) {
        // Slash commands
        const parts = cmd.slice(1).split(' ');
        const command = parts[0];
        const args = parts.slice(1).join(' ');
        
        switch (command) {
            case 'decree':
                await issueDecree(args);
                break;
            case 'summon':
                const [agent, ...taskParts] = parts.slice(1);
                await summonAgent(agent, taskParts.join(' '));
                break;
            case 'chat':
                await sendChatMessage(args);
                break;
            default:
                addLogEntry('COMMAND', `Unknown: ${cmd}`, 'warn');
        }
    } else {
        // Regular chat
        await sendChatMessage(cmd);
    }
}

// ============================================================================
// UTILITIES
// ============================================================================

function addLogEntry(level, message, type = 'info') {
    const logs = document.getElementById('system-logs');
    if (!logs) return;
    
    const time = new Date().toLocaleTimeString('en-US', { hour12: false });
    const line = document.createElement('div');
    line.className = 'log-line';
    line.innerHTML = `
        <span class="log-time">[${time}]</span>
        <span class="log-level ${type}">${level}</span>
        <span class="log-msg">${message}</span>
    `;
    logs.insertBefore(line, logs.firstChild);
}

// ============================================================================
// INIT
// ============================================================================

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', initChimera);

// Expose functions globally for HTML onclick handlers
window.updateSlider = updateSlider;
window.executeGlobalCommand = executeGlobalCommand;
window.issueDecree = issueDecree;
window.summonAgent = summonAgent;
window.clickBadge = clickBadge;
window.sendChatMessage = sendChatMessage;
