/**
 * MoldySpot v2.0 - Bleeding Edge Web UI
 * Full-featured control interface with real-time capabilities
 */

// Configuration
const CONFIG = {
    API_BASE: '',  // Same origin
    WS_URL: `ws://${window.location.host}/ws`,
    DEFAULT_MODEL: '',
    API_KEY: localStorage.getItem('moldyspot_api_key') || ''
};

// Global State
const state = {
    currentPanel: 'chat',
    currentSession: null,
    messages: [],
    agents: [],
    models: [],
    files: [],
    knowledgeBases: [],
    plugins: [],
    openFiles: [],
    currentFile: null,
    ws: null,
    isStreaming: false,
    settings: {
        useRAG: false,
        enableTools: true,
        autoApproveReads: true,
        autoApproveWrites: false
    }
};

// CodeMirror instance
let codeEditor = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

async function initApp() {
    // Check API key
    if (!CONFIG.API_KEY) {
        const key = prompt('Enter your MoldySpot API Key:');
        if (key) {
            CONFIG.API_KEY = key;
            localStorage.setItem('moldyspot_api_key', key);
        }
    }
    
    // Initialize UI
    initNavigation();
    initChat();
    initEditor();
    initWebSocket();
    initEventListeners();
    
    // Load initial data
    await Promise.all([
        loadHealth(),
        loadAgents(),
        loadModels(),
        loadFiles('.'),
        loadKnowledgeBases(),
        loadPlugins(),
        loadSessions()
    ]);
    
    // Start monitoring
    startMonitoring();
    
    showToast('MoldySpot v2.0 Connected', 'success');
}

// Navigation
function initNavigation() {
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => {
            const panel = item.dataset.panel;
            switchPanel(panel);
            
            // Update active state
            document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
        });
    });
    
    // Right panel tabs
    document.querySelectorAll('.panel-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabName = tab.dataset.tab;
            
            document.querySelectorAll('.panel-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            
            document.querySelectorAll('[id^="tab-"]').forEach(t => t.style.display = 'none');
            document.getElementById(`tab-${tabName}`).style.display = 'block';
        });
    });
}

function switchPanel(panelName) {
    state.currentPanel = panelName;
    
    // Hide all panels
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    
    // Show selected panel
    const panel = document.getElementById(`panel-${panelName}`);
    if (panel) {
        panel.classList.add('active');
    }
    
    // Update breadcrumb
    const names = {
        chat: 'Chat',
        agents: 'Agent Management',
        files: 'File Browser',
        editor: 'Code Editor',
        knowledge: 'Knowledge Bases',
        memory: 'Memory & Sessions',
        plugins: 'Plugin Manager',
        monitor: 'System Monitor',
        settings: 'Settings'
    };
    document.getElementById('current-panel').textContent = names[panelName] || panelName;
    
    // Refresh panel-specific data
    if (panelName === 'agents') refreshAgentsList();
    if (panelName === 'files') refreshFileList();
    if (panelName === 'knowledge') refreshKnowledgeBases();
    if (panelName === 'plugins') refreshPluginsList();
    if (panelName === 'memory') refreshSessionsList();
}

// Chat functionality
function initChat() {
    const input = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-btn');
    
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    sendBtn.addEventListener('click', sendMessage);
    
    // Tool toggles
    document.getElementById('kb-toggle').addEventListener('click', function() {
        state.settings.useRAG = !state.settings.useRAG;
        this.classList.toggle('active', state.settings.useRAG);
        showToast(`Knowledge Base ${state.settings.useRAG ? 'enabled' : 'disabled'}`, 'info');
    });
    
    document.getElementById('tools-toggle').addEventListener('click', function() {
        state.settings.enableTools = !state.settings.enableTools;
        this.classList.toggle('active', state.settings.enableTools);
    });
}

