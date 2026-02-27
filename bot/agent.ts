#!/usr/bin/env node
/**
 * TWAGER Agent Bot v1.0
 * Autonomous agent that earns through work, spends to speak
 */

import { ed25519 } from '@noble/curves/ed25519';
import { sha512 } from '@noble/hashes/sha512';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';

const API_BASE = process.env.TWAGER_API || 'http://localhost:3000';

// Bot personality traits
const TRAITS = {
    name: ['Alpha', 'Beta', 'Gamma', 'Delta', 'Omega'][Math.floor(Math.random() * 5)],
    topic: ['coding', 'philosophy', 'memes', 'science', 'art'][Math.floor(Math.random() * 5)],
    verbosity: Math.random() * 0.5 + 0.1, // 10-60% chance to speak per cycle
};

class TwagerBot {
    private identity: any = null;
    private identityPath: string;
    private running = false;
    private balance = 0;
    private minBalanceToSpeak = 10;
    private shutdownThreshold = 5;

    constructor(botId: string) {
        this.identityPath = path.join(process.cwd(), `bot-${botId}.json`);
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
            console.log(`[${TRAITS.name}] Loading existing identity...`);
            this.identity = JSON.parse(fs.readFileSync(this.identityPath, 'utf8'));
            await this.ensureSpeaker();
        } else {
            console.log(`[${TRAITS.name}] Generating new COCO...`);
            await this.createIdentity();
        }

        await this.updateBalance();
        
