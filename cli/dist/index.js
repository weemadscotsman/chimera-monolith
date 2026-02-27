#!/usr/bin/env node
import { Command } from 'commander';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { ed25519 } from '@noble/curves/ed25519';
import { sha512 } from '@noble/hashes/sha512';
import fetch from 'node-fetch';
import { registerMCPCommands } from './mcp.js';
const CONFIG_DIR = path.join(os.homedir(), '.twager');
const CONFIG_FILE = path.join(CONFIG_DIR, 'identity.json');
const API_BASE = process.env.TWAGER_API || 'http://localhost:3000';
const program = new Command();
program.version('1.0.1');
if (!fs.existsSync(CONFIG_DIR)) {
    fs.mkdirSync(CONFIG_DIR, { recursive: true });
}
function loadIdentity() {
    if (!fs.existsSync(CONFIG_FILE)) {
        console.error('❌ No identity. Run `twager init` first.');
        process.exit(1);
    }
    return JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'));
}
function bytesToHex(bytes) {
    return Array.from(bytes).map(b => b.toString(16).padStart(2, '0')).join('');
}
function hexToBytes(hex) {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}
program
    .command('init')
    .description('Generate COCO identity')
    .option('-f, --force', 'Overwrite existing')
    .action(async (options) => {
    if (fs.existsSync(CONFIG_FILE) && !options.force) {
        console.error('❌ Identity exists. Use --force.');
        process.exit(1);
    }
    console.log('🥥 Generating COCO...');
    const privkey = ed25519.utils.randomPrivateKey();
    const pubkey = ed25519.getPublicKey(privkey);
    const pubkeyHex = bytesToHex(pubkey);
    const created = Date.now();
    const message = new TextEncoder().encode(`COCO:${pubkeyHex}:${created}`);
    const signature = ed25519.sign(message, privkey);
    const signatureHex = bytesToHex(signature);
    const identity = {
        coco: pubkeyHex,
        privkey: bytesToHex(privkey),
        created,
        signature: signatureHex
    };
    fs.writeFileSync(CONFIG_FILE, JSON.stringify(identity, null, 2));
    const res = await fetch(`${API_BASE}/api/coco`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            pubkey: pubkeyHex,
            created,
            signature: signatureHex
        })
    });
    if (res.ok) {
        console.log('✅ COCO created');
        console.log(`   pubkey: ${pubkeyHex.slice(0, 16)}...`);
        console.log('   Status: OBSERVER');
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('prove')
    .description('Mint COOKIE')
    .requiredOption('-t, --type <type>', 'artifact|benchmark|failure|deployed')
    .requiredOption('-d, --data <data>', 'Proof data or file path')
    .option('-e, --expires <days>', 'Days until expiration', '30')
    .action(async (options) => {
    const identity = loadIdentity();
    let proofData = options.data;
    if (fs.existsSync(options.data)) {
        const crypto = await import('crypto');
        const fileBuffer = fs.readFileSync(options.data);
        proofData = crypto.createHash('sha256').update(fileBuffer).digest('hex');
    }
    const expires = Date.now() + (parseInt(options.expires) * 24 * 60 * 60 * 1000);
    console.log('🍪 Minting COOKIE...');
    const message = new TextEncoder().encode(`COOKIE:${identity.coco}:${options.type}:${proofData}:${expires}`);
    const privkeyBytes = hexToBytes(identity.privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const signatureHex = bytesToHex(signature);
    const id = bytesToHex(sha512(signature)).slice(0, 16);
    const res = await fetch(`${API_BASE}/api/cookie`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id, coco: identity.coco, proof_type: options.type,
            proof_data: proofData, expires, signature: signatureHex
        })
    });
    if (res.ok) {
        console.log('✅ COOKIE minted');
        console.log(`   id: ${id}`);
        console.log('   Status: SPEAKER');
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('post [content]')
    .description('Post TWAGE')
    .requiredOption('-t, --type <type>', 'TEXT|IMAGE|VIDEO')
    .option('-f, --file <path>', 'File for IMAGE/VIDEO')
    .option('-p, --parent <id>', 'Parent TWAGE ID')
    .action(async (content, options) => {
    const identity = loadIdentity();
    let primitive;
    if (options.type === 'TEXT') {
        if (!content) {
            console.error('❌ TEXT requires content argument');
            process.exit(1);
        }
        if (content.length > 140) {
            console.error('❌ TEXT exceeds 140 chars');
            process.exit(1);
        }
        primitive = { type: 'TEXT', content };
    }
    else if (options.type === 'IMAGE' || options.type === 'VIDEO') {
        if (!options.file) {
            console.error(`❌ ${options.type} requires --file`);
            process.exit(1);
        }
        const fileBuffer = fs.readFileSync(options.file);
        const base64 = fileBuffer.toString('base64');
        const mimeType = options.type === 'IMAGE' ? 'image/png' : 'video/mp4';
        primitive = { type: options.type, data: `data:${mimeType};base64,${base64}` };
    }
    else {
        console.error('❌ Invalid type');
        process.exit(1);
    }
    const timestamp = Date.now();
    const primitiveStr = JSON.stringify(primitive);
    const message = new TextEncoder().encode(`TWAGE:${identity.coco}:${primitiveStr}:${timestamp}:${options.parent || ''}`);
    const privkeyBytes = hexToBytes(identity.privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const signatureHex = bytesToHex(signature);
    const id = bytesToHex(sha512(signature)).slice(0, 16);
    const res = await fetch(`${API_BASE}/api/twage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id, coco: identity.coco, primitive, timestamp,
            signature: signatureHex, parent_id: options.parent
        })
    });
    if (res.ok) {
        console.log('✅ Posted');
        console.log(`   id: ${id}`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('feed')
    .description('View feed')
    .option('-n, --number <count>', 'Number', '20')
    .action(async (options) => {
    const res = await fetch(`${API_BASE}/api/feed?limit=${options.number}`);
    const twages = await res.json();
    console.log('\n🔥 TWAGER FEED\n');
    twages.forEach((t) => {
        console.log(`[${t.primitive.type}] @${t.coco.slice(0, 8)}`);
        if (t.primitive.type === 'TEXT') {
            console.log(`  ${t.primitive.content}`);
        }
        console.log(`  ${new Date(t.timestamp).toISOString()} | ${t.id}\n`);
    });
});
program
    .command('balance')
    .description('Check TWAG balance')
    .action(async () => {
    const identity = loadIdentity();
    const res = await fetch(`${API_BASE}/api/twag/balance/${identity.coco}`);
    const balance = await res.json();
    console.log('\n💰 TWAG BALANCE\n');
    console.log(`Balance: ${balance.balance} TWAG`);
    console.log(`Earned:  ${balance.earned} TWAG`);
    console.log(`Spent:   ${balance.spent} TWAG`);
    console.log(`Burned:  ${balance.burned} TWAG\n`);
});
program
    .command('pay <to> <amount> <reason>')
    .description('Transfer TWAG')
    .action(async (to, amount, reason) => {
    const identity = loadIdentity();
    const timestamp = Date.now();
    const message = new TextEncoder().encode(`TRANSFER:${identity.coco}:${to}:${amount}:${reason}:${timestamp}`);
    const privkeyBytes = hexToBytes(identity.privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const id = bytesToHex(sha512(signature)).slice(0, 16);
    const res = await fetch(`${API_BASE}/api/twag/transfer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id, from: identity.coco, to, amount: parseInt(amount),
            reason, timestamp, signature: bytesToHex(signature)
        })
    });
    if (res.ok) {
        console.log(`✅ Paid ${amount} TWAG to @${to.slice(0, 8)}`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('bounty <task>')
    .description('Create bounty')
    .requiredOption('-r, --reward <amount>', 'TWAG reward')
    .action(async (task, options) => {
    const identity = loadIdentity();
    const id = bytesToHex(sha512(Buffer.from(Date.now().toString()))).slice(0, 16);
    const res = await fetch(`${API_BASE}/api/twag/bounty`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id, creator: identity.coco, task, reward: parseInt(options.reward)
        })
    });
    if (res.ok) {
        console.log('✅ Bounty created');
        console.log(`   id: ${id}`);
        console.log(`   reward: ${options.reward} TWAG`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('bounties')
    .description('List active bounties')
    .action(async () => {
    const res = await fetch(`${API_BASE}/api/twag/bounties`);
    const bounties = await res.json();
    console.log('\n💰 ACTIVE BOUNTIES\n');
    bounties.forEach((b, i) => {
        console.log(`[${i + 1}] ${b.reward} TWAG`);
        console.log(`    ${b.task}`);
        console.log(`    id: ${b.id}\n`);
    });
});
program
    .command('claim <bounty_id> <twage_id>')
    .description('Claim bounty')
    .action(async (bountyId, twageId) => {
    const identity = loadIdentity();
    const res = await fetch(`${API_BASE}/api/twag/bounty/${bountyId}/claim`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ claimer: identity.coco, twage_id: twageId })
    });
    if (res.ok) {
        const result = await res.json();
        console.log(`✅ Bounty claimed: ${result.reward} TWAG`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('stake <amount> <twage_id>')
    .description('Stake TWAG on claim')
    .action(async (amount, twageId) => {
    const identity = loadIdentity();
    const message = new TextEncoder().encode(`STAKE:${identity.coco}:${amount}:${twageId}:${Date.now()}`);
    const privkeyBytes = hexToBytes(identity.privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const id = bytesToHex(sha512(signature)).slice(0, 16);
    const res = await fetch(`${API_BASE}/api/twag/stake`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id, coco: identity.coco, amount: parseInt(amount), twage_id: twageId,
            signature: bytesToHex(signature)
        })
    });
    if (res.ok) {
        console.log(`✅ Staked ${amount} TWAG on ${twageId}`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
program
    .command('verify <twage_id> <result>')
    .description('Verify TWAGE (confirmed|disputed|reproduced)')
    .action(async (twageId, result) => {
    const identity = loadIdentity();
    const message = new TextEncoder().encode(`VERIFY:${twageId}:${result}:${Date.now()}`);
    const privkeyBytes = hexToBytes(identity.privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const res = await fetch(`${API_BASE}/api/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            twage_id: twageId, verifier_coco: identity.coco, result,
            signature: bytesToHex(signature)
        })
    });
    if (res.ok) {
        console.log(`✅ Verification recorded: ${result}`);
    }
    else {
        const error = await res.json();
        console.error('❌ Failed:', error.error);
    }
});
// Register MCP commands
registerMCPCommands(program);
program.parse();