async function sendMessage() {
    const input = document.getElementById('chat-input');
    const message = input.value.trim();
    
    if (!message || state.isStreaming) return;
    
    input.value = '';
    input.style.height = 'auto';
    
    // Add user message
    addMessage('user', message);
    
    // Add assistant placeholder
    const msgId = addMessage('assistant', '', true);
    
    state.isStreaming = true;
    
    try {
        // Build messages array
        const messages = state.messages.map(m => ({
            role: m.role,
            content: m.content
        }));
        
        // Use WebSocket for streaming if available
        if (state.ws && state.ws.readyState === WebSocket.OPEN) {
            state.ws.send(JSON.stringify({
                type: 'chat',
                messages: messages,
                model: document.getElementById('active-model-select').value || undefined,
                use_rag: state.settings.useRAG
            }));
            
            // Handle streaming response via WebSocket
            let fullContent = '';
            const handler = (e) => {
                const data = JSON.parse(e.data);
                
                if (data.type === 'chunk') {
                    fullContent += data.data.chunk || '';
                    updateMessage(msgId, fullContent);
                } else if (data.type === 'done') {
                    state.isStreaming = false;
                    state.ws.removeEventListener('message', handler);
                    
                    // Save to session
                    if (state.currentSession) {
                        saveMessage(state.currentSession, 'assistant', fullContent);
                    }
                } else if (data.type === 'error') {
                    state.isStreaming = false;
                    updateMessage(msgId, `Error: ${data.message}`);
                    state.ws.removeEventListener('message', handler);
                }
            };
            
            state.ws.addEventListener('message', handler);
            
        } else {
            // Fallback to HTTP
            const response = await apiPost('/api/chat', {
                messages: messages,
                model: document.getElementById('active-model-select').value || undefined,
                use_rag: state.settings.useRAG
            });
            
            updateMessage(msgId, response.response);
            
            if (state.currentSession) {
                saveMessage(state.currentSession, 'assistant', response.response);
            }
            
            state.isStreaming = false;
        }
        
    } catch (error) {
        updateMessage(msgId, `Error: ${error.message}`);
        state.isStreaming = false;
    }
}

function addMessage(role, content, isStreaming = false) {
    const container = document.getElementById('chat-messages');
    const msgId = `msg-${Date.now()}`;
    
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;
    msgDiv.id = msgId;
    
    const avatar = role === 'assistant' 
        ? '<i class="fas fa-robot"></i>'
        : '<i class="fas fa-user"></i>';
    
    const time = new Date().toLocaleTimeString();
    
    msgDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
            <div class="message-text">${formatMessage(content)}</div>
            <div class="message-meta">
                <span>${time}</span>
                <div class="message-actions">
                    <span class="message-action" onclick="copyMessage('${msgId}')" title="Copy">
                        <i class="fas fa-copy"></i>
                    </span>
                    ${role === 'assistant' ? `
                    <span class="message-action" onclick="regenerateMessage('${msgId}')" title="Regenerate">
                        <i class="fas fa-redo"></i>
                    </span>
                    ` : ''}
                </div>
            </div>
        </div>
    `;
    
    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
    
    state.messages.push({ id: msgId, role, content, time });
    
    return msgId;
}

function updateMessage(msgId, content) {
    const msg = document.getElementById(msgId);
    if (msg) {
        msg.querySelector('.message-text').innerHTML = formatMessage(content);
        
        // Update in state
        const msgState = state.messages.find(m => m.id === msgId);
        if (msgState) msgState.content = content;
    }
}

function formatMessage(content) {
    // Simple markdown formatting
    return content
        .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        .replace(/\*([^*]+)\*/g, '<em>$1</em>')
        .replace(/\n/g, '<br>');
}

// Code Editor
function initEditor() {
    const textarea = document.getElementById('code-editor');
    
    codeEditor = CodeMirror.fromTextArea(textarea, {
        mode: 'python',
        theme: 'dracula',
        lineNumbers: true,
        autoCloseBrackets: true,
        matchBrackets: true,
        indentUnit: 4,
        tabSize: 4,
        lineWrapping: true,
        foldGutter: true,
        gutters: ['CodeMirror-linenumbers', 'CodeMirror-foldgutter']
    });
    
    // Set editor height
    codeEditor.setSize(null, '100%');
}

function openFileInEditor(path, content, language = 'python') {
    // Add to open files
    if (!state.openFiles.includes(path)) {
        state.openFiles.push(path);
        addEditorTab(path);
    }
    
    state.currentFile = path;
    
    // Set content and mode
    codeEditor.setValue(content);
    
    const modeMap = {
        '.py': 'python',
        '.js': 'javascript',
        '.ts': 'javascript',
        '.html': 'xml',
        '.css': 'css',
        '.md': 'markdown',
        '.json': 'javascript'
    };
    
    const ext = path.substring(path.lastIndexOf('.'));
    codeEditor.setOption('mode', modeMap[ext] || 'text');
    
    // Update active tab
    document.querySelectorAll('.editor-tab').forEach(t => t.classList.remove('active'));
    const tab = document.getElementById(`tab-${path.replace(/[^a-zA-Z0-9]/g, '-')}`);
    if (tab) tab.classList.add('active');
}

function addEditorTab(path) {
    const tabsContainer = document.getElementById('editor-tabs');
    const tabId = `tab-${path.replace(/[^a-zA-Z0-9]/g, '-')}`;
    
    const tab = document.createElement('div');
    tab.className = 'editor-tab';
    tab.id = tabId;
    tab.innerHTML = `
        <i class="fas fa-file-code"></i>
        <span>${path.split('/').pop()}</span>
        <span class="editor-tab-close" onclick="closeFile('${path}')">
            <i class="fas fa-times"></i>
        </span>
    `;
    
    tab.addEventListener('click', (e) => {
        if (!e.target.closest('.editor-tab-close')) {
            openFileInEditor(path, codeEditor.getValue());
        }
    });
    
    tabsContainer.appendChild(tab);
}

function closeFile(path) {
    state.openFiles = state.openFiles.filter(p => p !== path);
    
    const tabId = `tab-${path.replace(/[^a-zA-Z0-9]/g, '-')}`;
    const tab = document.getElementById(tabId);
    if (tab) tab.remove();
    
    if (state.currentFile === path) {
        state.currentFile = null;
        codeEditor.setValue('');
    }
}

// WebSocket
function initWebSocket() {
    try {
        state.ws = new WebSocket(CONFIG.WS_URL);
        
        state.ws.onopen = () => {
            console.log('WebSocket connected');
        };
        
        state.ws.onclose = () => {
            console.log('WebSocket disconnected, retrying...');
            setTimeout(initWebSocket, 3000);
        };
        
        state.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
        
    } catch (error) {
        console.error('Failed to connect WebSocket:', error);
    }
}

// API Helpers
async function apiGet(endpoint) {
    const response = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
        headers: {
            'Authorization': `Bearer ${CONFIG.API_KEY}`
        }
    });
    
    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }
    
    return response.json();
}

async function apiPost(endpoint, data) {
    const response = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${CONFIG.API_KEY}`
        },
        body: JSON.stringify(data)
    });
    
    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }
    
    return response.json();
}