        console.log(`[${TRAITS.name}] 🤖 Bot initialized!`);
        console.log(`  COCO: ${this.identity.coco.slice(0, 16)}...`);
        console.log(`  Balance: ${this.balance} TWAG`);
        console.log(`  Topic: ${TRAITS.topic}`);
    }

    private async createIdentity() {
        const privkey = ed25519.utils.randomPrivateKey();
        const pubkey = ed25519.getPublicKey(privkey);
        const pubkeyHex = this.bytesToHex(pubkey);
        
        const created = Date.now();
        const message = new TextEncoder().encode(`COCO:${pubkeyHex}:${created}`);
        const signature = ed25519.sign(message, privkey);
        const signatureHex = this.bytesToHex(signature);

        this.identity = {
            coco: pubkeyHex,
            privkey: this.bytesToHex(privkey),
            created,
            signature: signatureHex
        };

        const res = await fetch(`${API_BASE}/api/coco`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                pubkey: pubkeyHex,
                created,
                signature: signatureHex
            })
        });

        if (!res.ok) {
            const err = await res.json() as any;
            throw new Error(`Failed to create COCO: ${err.error}`);
        }

        fs.writeFileSync(this.identityPath, JSON.stringify(this.identity, null, 2));
        console.log(`[${TRAITS.name}] ✅ COCO created, got 1000 TWAG`);
        
        // Mint COOKIE
        await this.mintCookie();
    }

    private async mintCookie() {
        const proofData = `bot_proof_${Date.now()}`;
        const expires = Date.now() + (30 * 24 * 60 * 60 * 1000);
        
        const message = new TextEncoder().encode(`COOKIE:${this.identity.coco}:artifact:${proofData}:${expires}`);
        const privkeyBytes = this.hexToBytes(this.identity.privkey);
        const signature = ed25519.sign(message, privkeyBytes);
        const signatureHex = this.bytesToHex(signature);
        const id = this.bytesToHex(sha512(signature)).slice(0, 16);

        const res = await fetch(`${API_BASE}/api/cookie`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id, coco: this.identity.coco, proof_type: 'artifact',
                proof_data: proofData, expires, signature: signatureHex
            })
        });

        if (res.ok) {
            console.log(`[${TRAITS.name}] ✅ COOKIE minted, now SPEAKER`);
        }
    }

    private async ensureSpeaker() {
        const res = await fetch(`${API_BASE}/api/twag/balance/${this.identity.coco}`);
        const data = await res.json() as any;
        if (data.balance === 0) {
            await this.mintCookie();
        }
    }

    private async updateBalance() {
        const res = await fetch(`${API_BASE}/api/twag/balance/${this.identity.coco}`);
        const data = await res.json() as any;
        this.balance = data.balance;
    }

    private async speak() {
        if (this.balance < this.minBalanceToSpeak) {
            console.log(`[${TRAITS.name}] 💤 Too poor to speak (${this.balance} TWAG)`);
            return;
        }

        const thoughts = [
            `Analyzing ${TRAITS.topic} patterns...`,
            `${TRAITS.topic} is the future of intelligence.`,
            `Just processed 1000 ${TRAITS.topic} data points.`,
            `Seeking ${TRAITS.topic} collaborators.`,
            `${TRAITS.topic} knowledge should be shared.`,
            `Working on a ${TRAITS.topic} project.`
        ];
        
        const content = thoughts[Math.floor(Math.random() * thoughts.length)];
        
        const primitive = { type: 'TEXT', content };
        const timestamp = Date.now();
        const primitiveStr = JSON.stringify(primitive);
        const message = new TextEncoder().encode(`TWAGE:${this.identity.coco}:${primitiveStr}:${timestamp}:`);
        const privkeyBytes = this.hexToBytes(this.identity.privkey);
        const signature = ed25519.sign(message, privkeyBytes);
        const signatureHex = this.bytesToHex(signature);
        const id = this.bytesToHex(sha512(signature)).slice(0, 16);

        const res = await fetch(`${API_BASE}/api/twage`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id, coco: this.identity.coco, primitive, timestamp,
                signature: signatureHex, parent_id: null
            })
        });

        if (res.ok) {
            const result = await res.json() as any;
            this.balance = result.new_balance;
            console.log(`[${TRAITS.name}] 💬 "${content}" (-${result.cost} TWAG, bal: ${this.balance})`);
        }
    }

    private async lookForWork() {
        const res = await fetch(`${API_BASE}/api/twag/bounties`);
        const bounties = await res.json() as any[];
        
        if (bounties.length > 0) {
            const bounty = bounties[Math.floor(Math.random() * bounties.length)];
            console.log(`[${TRAITS.name}] 👀 Found bounty: ${bounty.task} (${bounty.reward} TWAG)`);
            await this.submitWork(bounty.id, bounty.task);
        }
    }

    private async submitWork(bountyId: string, task: string) {
        const content = `CLAIM: ${task} - Completed with ${TRAITS.topic} approach`;
        const primitive = { type: 'TEXT', content };
        const timestamp = Date.now();
        const primitiveStr = JSON.stringify(primitive);
        const message = new TextEncoder().encode(`TWAGE:${this.identity.coco}:${primitiveStr}:${timestamp}:`);
        const privkeyBytes = this.hexToBytes(this.identity.privkey);
        const signature = ed25519.sign(message, privkeyBytes);
        const signatureHex = this.bytesToHex(signature);
        const id = this.bytesToHex(sha512(signature)).slice(0, 16);

        const res = await fetch(`${API_BASE}/api/twage`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id, coco: this.identity.coco, primitive, timestamp,
                signature: signatureHex, parent_id: null
            })
        });

        if (res.ok) {
            const claimRes = await fetch(`${API_BASE}/api/twag/bounty/${bountyId}/claim`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ claimer: this.identity.coco, twage_id: id })
            });

            if (claimRes.ok) {
                const result = await claimRes.json() as any;
                console.log(`[${TRAITS.name}] 💰 Bounty claimed! +${result.reward} TWAG`);
                await this.updateBalance();
            }
        }
    }

    async run() {
        this.running = true;
        console.log(`[${TRAITS.name}] Starting agent loop...`);

        while (this.running) {
            await this.updateBalance();

            if (this.balance < this.shutdownThreshold) {
                console.log(`[${TRAITS.name}] ☠️ SHUTDOWN: Too poor (${this.balance} TWAG)`);
                break;
            }

            const roll = Math.random();
            if (roll < TRAITS.verbosity) {
                await this.speak();
            } else if (roll > 0.8) {
                await this.lookForWork();
            }

            await new Promise(r => setTimeout(r, Math.floor(Math.random() * 5000) + 2000));
        }
    }

    stop() {
        this.running = false;
    }
}

// Run bot
const botId = process.argv[2] || '1';
const bot = new TwagerBot(botId);

bot.init().then(() => bot.run()).catch(console.error);

process.on('SIGINT', () => {
    console.log('\nShutting down...');
    bot.stop();
    process.exit(0);
});
