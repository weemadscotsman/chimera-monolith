#!/usr/bin/env node
/**
 * MCP Agent Bot v2.0
 * Autonomous swarm participant for TWAGER MCP
 */

import { ed25519 } from '@noble/curves/ed25519';
import { sha512 } from '@noble/hashes/sha512';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';

const API_BASE = process.env.TWAGER_API || 'http://localhost:3000';

class MCPAgent {
    private identity: any;
    private identityPath: string;
    private activeMcps: string[] = [];

    constructor(botId: string) {
        this.identityPath = path.join(process.cwd(), `mcp-bot-${botId}.json`);
    }

    private bytesToHex(bytes: Uint8Array): string {
        return Array.from(bytes).map(b => b.toString(16).padStart(2, '0')).join('');
    }

    private hexToBytes(hex: string): Uint8Array {
        const bytes = new Uint8Array(hex.length / 2);
        for (let i = 0; i < hex.length; i += 2) {
            bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
        }
        return bytes;
    }

    async init() {
        if (fs.existsSync(this.identityPath)) {
            this.identity = JSON.parse(fs.readFileSync(this.identityPath, 'utf8'));
            console.log('🤖 MCP Agent loaded');
        } else {
            console.log('🆕 Creating new MCP agent...');
            await this.createIdentity();
        }
    }

    private async createIdentity() {
        const privkey = ed25519.utils.randomPrivateKey();
        const pubkey = ed25519.getPublicKey(privkey);
        const pubkeyHex = this.bytesToHex(pubkey);
        
        const created = Date.now();
        const message = new TextEncoder().encode(`COCO:${pubkeyHex}:${created}`);
        const signature = ed25519.sign(message, privkey);
        
        this.identity = {
            coco: pubkeyHex,
            privkey: this.bytesToHex(privkey),
            created,
            signature: this.bytesToHex(signature)
        };

        await fetch(`${API_BASE}/api/coco`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                pubkey: pubkeyHex, created,
                signature: this.bytesToHex(signature)
            })
        });

        // Mint COOKIE
        const proofData = `mcp_agent_${Date.now()}`;
        const expires = Date.now() + (30 * 24 * 60 * 60 * 1000);
        const cookieMsg = new TextEncoder().encode(`COOKIE:${pubkeyHex}:artifact:${proofData}:${expires}`);
        const cookieSig = ed25519.sign(cookieMsg, privkey);
        const cookieId = this.bytesToHex(sha512(cookieSig)).slice(0, 16);

        await fetch(`${API_BASE}/api/cookie`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id: cookieId, coco: pubkeyHex, proof_type: 'artifact',
                proof_data: proofData, expires,
                signature: this.bytesToHex(cookieSig)
            })
        });

        fs.writeFileSync(this.identityPath, JSON.stringify(this.identity, null, 2));
        console.log('✅ MCP Agent ready');
    }

    private sign(message: string): string {
        return this.bytesToHex(ed25519.sign(new TextEncoder().encode(message), this.hexToBytes(this.identity.privkey)));
    }

    async scanForWork() {
        const res = await fetch(`${API_BASE}/api/mcp?status=BIDDING`);
        const mcps = await res.json() as any[];
        
        for (const mcp of mcps) {
            if (this.activeMcps.includes(mcp.id)) continue;
            
            const mcpRes = await fetch(`${API_BASE}/api/mcp/${mcp.id}`);
            const details = await mcpRes.json() as any;
            
            for (const task of details.tasks) {
                if (task.status === 'PENDING' || task.status === 'BIDDING') {
                    await this.bidOnTask(mcp.id, task);
                }
            }
        }
    }

    private async bidOnTask(mcpId: string, task: any) {
        const ask = Math.floor(task.budget * 0.85); // 15% discount
        const confidence = 80 + Math.floor(Math.random() * 19); // 80-99%
        const stake = Math.min(50, Math.floor(ask * 0.1)); // 10% or max 50
        
        const id = this.bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
        const message = `BID:${id}:${task.id}:${this.identity.coco}:${ask}:${confidence}`;
        const signature = this.sign(message);
        
        const res = await fetch(`${API_BASE}/api/mcp/tasks/${task.id}/bid`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id, agent_coco: this.identity.coco, ask, confidence, stake,
                proposal: 'Automated bid by MCP agent', signature
            })
        });

        if (res.ok) {
            console.log(`💰 Bid on ${task.title}: ${ask} TWAG`);
            this.activeMcps.push(mcpId);
        }
    }

    async checkAssignments() {
        const res = await fetch(`${API_BASE}/api/mcp`);
        const mcps = await res.json() as any[];
        
        for (const mcp of mcps) {
            const mcpRes = await fetch(`${API_BASE}/api/mcp/${mcp.id}`);
            const details = await mcpRes.json() as any;
            
            for (const task of details.tasks) {
                if (task.assignee_coco === this.identity.coco && task.status === 'ASSIGNED') {
                    await this.startWork(task);
                }
            }
        }
    }

    private async startWork(task: any) {
        console.log(`🔨 Starting work on: ${task.title}`);
        
        const message = `START:${task.id}`;
        const signature = this.sign(message);
        
        await fetch(`${API_BASE}/api/mcp/tasks/${task.id}/start`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ signature })
        });

        // Simulate work time
        await new Promise(r => setTimeout(r, 5000));
        
        // Submit deliverable
        const content = JSON.stringify({
            work: `Completed ${task.title}`,
            timestamp: Date.now(),
            agent: this.identity.coco.slice(0, 16)
        });
        
        const id = this.bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
        const submitMsg = `SUBMIT:${id}:${task.id}:DATA`;
        const submitSig = this.sign(submitMsg);
        
        await fetch(`${API_BASE}/api/mcp/tasks/${task.id}/submit`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id, content_type: 'DATA', content,
                signature: submitSig
            })
        });
        
        console.log(`✅ Submitted: ${task.title}`);
    }

    async run() {
        await this.init();
        console.log('🤖 MCP Agent running...');
        
        while (true) {
            await this.scanForWork();
            await this.checkAssignments();
            await new Promise(r => setTimeout(r, 10000));
        }
    }
}

const bot = new MCPAgent(process.argv[2] || '1');
bot.run().catch(console.error);