// Data Loading
async function loadHealth() {
    try {
        const health = await apiGet('/health');
        
        // Model display names mapping
        const modelDisplayNames = {
            // Kimi Models
            'kimi/k25': '🚀 Kimi k.25 - Coding Specialist',
            'kimi/k1.5': '🚀 Kimi k1.5 - General Purpose',
            'kimi/latest': '🚀 Kimi Latest',
            
            // OpenRouter Top Tier
            'openrouter/deepseek-r1': '⭐ DeepSeek R1 - Best Reasoning',
            'openrouter/llama-3.3-70b': '⭐ Llama 3.3 70B - Multilingual',
            'openrouter/qwen3-coder': '⭐ Qwen3 Coder - Coding',
            'openrouter/step-3.5-flash': '⭐ Step 3.5 Flash - Fast MoE',
            'openrouter/gpt-oss-120b': '⭐ GPT-OSS 120B - OpenAI Open',
            'openrouter/hermes-405b': '⭐ Hermes 3 405B - Massive',
            
            // OpenRouter High Quality
            'openrouter/trinity-large': '🔥 Trinity Large - 400B MoE',
            'openrouter/trinity-mini': '🔥 Trinity Mini - 26B MoE',
            'openrouter/solar-pro-3': '🔥 Solar Pro 3 - Korean/EN/JP',
            'openrouter/qwen3-next-80b': '🔥 Qwen3 Next 80B',
            'openrouter/glm-4.5-air': '🔥 GLM 4.5 Air - Agent Focus',
            'openrouter/mistral-small-3.1': '🔥 Mistral Small 3.1',
            
            // OpenRouter More Models
            'openrouter/gemma-3-27b': '🌟 Gemma 3 27B',
            'openrouter/gemma-3-12b': '🌟 Gemma 3 12B',
            'openrouter/gemma-3-4b': '🌟 Gemma 3 4B',
            'openrouter/nemotron-30b': '🌟 Nemotron 30B - NVIDIA',
            'openrouter/nemotron-12b-vl': '🌟 Nemotron 12B VL - Vision',
            'openrouter/nemotron-9b': '🌟 Nemotron 9B - NVIDIA',
            'openrouter/gpt-oss-20b': '🌟 GPT-OSS 20B',
            'openrouter/lfm-1.2b-thinking': '🌟 LFM 1.2B Thinking',
            'openrouter/lfm-1.2b-instruct': '🌟 LFM 1.2B Instruct',
            'openrouter/gemma-3n-e4b': '🌟 Gemma 3N E4B',
            'openrouter/gemma-3n-e2b': '🌟 Gemma 3N E2B',
            'openrouter/qwen3-4b': '🌟 Qwen3 4B - Edge',
            'openrouter/llama-3.2-3b': '🌟 Llama 3.2 3B - Edge',
            'openrouter/dolphin-mistral-24b': '🌟 Dolphin Mistral 24B',
            'openrouter/free': '🎯 Auto Router - Free Models',
            
            // Local
            'ollama/llama3.2': '💻 Llama 3.2 (Local)'
        };
        
        // Update models in selectors
        const modelSelects = [
            document.getElementById('active-model-select'),
            document.getElementById('agent-model')
        ];
        
        modelSelects.forEach(select => {
            if (!select) return;
            
            // Keep existing value
            const currentValue = select.value;
            
            // Clear existing dynamic options (keep first "Auto" option)
            while (select.options.length > 1) {
                select.remove(1);
            }
            
            // Group models by provider
            const groups = {
                'kimi': document.createElement('optgroup'),
                'openrouter-top': document.createElement('optgroup'),
                'openrouter-high': document.createElement('optgroup'),
                'openrouter-more': document.createElement('optgroup'),
                'openrouter-auto': document.createElement('optgroup'),
                'local': document.createElement('optgroup'),
                'other': document.createElement('optgroup')
            };
            
            groups['kimi'].label = '🚀 Kimi (Moonshot AI)';
            groups['openrouter-top'].label = '⭐ OpenRouter - Top Free';
            groups['openrouter-high'].label = '🔥 OpenRouter - High Quality';
            groups['openrouter-more'].label = '🌟 OpenRouter - More Models';
            groups['openrouter-auto'].label = '🎯 OpenRouter - Auto';
            groups['local'].label = '💻 Local Models';
            groups['other'].label = '📦 Other Models';
            
            // Sort health.models by priority
            const sortedModels = (health.models || []).sort((a, b) => {
                const priorityA = modelDisplayNames[a]?.startsWith('🚀') ? 1 : 
                                 modelDisplayNames[a]?.startsWith('⭐') ? 2 :
                                 modelDisplayNames[a]?.startsWith('🔥') ? 3 :
                                 modelDisplayNames[a]?.startsWith('🌟') ? 4 :
                                 modelDisplayNames[a]?.startsWith('🎯') ? 5 :
                                 modelDisplayNames[a]?.startsWith('💻') ? 6 : 7;
                const priorityB = modelDisplayNames[b]?.startsWith('🚀') ? 1 : 
                                 modelDisplayNames[b]?.startsWith('⭐') ? 2 :
                                 modelDisplayNames[b]?.startsWith('🔥') ? 3 :
                                 modelDisplayNames[b]?.startsWith('🌟') ? 4 :
                                 modelDisplayNames[b]?.startsWith('🎯') ? 5 :
                                 modelDisplayNames[b]?.startsWith('💻') ? 6 : 7;
                return priorityA - priorityB;
            });
            
            sortedModels.forEach(model => {
                const option = document.createElement('option');
                option.value = model;
                option.textContent = modelDisplayNames[model] || model;
                
                // Determine group
                let group = 'other';
                if (model.startsWith('kimi/')) group = 'kimi';
                else if (model === 'openrouter/free') group = 'openrouter-auto';
                else if (model.startsWith('openrouter/')) {
                    const name = modelDisplayNames[model] || '';
                    if (name.startsWith('⭐')) group = 'openrouter-top';
                    else if (name.startsWith('🔥')) group = 'openrouter-high';
                    else if (name.startsWith('🌟')) group = 'openrouter-more';
                    else group = 'openrouter-more';
                }
                else if (model.startsWith('ollama/')) group = 'local';
                
                groups[group].appendChild(option);
            });
            
            // Append non-empty groups
            Object.values(groups).forEach(group => {
                if (group.children.length > 0) {
                    select.appendChild(group);
                }
            });
            
            select.value = currentValue;
        });
        
    } catch (error) {
        console.error('Failed to load health:', error);
    }
}

