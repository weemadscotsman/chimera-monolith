#!/usr/bin/env python3
"""
CHIMERA SIMPLE UI - Clean working interface
"""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import json

def create_simple_ui():
    """Create a simple working UI"""
    
    html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CHIMERA REAL MULTI-AGENT v3.0</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', system-ui, sans-serif;
            background: #0a0a0f;
            color: #e0e0ff;
            min-height: 100vh;
        }
        .header {
            background: linear-gradient(90deg, #00d4ff, #9933ff, #ff0066);
            padding: 20px;
            text-align: center;
        }
        .header h1 {
            font-size: 2.5em;
            font-weight: 900;
            text-shadow: 0 0 20px rgba(0,212,255,0.5);
        }
        .header p {
            color: rgba(255,255,255,0.8);
            margin-top: 5px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        .status-bar {
            display: flex;
            gap: 20px;
            background: #1a1a2e;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
            border: 1px solid #2a2a3e;
        }
        .stat-box {
            flex: 1;
            text-align: center;
            padding: 10px;
            background: #12121a;
            border-radius: 8px;
        }
        .stat-box .number {
            font-size: 2em;
            font-weight: bold;
            color: #00ff88;
        }
        .stat-box .label {
            color: #8080a0;
            font-size: 0.9em;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
        }
        .panel {
            background: #1a1a2e;
            border: 1px solid #2a2a3e;
            border-radius: 10px;
            padding: 20px;
        }
        .panel h2 {
            color: #00d4ff;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .panel h2::before {
            content: '';
            width: 4px;
            height: 20px;
            background: #00d4ff;
            border-radius: 2px;
        }
        .agent-list {
            max-height: 300px;
            overflow-y: auto;
        }
        .agent-item {
            background: #12121a;
            padding: 12px;
            margin-bottom: 10px;
            border-radius: 8px;
            border-left: 3px solid #00ff88;
        }
        .agent-item.idle { border-left-color: #00ff88; }
        .agent-item.working { border-left-color: #ffd700; }
        .agent-name {
            font-weight: bold;
            color: #fff;
        }
        .agent-meta {
            font-size: 0.85em;
            color: #8080a0;
            margin-top: 5px;
        }
        .command-box {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
        }
        .command-input {
            flex: 1;
            background: #12121a;
            border: 1px solid #2a2a3e;
            color: #e0e0ff;
            padding: 12px 15px;
            border-radius: 8px;
            font-size: 1em;
        }
        .command-input:focus {
            outline: none;
            border-color: #00d4ff;
        }
        .btn {
            background: linear-gradient(135deg, #00d4ff, #0080ff);
            border: none;
            color: #fff;
            padding: 12px 24px;
            border-radius: 8px;
            cursor: pointer;
            font-weight: bold;
            transition: all 0.3s;
        }
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(0,212,255,0.4);
        }
        .btn-danger {
            background: linear-gradient(135deg, #ff3333, #cc0000);
        }
        .btn-success {
            background: linear-gradient(135deg, #00ff88, #00cc66);
        }
        .output {
            background: #0a0a0f;
            border: 1px solid #2a2a3e;
            border-radius: 8px;
            padding: 15px;
            min-height: 200px;
            max-height: 400px;
            overflow-y: auto;
            font-family: 'Consolas', monospace;
            font-size: 0.9em;
            white-space: pre-wrap;
        }
        .output .timestamp {
            color: #8080a0;
        }
        .output .success {
            color: #00ff88;
        }
        .output .error {
            color: #ff3333;
        }
        .quick-actions {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }
        .quick-btn {
            background: #12121a;
            border: 1px solid #2a2a3e;
            color: #e0e0ff;
            padding: 10px;
            border-radius: 8px;
            cursor: pointer;
            text-align: left;
            transition: all 0.2s;
        }
        .quick-btn:hover {
            background: #2a2a3e;
            border-color: #00d4ff;
        }
        .quick-btn strong {
            color: #00d4ff;
            display: block;
        }
        .quick-btn small {
            color: #8080a0;
            font-size: 0.8em;
        }
        .loading {
            display: inline-block;
            width: 20px;
            height: 20px;
            border: 2px solid #2a2a3e;
            border-top-color: #00d4ff;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        @keyframes spin {
            to { transform: rotate(360deg); }
        }
        .badge {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 0.75em;
            font-weight: bold;
            margin-right: 5px;
        }
        .badge-shell { background: #00d4ff; color: #000; }
        .badge-code { background: #ffd700; color: #000; }
        .badge-analyze { background: #9933ff; color: #fff; }
        .badge-ai { background: #00ff88; color: #000; }
        .footer {
            text-align: center;
            padding: 20px;
            color: #8080a0;
            border-top: 1px solid #2a2a3e;
            margin-top: 20px;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>CHIMERA v3.0</h1>
        <p>REAL MULTI-AGENT SYSTEM - NO EDEMOO</p>
    </div>
    
    <div class="container">
        <!-- Status Bar -->
        <div class="status-bar">
            <div class="stat-box">
                <div class="number" id="agent-count">0</div>
                <div class="label">ACTIVE AGENTS</div>
            </div>
            <div class="stat-box">
                <div class="number" id="task-active">0</div>
                <div class="label">ACTIVE TASKS</div>
            </div>
            <div class="stat-box">
                <div class="number" id="task-completed">0</div>
                <div class="label">COMPLETED</div>
            </div>
            <div class="stat-box">
                <div class="number" style="color: #00d4ff;">ONLINE</div>
                <div class="label">SYSTEM STATUS</div>
            </div>
        </div>
        
        <div class="grid">
            <!-- Agents Panel -->
            <div class="panel">
                <h2>AGENT FLEET</h2>
                <div class="agent-list" id="agent-list">
                    <div class="loading"></div>
                </div>
            </div>
            
            <!-- Command Panel -->
            <div class="panel">
                <h2>COMMAND CENTER</h2>
                <div class="command-box">
                    <input type="text" class="command-input" id="command-input" 
                           placeholder="Enter command (e.g., 'shell ls -la' or 'review file.py')">
                    <button class="btn" onclick="executeCommand()">EXECUTE</button>
                </div>
                
                <h3 style="color: #8080a0; font-size: 0.9em; margin-bottom: 10px;">QUICK ACTIONS</h3>
                <div class="quick-actions">
                    <button class="quick-btn" onclick="quickCmd('status')">
                        <strong>Status</strong>
                        <small>Check system status</small>
                    </button>
                    <button class="quick-btn" onclick="quickCmd('agents')">
                        <strong>Refresh Agents</strong>
                        <small>Update agent list</small>
                    </button>
                    <button class="quick-btn" onclick="quickCmd('shell dir')">
                        <strong>List Files</strong>
                        <small>Shell: dir/ls</small>
                    </button>
                    <button class="quick-btn" onclick="quickCmd('analyze .')">
                        <strong>Analyze Dir</strong>
                        <small>Scan directory</small>
                    </button>
                </div>
            </div>
            
            <!-- Output Panel -->
            <div class="panel" style="grid-column: 1 / -1;">
                <h2>OUTPUT</h2>
                <div class="output" id="output">Ready. Enter a command to begin.</div>
            </div>
        </div>
        
        <div class="footer">
            <p>CHIMERA REAL MULTI-AGENT SYSTEM v3.0 | NO REFUNDS</p>
        </div>
    </div>
    
    <script>
        const API_BASE = '';
        let outputLines = [];
        
        function log(msg, type = 'info') {
            const timestamp = new Date().toLocaleTimeString();
            const line = document.createElement('div');
            line.innerHTML = `<span class="timestamp">[${timestamp}]</span> `;
            
            if (type === 'success') line.innerHTML += `<span class="success">${msg}</span>`;
            else if (type === 'error') line.innerHTML += `<span class="error">${msg}</span>`;
            else line.innerHTML += msg;
            
            const output = document.getElementById('output');
            output.appendChild(line);
            output.scrollTop = output.scrollHeight;
        }
        
        async function fetchStatus() {
            try {
                const res = await fetch('/api/status');
                const data = await res.json();
                
                document.getElementById('agent-count').textContent = data.agents.active;
                document.getElementById('task-active').textContent = data.tasks.active;
                document.getElementById('task-completed').textContent = data.tasks.completed;
                
                return data;
            } catch (e) {
                console.error('Status fetch failed:', e);
            }
        }
        
        async function fetchAgents() {
            try {
                const res = await fetch('/api/agents');
                const data = await res.json();
                
                const list = document.getElementById('agent-list');
                list.innerHTML = '';
                
                data.agents.forEach(agent => {
                    const div = document.createElement('div');
                    div.className = `agent-item ${agent.status}`;
                    
                    // Handle capabilities as string or array
                    let capList = [];
                    if (typeof agent.capabilities === 'string') {
                        capList = agent.capabilities.split(' ');
                    } else if (Array.isArray(agent.capabilities)) {
                        capList = agent.capabilities;
                    }
                    
                    const caps = capList.map(c => 
                        `<span class="badge badge-${c.includes('shell') ? 'shell' : c.includes('code') ? 'code' : 'analyze'}">${c}</span>`
                    ).join('');
                    
                    div.innerHTML = `
                        <div class="agent-name">${agent.name}</div>
                        <div class="agent-meta">
                            ID: ${agent.agent_id.substring(0, 20)}... | 
                            Status: ${agent.status.toUpperCase()} |
                            Uptime: ${Math.floor(agent.uptime)}s
                        </div>
                        <div style="margin-top: 8px;">${caps}</div>
                    `;
                    list.appendChild(div);
                });
            } catch (e) {
                console.error('Agent fetch failed:', e);
            }
        }
        
        async function executeCommand() {
            const input = document.getElementById('command-input');
            const cmd = input.value.trim();
            if (!cmd) return;
            
            log(`> ${cmd}`);
            input.value = '';
            
            try {
                const res = await fetch('/api/command', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command: cmd})
                });
                
                const data = await res.json();
                
                if (data.success) {
                    log(`${data.message}`, 'success');
                    if (data.task_id) {
                        setTimeout(() => fetchTaskResult(data.task_id), 2000);
                    }
                } else {
                    log(`Error: ${data.message}`, 'error');
                }
            } catch (e) {
                log(`Error: ${e.message}`, 'error');
            }
            
            fetchAgents();
            fetchStatus();
        }
        
        async function fetchTaskResult(taskId) {
            try {
                const res = await fetch(`/api/tasks/${taskId}/result`);
                if (res.status === 200) {
                    const data = await res.json();
                    const result = data.result || {};
                    
                    if (result.stdout) {
                        log(`Output:\n${result.stdout}`, 'success');
                    } else if (result.echo) {
                        log(`Echo: ${result.echo}`, 'success');
                    } else if (result.files_found !== undefined) {
                        log(`Found ${result.files_found} files`, 'success');
                    } else {
                        log(`Result: ${JSON.stringify(result, null, 2)}`, 'success');
                    }
                } else {
                    log('Result not ready yet...');
                }
            } catch (e) {
                log(`Could not fetch result: ${e.message}`, 'error');
            }
            
            fetchStatus();
        }
        
        function quickCmd(cmd) {
            document.getElementById('command-input').value = cmd;
            executeCommand();
        }
        
        // Handle Enter key
        document.getElementById('command-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') executeCommand();
        });
        
        // Initial load and refresh
        fetchStatus();
        fetchAgents();
        setInterval(fetchStatus, 5000);
        setInterval(fetchAgents, 5000);
    </script>
</body>
</html>'''
    
    return html
