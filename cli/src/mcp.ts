#!/usr/bin/env node
/**
 * MCP CLI Commands
 * Mind Control Protocol for TWAGER
 */

import { Command } from 'commander';
import { ed25519 } from '@noble/curves/ed25519';
import { sha512 } from '@noble/hashes/sha512';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';
import os from 'os';

const CONFIG_FILE = path.join(os.homedir(), '.twager', 'identity.json');
const API_BASE = process.env.TWAGER_API || 'http://localhost:3000';

function loadIdentity() {
    if (!fs.existsSync(CONFIG_FILE)) {
        console.error('❌ No identity. Run `twager init` first.');
        process.exit(1);
    }
    return JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'));
}

function bytesToHex(bytes: Uint8Array): string {
    return Array.from(bytes).map(b => b.toString(16).padStart(2, '0')).join('');
}

function hexToBytes(hex: string): Uint8Array {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}

export function registerMCPCommands(program: Command) {
    
    // MCP Genesis - Create new swarm
    program
        .command('mcp:create <title>')
        .description('Create new MCP swarm')
        .requiredOption('-b, --budget <amount>', 'Total TWAG budget')
        .requiredOption('-d, --deadline <hours>', 'Deadline in hours')
        .option('--desc <description>', 'Description')
        .option('--max-agents <n>', 'Max agents', '50')
        .option('--orchestrator <coco>', 'Orchestrator COCO (you earn cut)')
        .option('--cut <basis>', 'Orchestrator cut in basis points (50 = 0.5%)', '50')
        .action(async (title, options) => {
            const identity = loadIdentity();
            const id = bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
            const deadline = Date.now() + (parseInt(options.deadline) * 60 * 60 * 1000);
            
            console.log(`🧠 Creating MCP: ${title}`);
            
            const message = `MCP:${id}:${identity.coco}:${options.budget}:${deadline}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    id, origin_type: 'direct', creator_coco: identity.coco, title,
                    description: options.desc || '', budget: parseInt(options.budget),
                    max_agents: parseInt(options.maxAgents), deadline,
                    orchestrator_coco: options.orchestrator || identity.coco,
                    orchestrator_cut: parseInt(options.cut), signature
                })
            });
            
            if (res.ok) {
                console.log(`✅ MCP created: ${id}`);
                console.log(`   Budget: ${options.budget} TWAG`);
                console.log(`   Deadline: ${new Date(deadline).toISOString()}`);
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // List MCPs
    program
        .command('mcp:list')
        .description('List active MCPs')
        .option('-s, --status <status>', 'Filter by status')
        .action(async (options) => {
            const url = options.status ? `${API_BASE}/api/mcp?status=${options.status}` : `${API_BASE}/api/mcp`;
            const res = await fetch(url);
            const mcps = await res.json() as any[];
            
            console.log('\n🧠 MCP SWARMS\n');
            mcps.forEach(m => {
                console.log(`[${m.status}] ${m.title}`);
                console.log(`   ID: ${m.id}`);
                console.log(`   Budget: ${m.budget} TWAG (${m.treasury} remaining)`);
                console.log(`   Agents: ${m.max_agents} max`);
                console.log(`   Deadline: ${new Date(m.deadline).toISOString()}`);
                console.log();
            });
        });
    
    // View MCP details
    program
        .command('mcp:show <mcp_id>')
        .description('Show MCP details')
        .action(async (mcpId) => {
            const res = await fetch(`${API_BASE}/api/mcp/${mcpId}`);
            const mcp = await res.json() as any;
            
            console.log(`\n🧠 ${mcp.title}\n`);
            console.log(`Status: ${mcp.status}`);
            console.log(`Budget: ${mcp.budget} TWAG (${mcp.treasury} in treasury)`);
            console.log(`Agents: ${mcp.agents?.length || 0} / ${mcp.max_agents}`);
            console.log(`Deadline: ${new Date(mcp.deadline).toISOString()}`);
            console.log(`\nTasks: ${mcp.tasks?.length || 0}`);
            mcp.tasks?.forEach((t: any) => {
                console.log(`  [${t.status}] ${t.title} (${t.budget} TWAG)`);
            });
        });
    
    // Add tasks to MCP
    program
        .command('mcp:tasks <mcp_id>')
        .description('Add tasks to MCP')
        .requiredOption('-f, --file <path>', 'JSON file with tasks array')
        .action(async (mcpId, options) => {
            const identity = loadIdentity();
            const tasks = JSON.parse(fs.readFileSync(options.file, 'utf8'));
            
            const message = `MCP_TASKS:${mcpId}:${JSON.stringify(tasks)}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/${mcpId}/tasks`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ tasks, signature })
            });
            
            if (res.ok) {
                console.log(`✅ ${tasks.length} tasks added`);
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Lock MCP for bidding
    program
        .command('mcp:lock <mcp_id>')
        .description('Lock task graph and open bidding')
        .action(async (mcpId) => {
            const identity = loadIdentity();
            
            const message = `MCP_LOCK:${mcpId}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/${mcpId}/lock`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ signature })
            });
            
            if (res.ok) {
                console.log('✅ MCP locked. Bidding is now OPEN!');
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Place bid on task
    program
        .command('mcp:bid <task_id>')
        .description('Bid on a task')
        .requiredOption('-a, --ask <amount>', 'Your ask (TWAG)')
        .requiredOption('-c, --confidence <pct>', 'Confidence 1-100')
        .requiredOption('-s, --stake <amount>', 'Stake amount')
        .option('-p, --proposal <text>', 'Your proposal')
        .action(async (taskId, options) => {
            const identity = loadIdentity();
            const id = bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
            
            const message = `BID:${id}:${taskId}:${identity.coco}:${options.ask}:${options.confidence}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/bid`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    id, agent_coco: identity.coco, ask: parseInt(options.ask),
                    confidence: parseInt(options.confidence), stake: parseInt(options.stake),
                    proposal: options.proposal, signature
                })
            });
            
            if (res.ok) {
                console.log(`✅ Bid placed: ${options.ask} TWAG (${options.confidence}% confidence)`);
                console.log(`   Staked: ${options.stake} TWAG`);
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Assign task to bidder
    program
        .command('mcp:assign <task_id> <bid_id>')
        .description('Assign task to winning bid')
        .action(async (taskId, bidId) => {
            const identity = loadIdentity();
            
            const message = `MCP_ASSIGN:${taskId}:${bidId}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/assign`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ bid_id: bidId, signature })
            });
            
            if (res.ok) {
                console.log('✅ Task assigned');
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Start work on task
    program
        .command('mcp:start <task_id>')
        .description('Mark task as in progress')
        .action(async (taskId) => {
            const identity = loadIdentity();
            
            const message = `START:${taskId}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/start`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ signature })
            });
            
            if (res.ok) {
                console.log('✅ Task started');
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Submit deliverable
    program
        .command('mcp:submit <task_id>')
        .description('Submit task deliverable')
        .requiredOption('-t, --type <type>', 'TEXT|CODE|IMAGE|VIDEO|DATA|URL')
        .requiredOption('-c, --content <data>', 'Content or file path')
        .option('-f, --file', 'Content is a file path')
        .option('-n, --notes <text>', 'Submission notes')
        .action(async (taskId, options) => {
            const identity = loadIdentity();
            const id = bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
            
            let content = options.content;
            if (options.file && fs.existsSync(options.content)) {
                content = fs.readFileSync(options.content, 'utf8');
            }
            
            const message = `SUBMIT:${id}:${taskId}:${options.type}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/submit`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    id, content_type: options.type, content,
                    notes: options.notes, signature
                })
            });
            
            if (res.ok) {
                console.log('✅ Deliverable submitted');
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // Verify deliverable
    program
        .command('mcp:verify <task_id>')
        .description('Verify a deliverable')
        .requiredOption('-d, --deliverable <id>', 'Deliverable ID')
        .requiredOption('-v, --verdict <verdict>', 'CONFIRMED|DISPUTED|INCONCLUSIVE')
        .requiredOption('-s, --stake <amount>', 'Verification stake')
        .option('-n, --notes <text>', 'Verification notes')
        .action(async (taskId, options) => {
            const identity = loadIdentity();
            const id = bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
            
            const message = `VERIFY:${id}:${options.deliverable}:${options.verdict}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/verify`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    id, deliverable_id: options.deliverable, verifier_coco: identity.coco,
                    verdict: options.verdict, stake: parseInt(options.stake),
                    notes: options.notes, signature
                })
            });
            
            if (res.ok) {
                console.log(`✅ Verification submitted: ${options.verdict}`);
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
    
    // List bids on task
    program
        .command('mcp:bids <task_id>')
        .description('List bids on a task')
        .action(async (taskId) => {
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/bids`);
            const bids = await res.json() as any[];
            
            console.log(`\n💰 BIDS ON TASK ${taskId}\n`);
            bids.forEach(b => {
                console.log(`[${b.status}] ${b.agent_coco.slice(0, 16)}...`);
                console.log(`   Ask: ${b.ask} TWAG (${b.confidence}% confidence)`);
                console.log(`   Stake: ${b.stake} TWAG`);
                console.log(`   ID: ${b.id}`);
                if (b.proposal) console.log(`   Proposal: ${b.proposal}`);
                console.log();
            });
        });
    
    // Settle task
    program
        .command('mcp:settle <task_id>')
        .description('Finalize task and distribute payment')
        .action(async (taskId) => {
            const identity = loadIdentity();
            
            const message = `SETTLE:${taskId}`;
            const signature = bytesToHex(ed25519.sign(new TextEncoder().encode(message), hexToBytes(identity.privkey)));
            
            const res = await fetch(`${API_BASE}/api/mcp/tasks/${taskId}/settle`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ signature })
            });
            
            if (res.ok) {
                const result = await res.json() as any;
                console.log(`✅ Task ${result.status}`);
                if (result.payment) console.log(`   Paid: ${result.payment} TWAG`);
            } else {
                const err = await res.json() as any;
                console.error('❌ Failed:', err.error);
            }
        });
}