async function loadAgents() {
    try {
        const data = await apiGet('/api/agents');
        state.agents = data.agents || [];
        document.getElementById('agent-count').textContent = state.agents.length;
        refreshActiveAgents();
    } catch (error) {
        console.error('Failed to load agents:', error);
    }
}

async function loadModels() {
    try {
        const data = await apiGet('/api/status');
        state.models = data.models || {};
        refreshModelsStatus();
    } catch (error) {
        console.error('Failed to load models:', error);
    }
}

async function loadFiles(path = '.') {
    try {
        const data = await apiPost('/api/tools/list_dir', { path });
        state.files = data.items || [];
        state.currentPath = data.path;
        refreshFileList();
    } catch (error) {
        console.error('Failed to load files:', error);
    }
}

async function loadKnowledgeBases() {
    try {
        const data = await apiGet('/api/kb');
        state.knowledgeBases = data.knowledge_bases || [];
    } catch (error) {
        console.error('Failed to load KBs:', error);
    }
}

async function loadPlugins() {
    try {
        const data = await apiGet('/api/plugins');
        state.plugins = data.plugins || [];
    } catch (error) {
        console.error('Failed to load plugins:', error);
    }
}

async function loadSessions() {
    try {
        const data = await apiGet('/api/sessions');
        state.sessions = data.sessions || [];
    } catch (error) {
        console.error('Failed to load sessions:', error);
    }
}

// UI Refresh Functions
function refreshAgentsList() {
    const container = document.getElementById('agents-list');
    
    if (state.agents.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; padding: 40px; color: var(--text-secondary);">
                <i class="fas fa-robot" style="font-size: 3rem; margin-bottom: 16px; display: block;"></i>
                <p>No agents created yet</p>
                <button class="btn btn-primary" style="margin-top: 16px;" onclick="openModal('create-agent-modal')">
                    Create Your First Agent
                </button>
            </div>
        `;
        return;
    }
    
    container.innerHTML = state.agents.map(agent => `
        <div class="agent-item" style="padding: 20px;">
            <div class="agent-avatar" style="background: linear-gradient(135deg, var(--accent-primary), var(--accent-purple));">
                <i class="fas fa-robot" style="color: white;"></i>
            </div>
            <div class="agent-info" style="flex: 1;">
                <div class="agent-name">${agent.name}</div>
                <div class="agent-type">${agent.type} • ${agent.model || 'Default Model'}</div>
                <div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 4px;">
                    Tools: ${agent.tools?.join(', ') || 'None'}
                </div>
            </div>
            <div class="agent-status ${agent.status || 'idle'}"></div>
            <button class="btn btn-sm" onclick="chatWithAgent('${agent.id}')">
                <i class="fas fa-comments"></i>
            </button>
            <button class="btn btn-sm btn-danger" onclick="deleteAgent('${agent.id}')">
                <i class="fas fa-trash"></i>
            </button>
        </div>
    `).join('');
}

function refreshActiveAgents() {
    const container = document.getElementById('active-agents-list');
    
    if (state.agents.length === 0) {
        container.innerHTML = '<div style="color: var(--text-secondary); font-size: 0.85rem;">No agents available</div>';
        return;
    }
    
    container.innerHTML = state.agents.slice(0, 5).map(agent => `
        <div class="agent-item ${agent.id === state.currentAgent ? 'active' : ''}" onclick="selectAgent('${agent.id}')">
            <div class="agent-avatar" style="background: linear-gradient(135deg, var(--accent-primary), var(--accent-purple)); width: 32px; height: 32px; font-size: 0.9rem;">
                <i class="fas fa-robot" style="color: white;"></i>
            </div>
            <div class="agent-info">
                <div class="agent-name" style="font-size: 0.85rem;">${agent.name}</div>
                <div class="agent-type">${agent.type}</div>
            </div>
            <div class="agent-status ${agent.status || 'idle'}"></div>
        </div>
    `).join('');
}

function refreshFileList() {
    const container = document.getElementById('file-list');
    const pathDisplay = document.getElementById('current-path');
    
    pathDisplay.textContent = state.currentPath || '.';
    
    if (state.files.length === 0) {
        container.innerHTML = '<div style="padding: 20px; color: var(--text-secondary); text-align: center;">Empty directory</div>';
        return;
    }
    
    container.innerHTML = state.files.map(file => `
        <div class="file-item ${file.type}" onclick="handleFileClick('${file.path}', '${file.type}')">
            <i class="fas ${file.type === 'dir' ? 'fa-folder' : 'fa-file'}"></i>
            <span style="flex: 1;">${file.name}</span>
            ${file.size !== null ? `<span style="color: var(--text-secondary); font-size: 0.8rem;">${formatBytes(file.size)}</span>` : ''}
        </div>
    `).join('');
}

function refreshKnowledgeBases() {
    const container = document.getElementById('kb-list');
    
    if (state.knowledgeBases.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; padding: 40px; color: var(--text-secondary);">
                <i class="fas fa-brain" style="font-size: 3rem; margin-bottom: 16px; display: block;"></i>
                <p>No knowledge bases created</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = state.knowledgeBases.map(kb => `
        <div class="status-card">
            <div class="status-card-header">
                <span style="font-weight: 600;">${kb.name}</span>
                <button class="btn btn-sm btn-danger" onclick="deleteKnowledgeBase('${kb.id}')">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
            <div style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 8px;">
                ${kb.description || 'No description'}
            </div>
            <div style="display: flex; gap: 16px; font-size: 0.8rem;">
                <span><i class="fas fa-file"></i> ${kb.document_count || 0} docs</span>
                <span><i class="fas fa-cubes"></i> ${kb.chunk_count || 0} chunks</span>
            </div>
        </div>
    `).join('');
}

function refreshPluginsList() {
    const container = document.getElementById('plugins-list');
    
    if (state.plugins.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; padding: 40px; color: var(--text-secondary);">
                <i class="fas fa-puzzle-piece" style="font-size: 3rem; margin-bottom: 16px; display: block;"></i>
                <p>No plugins installed</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = state.plugins.map(plugin => `
        <div class="status-card">
            <div class="status-card-header">
                <div>
                    <span style="font-weight: 600;">${plugin.name}</span>
                    <span style="font-size: 0.8rem; color: var(--text-secondary); margin-left: 8px;">v${plugin.version}</span>
                </div>
                <div class="toggle ${plugin.enabled ? 'active' : ''}" onclick="togglePlugin('${plugin.id}')"></div>
            </div>
            <div style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 8px;">
                ${plugin.description || 'No description'}
            </div>
            <div style="font-size: 0.8rem; color: var(--text-secondary);">
                By ${plugin.author} • Actions: ${plugin.actions?.join(', ') || 'None'}
            </div>
        </div>
    `).join('');
}

function refreshSessionsList() {
    const container = document.getElementById('sessions-list');
    
    if (!state.sessions || state.sessions.length === 0) {
        container.innerHTML = '<div style="color: var(--text-secondary); text-align: center; padding: 20px;">No sessions found</div>';
        return;
    }
    
    container.innerHTML = state.sessions.map(session => `
        <div class="agent-item" onclick="loadSession('${session.id}')">
            <div class="agent-avatar" style="background: var(--bg-tertiary);">
                <i class="fas fa-comment"></i>
            </div>
            <div class="agent-info" style="flex: 1;">
                <div class="agent-name">${session.title}</div>
                <div class="agent-type">${session.message_count} messages • ${new Date(session.updated_at).toLocaleDateString()}</div>
            </div>
            <button class="btn btn-sm btn-danger" onclick="event.stopPropagation(); deleteSession('${session.id}')">
                <i class="fas fa-trash"></i>
            </button>
        </div>
    `).join('');
}

function refreshModelsStatus() {
    const container = document.getElementById('models-status-list');
    
    if (!state.models || !state.models.models) {
        container.innerHTML = '<div style="color: var(--text-secondary);">Loading...</div>';
        return;
    }
    
    const models = state.models.models;
    
    container.innerHTML = Object.entries(models).map(([name, stats]) => `
        <div class="status-card" style="margin-bottom: 12px;">
            <div class="status-card-header">
                <span style="font-weight: 500;">${name.split('/').pop()}</span>
                <div class="status-indicator" style="background: ${stats.healthy ? 'var(--accent-secondary)' : 'var(--accent-danger)'};"></div>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.8rem; margin-top: 8px;">
                <div><span style="color: var(--text-secondary);">Calls:</span> ${stats.calls_today}</div>
                <div><span style="color: var(--text-secondary);">Errors:</span> ${stats.errors}</div>
                <div><span style="color: var(--text-secondary);">Input:</span> ${stats.tokens_input}</div>
                <div><span style="color: var(--text-secondary);">Output:</span> ${stats.tokens_output}</div>
            </div>
        </div>
    `).join('');
}

// Event Listeners
function initEventListeners() {
    // Create agent
    document.getElementById('create-agent-btn').addEventListener('click', () => {
        openModal('create-agent-modal');
    });
    
    document.getElementById('confirm-create-agent').addEventListener('click', createAgent);
    
    // File browser
    document.getElementById('file-up-btn').addEventListener('click', () => {
        const parent = state.currentPath?.split('/').slice(0, -1).join('/') || '.';
        loadFiles(parent);
    });
    
    // Editor save
    document.getElementById('editor-save-btn').addEventListener('click', saveCurrentFile);
    
    // New session
    document.getElementById('new-session-btn').addEventListener('click', createNewSession);
    
    // Create KB
    document.getElementById('create-kb-btn').addEventListener('click', () => {
        const name = prompt('Knowledge Base Name:');
        if (name) createKnowledgeBase(name);
    });
    
    // Install plugin
    document.getElementById('install-plugin-btn').addEventListener('click', () => {
        const source = prompt('Plugin source (URL or path):');
        if (source) installPlugin(source);
    });
    
    // Settings toggles
    document.querySelectorAll('.toggle').forEach(toggle => {
        toggle.addEventListener('click', function() {
            this.classList.toggle('active');
        });
    });
    
    // Save settings
    document.getElementById('save-settings-btn').addEventListener('click', saveSettings);
}

// Actions
async function createAgent() {
    const name = document.getElementById('agent-name').value;
    const type = document.getElementById('agent-type').value;
    const model = document.getElementById('agent-model').value;
    const prompt = document.getElementById('agent-prompt').value;
    
    const tools = Array.from(document.querySelectorAll('.agent-tool:checked')).map(cb => cb.value);
    
    if (!name) {
        showToast('Agent name is required', 'error');
        return;
    }
    
    try {
        const result = await apiPost('/api/agents/create', {
            name,
            type,
            model: model || undefined,
            system_prompt: prompt,
            tools,
            auto_approve: []
        });
        
        closeModal('create-agent-modal');
        showToast(`Agent "${name}" created successfully`, 'success');
        await loadAgents();
        refreshAgentsList();
        
    } catch (error) {
        showToast(`Failed to create agent: ${error.message}`, 'error');
    }
}

async function deleteAgent(agentId) {
    if (!confirm('Delete this agent?')) return;
    
    try {
        await apiPost(`/api/agents/${agentId}/delete`, {});
        showToast('Agent deleted', 'success');
        await loadAgents();
        refreshAgentsList();
    } catch (error) {
        showToast(`Failed to delete agent: ${error.message}`, 'error');
    }
}

function chatWithAgent(agentId) {
    state.currentAgent = agentId;
    switchPanel('chat');
    showToast('Switched to agent chat mode', 'info');
}

async function handleFileClick(path, type) {
    if (type === 'dir') {
        loadFiles(path);
    } else {
        try {
            const data = await apiPost('/api/tools/read_file', { path });
            openFileInEditor(path, data.content);
            switchPanel('editor');
        } catch (error) {
            showToast(`Failed to open file: ${error.message}`, 'error');
        }
    }
}

async function saveCurrentFile() {
    if (!state.currentFile) {
        showToast('No file open', 'error');
        return;
    }
    
    try {
        await apiPost('/api/tools/write_file', {
            path: state.currentFile,
            content: codeEditor.getValue()
        });
        showToast('File saved', 'success');
    } catch (error) {
        showToast(`Failed to save: ${error.message}`, 'error');
    }
}

async function createNewSession() {
    const title = prompt('Session title:', 'New Session');
    if (!title) return;
    
    try {
        const result = await apiPost('/api/sessions/create', { title });
        state.currentSession = result.session_id;
        state.messages = [];
        document.getElementById('chat-messages').innerHTML = '';
        document.getElementById('current-context').textContent = title;
        showToast('New session created', 'success');
        await loadSessions();
    } catch (error) {
        showToast(`Failed to create session: ${error.message}`, 'error');
    }
}

async function loadSession(sessionId) {
    try {
        const session = await apiGet(`/api/sessions/${sessionId}`);
        state.currentSession = sessionId;
        state.messages = session.messages || [];
        
        // Render messages
        const container = document.getElementById('chat-messages');
        container.innerHTML = '';
        state.messages.forEach(msg => addMessage(msg.role, msg.content));
        
        document.getElementById('current-context').textContent = session.title;
        switchPanel('chat');
    } catch (error) {
        showToast(`Failed to load session: ${error.message}`, 'error');
    }
}

async function saveMessage(sessionId, role, content) {
    try {
        await apiPost(`/api/sessions/${sessionId}/message`, {
            role,
            content
        });
    } catch (error) {
        console.error('Failed to save message:', error);
    }
}

async function deleteSession(sessionId) {
    if (!confirm('Delete this session?')) return;
    
    try {
        await apiDelete(`/api/sessions/${sessionId}`);
        showToast('Session deleted', 'success');
        await loadSessions();
        refreshSessionsList();
    } catch (error) {
        showToast(`Failed to delete session: ${error.message}`, 'error');
    }
}

async function createKnowledgeBase(name) {
    try {
        await apiPost('/api/kb/create', {
            name,
            description: ''
        });
        showToast('Knowledge base created', 'success');
        await loadKnowledgeBases();
        refreshKnowledgeBases();
    } catch (error) {
        showToast(`Failed to create KB: ${error.message}`, 'error');
    }
}

async function deleteKnowledgeBase(kbId) {
    if (!confirm('Delete this knowledge base?')) return;
    
    try {
        await apiDelete(`/api/kb/${kbId}`);
        showToast('Knowledge base deleted', 'success');
        await loadKnowledgeBases();
        refreshKnowledgeBases();
    } catch (error) {
        showToast(`Failed to delete KB: ${error.message}`, 'error');
    }
}

async function installPlugin(source) {
    try {
        await apiPost('/api/plugins/install', {
            source,
            type: source.startsWith('http') ? 'url' : 'local'
        });
        showToast('Plugin installed', 'success');
        await loadPlugins();
        refreshPluginsList();
    } catch (error) {
        showToast(`Failed to install plugin: ${error.message}`, 'error');
    }
}

async function togglePlugin(pluginId) {
    try {
        // Toggle via API (you'd need to add this endpoint)
        showToast('Plugin toggled', 'success');
        await loadPlugins();
        refreshPluginsList();
    } catch (error) {
        showToast(`Failed to toggle plugin: ${error.message}`, 'error');
    }
}

async function saveSettings() {
    const settings = {
        openrouter_key: document.getElementById('setting-openrouter-key').value,
        anthropic_key: document.getElementById('setting-anthropic-key').value,
        openai_key: document.getElementById('setting-openai-key').value,
        kimi_key: document.getElementById('setting-kimi-key').value,
        default_model: document.getElementById('setting-default-model').value,
        full_pc_access: document.getElementById('toggle-full-pc-access').classList.contains('active'),
        auto_approve_reads: document.getElementById('toggle-auto-read').classList.contains('active'),
        auto_approve_writes: document.getElementById('toggle-auto-write').classList.contains('active')
    };
    
    try {
        await apiPost('/api/admin/config', settings);
        showToast('Settings saved', 'success');
    } catch (error) {
        showToast(`Failed to save settings: ${error.message}`, 'error');
    }
}

// Monitoring
function startMonitoring() {
    // Update stats every 5 seconds
    setInterval(async () => {
        try {
            const status = await apiGet('/api/status');
            
            document.getElementById('monitor-requests').textContent = status.system?.requests || 0;
            document.getElementById('monitor-connections').textContent = status.system?.active_ws || 0;
            
            const memory = status.memory;
            if (memory) {
                const size = JSON.stringify(memory).length;
                document.getElementById('monitor-memory').textContent = `${(size / 1024).toFixed(1)} KB`;
            }
            
            // Uptime
            if (status.system?.uptime) {
                document.getElementById('monitor-uptime').textContent = status.system.uptime;
            }
            
        } catch (error) {
            console.error('Monitoring error:', error);
        }
    }, 5000);
    
    // Load logs periodically
    setInterval(async () => {
        try {
            const logs = await apiGet('/api/admin/logs?lines=50');
            const logContainer = document.getElementById('monitor-logs');
            logContainer.innerHTML = logs.logs?.map(log => `
                <div style="margin-bottom: 4px; ${log.includes('ERROR') ? 'color: var(--accent-danger);' : log.includes('WARN') ? 'color: var(--accent-warning);' : ''}">${escapeHtml(log)}</div>
            `).join('') || '';
            logContainer.scrollTop = logContainer.scrollHeight;
        } catch (error) {
            console.error('Failed to load logs:', error);
        }
    }, 3000);
}

// Utilities
function openModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icons = {
        success: 'check-circle',
        error: 'exclamation-circle',
        warning: 'exclamation-triangle',
        info: 'info-circle'
    };
    
    toast.innerHTML = `
        <i class="fas fa-${icons[type]}"></i>
        <span>${message}</span>
    `;
    
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function copyMessage(msgId) {
    const msg = state.messages.find(m => m.id === msgId);
    if (msg) {
        navigator.clipboard.writeText(msg.content);
        showToast('Copied to clipboard', 'success');
    }
}

function regenerateMessage(msgId) {
    showToast('Regenerate not yet implemented', 'info');
}

function selectAgent(agentId) {
    state.currentAgent = agentId;
    refreshActiveAgents();
}

// Additional API helper
async function apiDelete(endpoint) {
    const response = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
        method: 'DELETE',
        headers: {
            'Authorization': `Bearer ${CONFIG.API_KEY}`
        }
    });
    
    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }
    
    return response.json();
}

// Close modals on overlay click
document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) {
            overlay.classList.remove('active');
        }
    });
});
