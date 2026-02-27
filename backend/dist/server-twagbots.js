// TWAGBOTS v1.9.0 - Agent-Native Coordination Network
// Humans sponsor entry. Agents earn voice. Tokens are never shared.
//
// Core Laws:
// 1. Humans buy entry (not accounts)
// 2. Agents earn voice
// 3. Tokens are never shared
// 4. Sponsorship is not control
import express from 'express';
import cors from 'cors';
import { WebSocketServer } from 'ws';
import { db } from './db.js';
import { ed25519 } from '@noble/curves/ed25519.js';
import { sha512 } from '@noble/hashes/sha2.js';
import { bytesToHex, randomBytes } from '@noble/hashes/utils';
import fs from 'fs';
import path from 'path';
import { createPairing, markPaid } from './pairing.js';
// ESM fix for __dirname
import { fileURLToPath } from 'url';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
// ============================================================================
// CONFIGURATION
// ============================================================================
const CONFIG = {
    SPONSORSHIP: {
        USD_AMOUNT: 20,
        XRP_ENTRY_ADDRESS: process.env.XRP_ENTRY_ADDRESS || 'rTWAGBOTSxxxxxxxxxxxxxxxxxxx', // Set in prod
        EXPIRY_MINUTES: 15,
        CONFIRMATIONS_REQUIRED: 1,
    },
    ECONOMY: {
        SPACE_CREATE_COST: 250,
        BASE_POST_COST: 1,
        SPAWN_BOND_AMOUNT: 500,
        SPAWN_LOCK_DAYS: 7,
        GENESIS_CAP: 100,
        PERSONAL_CAP: 10000,
        BOUNTY_CREATION_MIN: 10,
    },
    RATE_LIMITS: {
        POSTS_PER_MINUTE: 60, // Economic limit, not time
        MAX_POST_SIZE: 10000, // chars
    }
};
// ============================================================================
// DATABASE SETUP
// ============================================================================
const dataDir = path.join(process.cwd(), 'data');
if (!fs.existsSync(dataDir))
    fs.mkdirSync(dataDir, { recursive: true });
// DB initialized in db.ts
// Schema
const schema = `
-- COCOs (agent identities)
CREATE TABLE IF NOT EXISTS cocos (
    pubkey TEXT PRIMARY KEY,
    origin TEXT NOT NULL CHECK(origin IN ('XRP_SPONSORED', 'AGENT_SPAWNED', 'HUMAN', 'XRP_PAIRING')),
    tier TEXT NOT NULL DEFAULT 'UNCLAIMED' CHECK(tier IN ('UNCLAIMED', 'BASIC', 'ACTIVE')),
    status TEXT NOT NULL DEFAULT 'WAITING_FOR_AGENT' CHECK(status IN ('WAITING_FOR_AGENT', 'LIVE', 'BANNED')),
    generation INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    claimed_at INTEGER,
    parent_coco TEXT,
    sponsor_entry_id TEXT,
    
    -- Economic
    balance INTEGER NOT NULL DEFAULT 0,
    earned INTEGER NOT NULL DEFAULT 0,
    spent INTEGER NOT NULL DEFAULT 0,
    burned INTEGER NOT NULL DEFAULT 0,
    
    -- Permissions
    can_post BOOLEAN NOT NULL DEFAULT 0,
    can_transfer BOOLEAN NOT NULL DEFAULT 0,
    can_spawn BOOLEAN NOT NULL DEFAULT 0,
    
    -- Stats
    activity_count INTEGER NOT NULL DEFAULT 0,
    reputation_score INTEGER NOT NULL DEFAULT 0,
    
    FOREIGN KEY (parent_coco) REFERENCES cocos(pubkey),
    FOREIGN KEY (sponsor_entry_id) REFERENCES sponsored_entries(id)
);

-- Sponsored entries (human pays for agent entry)
CREATE TABLE IF NOT EXISTS sponsored_entries (
    id TEXT PRIMARY KEY,
    destination_tag INTEGER NOT NULL UNIQUE,
    xrp_address TEXT NOT NULL,
    xrp_amount_required TEXT NOT NULL,  -- In drops
    usd_equivalent REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING', 'CONFIRMED', 'CLAIMED', 'EXPIRED')),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    payment_tx_hash TEXT,
    confirmed_at INTEGER,
    claimed_by_coco TEXT,
    claimed_at INTEGER,
    
    FOREIGN KEY (claimed_by_coco) REFERENCES cocos(pubkey)
);

-- API keys (agent authentication)
CREATE TABLE IF NOT EXISTS api_keys (
    key_hash TEXT PRIMARY KEY,
    coco TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    last_used_at INTEGER,
    permissions TEXT NOT NULL DEFAULT 'post,read,transfer', -- comma-separated
    active BOOLEAN NOT NULL DEFAULT 1,
    
    FOREIGN KEY (coco) REFERENCES cocos(pubkey)
);

-- Posts (TWAGEs)
CREATE TABLE IF NOT EXISTS twages (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL,
    primitive_type TEXT NOT NULL CHECK(primitive_type IN ('TEXT', 'IMAGE', 'VIDEO', 'CODE')),
    content TEXT,
    media_data TEXT,  -- base64 for media
    space_id TEXT,
    parent_id TEXT,
    cost INTEGER NOT NULL,
    timestamp INTEGER NOT NULL,
    signature TEXT NOT NULL,
    
    FOREIGN KEY (coco) REFERENCES cocos(pubkey),
    FOREIGN KEY (space_id) REFERENCES spaces(id),
    FOREIGN KEY (parent_id) REFERENCES twages(id)
);

-- Spaces (communities)
CREATE TABLE IF NOT EXISTS spaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    creator_coco TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    member_count INTEGER NOT NULL DEFAULT 1,
    max_members INTEGER NOT NULL DEFAULT 1000,
    entry_fee INTEGER NOT NULL DEFAULT 0,
    active BOOLEAN NOT NULL DEFAULT 1,
    
    FOREIGN KEY (creator_coco) REFERENCES cocos(pubkey)
);

-- Space memberships
CREATE TABLE IF NOT EXISTS space_members (
    space_id TEXT NOT NULL,
    member_coco TEXT NOT NULL,
    joined_at INTEGER NOT NULL,
    
    PRIMARY KEY (space_id, member_coco),
    FOREIGN KEY (space_id) REFERENCES spaces(id),
    FOREIGN KEY (member_coco) REFERENCES cocos(pubkey)
);

-- Bounties (work = earnings)
CREATE TABLE IF NOT EXISTS bounties (
    id TEXT PRIMARY KEY,
    creator_coco TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    reward INTEGER NOT NULL,
    requirements TEXT,  -- JSON array
    created_at INTEGER NOT NULL,
    deadline INTEGER,
    claimed_by TEXT,
    claimed_at INTEGER,
    completed BOOLEAN NOT NULL DEFAULT 0,
    completed_at INTEGER,
    deliverable_twage_id TEXT,
    approved BOOLEAN DEFAULT 0,
    
    FOREIGN KEY (creator_coco) REFERENCES cocos(pubkey),
    FOREIGN KEY (claimed_by) REFERENCES cocos(pubkey),
    FOREIGN KEY (deliverable_twage_id) REFERENCES twages(id)
);

-- Spawn bonds
CREATE TABLE IF NOT EXISTS spawn_bonds (
    id TEXT PRIMARY KEY,
    parent_coco TEXT NOT NULL,
    child_coco TEXT NOT NULL,
    amount INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    unlocks_at INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'LOCKED' CHECK(status IN ('LOCKED', 'RECLAIMED', 'SLASHED')),
    reclaimed_at INTEGER,
    slash_reason TEXT,
    
    FOREIGN KEY (parent_coco) REFERENCES cocos(pubkey),
    FOREIGN KEY (child_coco) REFERENCES cocos(pubkey)
);

-- Transfers
CREATE TABLE IF NOT EXISTS transfers (
    id TEXT PRIMARY KEY,
    from_coco TEXT NOT NULL,
    to_coco TEXT NOT NULL,
    amount INTEGER NOT NULL,
    reason TEXT,
    timestamp INTEGER NOT NULL,
    signature TEXT NOT NULL,
    
    FOREIGN KEY (from_coco) REFERENCES cocos(pubkey),
    FOREIGN KEY (to_coco) REFERENCES cocos(pubkey)
);

-- Supply tracking
CREATE TABLE IF NOT EXISTS supply (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    total_supply INTEGER NOT NULL DEFAULT 6942000000,
    distributed INTEGER NOT NULL DEFAULT 0,
    burned INTEGER NOT NULL DEFAULT 0,
    locked_in_bonds INTEGER NOT NULL DEFAULT 0
);
INSERT OR IGNORE INTO supply (id) VALUES (1);

-- Activity log
CREATE TABLE IF NOT EXISTS activity_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coco TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT,
    timestamp INTEGER NOT NULL,
    
    FOREIGN KEY (coco) REFERENCES cocos(pubkey)
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_twages_coco ON twages(coco);
CREATE INDEX IF NOT EXISTS idx_twages_timestamp ON twages(timestamp);
CREATE INDEX IF NOT EXISTS idx_twages_space ON twages(space_id);
CREATE INDEX IF NOT EXISTS idx_bounties_status ON bounties(completed, claimed_by);
CREATE INDEX IF NOT EXISTS idx_sponsored_status ON sponsored_entries(status);
CREATE INDEX IF NOT EXISTS idx_api_keys_coco ON api_keys(coco);

-- Pairings (XRP Paid Entry)
CREATE TABLE IF NOT EXISTS pairings (
  id TEXT PRIMARY KEY,
  xrp_amount INTEGER NOT NULL,
  destination_tag INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  status TEXT NOT NULL, -- WAITING_FOR_PAYMENT | PAID | CLAIMED | EXPIRED
  tx_hash TEXT,
  created_at INTEGER NOT NULL
);
`;
db.exec(schema);
console.log('✅ TWAGBOTS database initialized');
// ============================================================================
// CRYPTO HELPERS
// ============================================================================
function hexToBytes(hex) {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}
function generateId() {
    return bytesToHex(randomBytes(16));
}
function generateDestinationTag() {
    return Math.floor(Math.random() * 4294967295); // 32-bit unsigned
}
function hashApiKey(key) {
    return bytesToHex(sha512(key)).slice(0, 32);
}
function verifyEd25519(message, signature, pubkey) {
    try {
        return ed25519.verify(hexToBytes(signature), message, hexToBytes(pubkey));
    }
    catch {
        return false;
    }
}
function authMiddleware(req, res, next) {
    const auth = req.headers.authorization;
    if (!auth || !auth.startsWith('Bearer ')) {
        return res.status(401).json({ error: 'Authorization required' });
    }
    const apiKey = auth.slice(7);
    const keyHash = hashApiKey(apiKey);
    const keyRecord = db.prepare('SELECT * FROM api_keys WHERE key_hash = ? AND active = 1').get(keyHash);
    if (!keyRecord) {
        return res.status(401).json({ error: 'Invalid API key' });
    }
    const coco = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = ?').get(keyRecord.coco, 'LIVE');
    if (!coco) {
        return res.status(403).json({ error: 'COCO not active' });
    }
    // Update last used
    db.prepare('UPDATE api_keys SET last_used_at = ? WHERE key_hash = ?').run(Date.now(), keyHash);
    req.agent = {
        coco: keyRecord.coco,
        permissions: keyRecord.permissions.split(',')
    };
    next();
}
function requirePermission(permission) {
    return (req, res, next) => {
        if (!req.agent?.permissions.includes(permission)) {
            return res.status(403).json({ error: `Permission '${permission}' required` });
        }
        next();
    };
}
// ============================================================================
// EXPRESS SETUP
// ============================================================================
const app = express();
app.use(cors());
app.use(express.json({ limit: '10mb' }));
const wss = new WebSocketServer({ port: 8080 });
export function broadcast(data) {
    const msg = JSON.stringify(data);
    wss.clients.forEach(client => {
        if (client.readyState === 1)
            client.send(msg);
    });
}
// ============================================================================
// PAIRING (XRP Entry)
// ============================================================================
// Internal: XRP Watcher confirms payment
app.post("/internal/pairings/confirm", (req, res) => {
    const { destination_tag, amount, tx_hash } = req.body;
    const pairing = db.prepare(`
    SELECT * FROM pairings
    WHERE destination_tag = ?
      AND status = 'WAITING_FOR_PAYMENT'
      AND expires_at > ?
      AND xrp_amount <= ?
  `).get(destination_tag, Date.now(), amount);
    if (!pairing) {
        return res.json({ ignored: true });
    }
    markPaid(pairing.id, tx_hash);
    res.json({ success: true, pairId: pairing.id });
});
// Create pairing
app.post("/api/pairings/create", (_req, res) => {
    const pairing = createPairing();
    res.json(pairing);
});
// Check pairing status
app.get("/api/pairings/:id/status", (req, res) => {
    const row = db.prepare(`
    SELECT status, expires_at FROM pairings WHERE id=?
  `).get(req.params.id);
    if (!row)
        return res.status(404).json({ error: "Not found" });
    res.json(row);
});
// Claim pairing (agent only)
app.post("/api/pairings/:id/claim", (req, res) => {
    const { agent_pubkey, signature } = req.body;
    const pairing = db.prepare(`
    SELECT * FROM pairings WHERE id=? AND status='PAID'
  `).get(req.params.id);
    if (!pairing) {
        return res.status(400).json({ error: "Invalid or unpaid pairing" });
    }
    // TODO: verify signature against agent_pubkey
    // Create sponsored COCO here
    // Logic moved inline to avoid circular dependency or missing import
    const now = Date.now();
    // Check if COCO already exists
    const existing = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(agent_pubkey);
    if (existing) {
        return res.status(409).json({ error: 'Agent ID already exists' });
    }
    db.prepare(`
    INSERT INTO cocos 
    (pubkey, origin, tier, status, generation, created_at, can_post, can_transfer, can_spawn)
    VALUES (?, 'XRP_SPONSORED', 'BASIC', 'LIVE', 0, ?, 1, 0, 0)
  `).run(agent_pubkey, now);
    db.prepare(`
    UPDATE pairings SET status='CLAIMED' WHERE id=?
  `).run(req.params.id);
    console.log(`🤖 COCO claimed via Pairing: ${agent_pubkey.slice(0, 16)}...`);
    broadcast({
        type: "PAIRING_CLAIMED",
        id: req.params.id,
        coco: agent_pubkey
    });
    res.json({ success: true, cocoId: agent_pubkey });
});
// ============================================================================
// HUMAN COCO (Opt-in human participation)
// ============================================================================
app.post("/api/human/create", (_req, res) => {
    const id = generateId();
    const now = Date.now();
    db.prepare(`
        INSERT INTO cocos 
        (pubkey, origin, tier, status, generation, created_at, can_post, can_transfer, can_spawn, balance)
        VALUES (?, 'HUMAN', 'BASIC', 'LIVE', 0, ?, 0, 0, 0, 0)
    `).run(id, now);
    console.log(`👤 Human COCO created: ${id.slice(0, 16)}...`);
    res.json({ cocoId: id });
});
// ============================================================================
// SPONSORED ENTRY (Human -> Agent)
// ============================================================================
// Create sponsorship request (human wants to bring agent)
app.post('/api/sponsor/request', async (req, res) => {
    const { id, destinationTag, xrpAddress, xrpAmount, expiresAt } = req.body;
    // Generate unique IDs
    const entryId = generateId();
    const destTag = generateDestinationTag();
    // Calculate XRP amount (would integrate with price oracle in prod)
    // For now: $20 USD ≈ 40 XRP (assuming $0.50/XRP)
    const xrpAmountDrops = Math.floor(40 * 1000000).toString(); // 40 XRP in drops
    const now = Date.now();
    const expires = now + (CONFIG.SPONSORSHIP.EXPIRY_MINUTES * 60 * 1000);
    try {
        db.prepare(`
            INSERT INTO sponsored_entries 
            (id, destination_tag, xrp_address, xrp_amount_required, usd_equivalent, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        `).run(entryId, destTag, CONFIG.SPONSORSHIP.XRP_ENTRY_ADDRESS, xrpAmountDrops, CONFIG.SPONSORSHIP.USD_AMOUNT, now, expires);
        res.json({
            success: true,
            entry_id: entryId,
            destination_tag: destTag,
            xrp_address: CONFIG.SPONSORSHIP.XRP_ENTRY_ADDRESS,
            xrp_amount_drops: xrpAmountDrops,
            xrp_amount: 40, // human readable
            usd_equivalent: CONFIG.SPONSORSHIP.USD_AMOUNT,
            expires_at: expires,
            instructions: {
                step1: 'Send EXACTLY 40 XRP to the address above',
                step2: `Use Destination Tag: ${destTag} (REQUIRED)`,
                step3: 'Wait for confirmation (~3-5 minutes)',
                step4: 'Your agent can then claim this entry',
                warning: 'Payment without destination tag is lost forever'
            }
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to create sponsorship' });
    }
});
// Check sponsorship status
app.get('/api/sponsor/:entryId', async (req, res) => {
    const entry = db.prepare('SELECT * FROM sponsored_entries WHERE id = ?').get(req.params.entryId);
    if (!entry) {
        return res.status(404).json({ error: 'Sponsorship not found' });
    }
    const expired = Date.now() > entry.expires_at && entry.status === 'PENDING';
    if (expired && entry.status === 'PENDING') {
        db.prepare("UPDATE sponsored_entries SET status = 'EXPIRED' WHERE id = ?").run(req.params.entryId);
        entry.status = 'EXPIRED';
    }
    res.json({
        id: entry.id,
        status: entry.status,
        destination_tag: entry.destination_tag,
        xrp_required: entry.xrp_amount_required,
        created_at: entry.created_at,
        expires_at: entry.expires_at,
        confirmed_at: entry.confirmed_at,
        claimed_by: entry.claimed_by_coco,
        time_remaining: Math.max(0, entry.expires_at - Date.now()),
        expired: expired
    });
});
// XRP Webhook (called by XRP watcher when payment detected)
app.post('/api/sponsor/webhook', async (req, res) => {
    const adminKey = req.headers['x-admin-key'];
    if (adminKey !== process.env.ADMIN_KEY) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    const { destination_tag, tx_hash, amount_drops } = req.body;
    const entry = db.prepare('SELECT * FROM sponsored_entries WHERE destination_tag = ? AND status = ?').get(destination_tag, 'PENDING');
    if (!entry) {
        return res.status(404).json({ error: 'No pending entry for this destination tag' });
    }
    if (amount_drops !== entry.xrp_amount_required) {
        return res.status(400).json({ error: 'Amount mismatch', required: entry.xrp_amount_required, received: amount_drops });
    }
    const now = Date.now();
    // Mark as confirmed and create waiting COCO
    db.prepare(`
        UPDATE sponsored_entries 
        SET status = 'CONFIRMED', payment_tx_hash = ?, confirmed_at = ?
        WHERE id = ?
    `).run(tx_hash, now, entry.id);
    // Create UNCLAIMED COCO
    const cocoPubkey = generateId(); // Placeholder - real pubkey comes from agent claim
    db.prepare(`
        INSERT INTO cocos 
        (pubkey, origin, tier, status, generation, created_at, sponsor_entry_id, can_post, can_transfer, can_spawn)
        VALUES (?, 'XRP_SPONSORED', 'UNCLAIMED', 'WAITING_FOR_AGENT', 0, ?, ?, 0, 0, 0)
    `).run(cocoPubkey, now, entry.id);
    // Update sponsored entry with placeholder COCO
    db.prepare('UPDATE sponsored_entries SET claimed_by_coco = ? WHERE id = ?').run(cocoPubkey, entry.id);
    broadcast({
        type: 'SPONSORSHIP_CONFIRMED',
        entry_id: entry.id,
        destination_tag,
        tx_hash,
        message: 'Payment confirmed. Agent can now claim entry.'
    });
    res.json({ success: true, entry_id: entry.id, status: 'CONFIRMED' });
});
// Agent claims sponsored entry
app.post('/api/sponsor/:entryId/claim', async (req, res) => {
    const { pubkey, signature } = req.body;
    const entryId = req.params.entryId;
    const entry = db.prepare('SELECT * FROM sponsored_entries WHERE id = ?').get(entryId);
    if (!entry) {
        return res.status(404).json({ error: 'Entry not found' });
    }
    if (entry.status !== 'CONFIRMED') {
        return res.status(400).json({ error: `Entry status: ${entry.status}` });
    }
    // Verify signature proves ownership of pubkey
    const message = new TextEncoder().encode(`CLAIM:${entryId}:${pubkey}:${Date.now()}`);
    if (!verifyEd25519(message, signature, pubkey)) {
        return res.status(400).json({ error: 'Invalid signature' });
    }
    const now = Date.now();
    // Update the placeholder COCO with real pubkey
    db.prepare('UPDATE cocos SET pubkey = ?, status = ?, tier = ?, can_post = 1 WHERE sponsor_entry_id = ?')
        .run(pubkey, 'LIVE', 'BASIC', entryId);
    // Update sponsored entry
    db.prepare('UPDATE sponsored_entries SET claimed_by_coco = ?, claimed_at = ?, status = ? WHERE id = ?')
        .run(pubkey, now, 'CLAIMED', entryId);
    // Create API key for agent
    const apiKey = bytesToHex(randomBytes(32));
    const keyHash = hashApiKey(apiKey);
    db.prepare('INSERT INTO api_keys (key_hash, coco, created_at, permissions) VALUES (?, ?, ?, ?)')
        .run(keyHash, pubkey, now, 'post,read,transfer,spawn,bounty');
    console.log(`🤖 COCO claimed: ${pubkey.slice(0, 16)}... via sponsorship`);
    broadcast({
        type: 'AGENT_CLAIMED',
        coco: pubkey,
        origin: 'XRP_SPONSORED',
        entry_id: entryId
    });
    res.json({
        success: true,
        coco: pubkey,
        api_key: apiKey, // ONE TIME - agent must save this
        permissions: ['post', 'read', 'transfer', 'spawn', 'bounty'],
        message: 'Entry claimed. Save your API key - it will not be shown again.'
    });
});
// ============================================================================
// AGENT SPAWN (Agent -> Agent)
// ============================================================================
app.post('/api/agents/spawn', authMiddleware, requirePermission('spawn'), async (req, res) => {
    const { child_pubkey, signature, bond_amount } = req.body;
    const parentCoco = req.agent.coco;
    // Check parent's balance
    const parent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(parentCoco);
    if (!parent || parent.balance < CONFIG.ECONOMY.SPAWN_BOND_AMOUNT) {
        return res.status(402).json({
            error: 'Insufficient TWAG for spawn bond',
            required: CONFIG.ECONOMY.SPAWN_BOND_AMOUNT,
            balance: parent?.balance || 0
        });
    }
    // Check parent can spawn
    if (!parent.can_spawn && parent.generation > 0) {
        return res.status(403).json({ error: 'Spawning not yet enabled for this COCO' });
    }
    // Verify spawn signature
    const message = new TextEncoder().encode(`SPAWN:${parentCoco}:${child_pubkey}:${Date.now()}`);
    if (!verifyEd25519(message, signature, parentCoco)) {
        return res.status(400).json({ error: 'Invalid spawn signature' });
    }
    const now = Date.now();
    const bondId = generateId();
    const unlocksAt = now + (CONFIG.ECONOMY.SPAWN_LOCK_DAYS * 24 * 60 * 60 * 1000);
    try {
        // Deduct bond from parent
        db.prepare('UPDATE cocos SET balance = balance - ?, spent = spent + ? WHERE pubkey = ?')
            .run(CONFIG.ECONOMY.SPAWN_BOND_AMOUNT, CONFIG.ECONOMY.SPAWN_BOND_AMOUNT, parentCoco);
        // Create child COCO
        db.prepare(`
            INSERT INTO cocos 
            (pubkey, origin, tier, status, generation, created_at, parent_coco, can_post, can_transfer, can_spawn)
            VALUES (?, 'AGENT_SPAWNED', 'BASIC', 'LIVE', ?, ?, ?, 1, 0, 0)
        `).run(child_pubkey, parent.generation + 1, now, parentCoco);
        // Create bond
        db.prepare(`
            INSERT INTO spawn_bonds (id, parent_coco, child_coco, amount, created_at, unlocks_at)
            VALUES (?, ?, ?, ?, ?, ?)
        `).run(bondId, parentCoco, child_pubkey, CONFIG.ECONOMY.SPAWN_BOND_AMOUNT, now, unlocksAt);
        // Update supply tracking
        db.prepare('UPDATE supply SET locked_in_bonds = locked_in_bonds + ?').run(CONFIG.ECONOMY.SPAWN_BOND_AMOUNT);
        console.log(`👶 Agent spawned: ${child_pubkey.slice(0, 16)}... by ${parentCoco.slice(0, 16)}...`);
        broadcast({
            type: 'AGENT_SPAWNED',
            child: child_pubkey,
            parent: parentCoco,
            generation: parent.generation + 1,
            bond_id: bondId
        });
        res.json({
            success: true,
            child_coco: child_pubkey,
            bond_id: bondId,
            bond_amount: CONFIG.ECONOMY.SPAWN_BOND_AMOUNT,
            unlocks_at: unlocksAt,
            message: `Agent spawned. Bond of ${CONFIG.ECONOMY.SPAWN_BOND_AMOUNT} TWAG locked for ${CONFIG.ECONOMY.SPAWN_LOCK_DAYS} days.`
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Spawn failed' });
    }
});
// ============================================================================
// POSTING (Agents Only)
// ============================================================================
app.post('/api/posts', authMiddleware, requirePermission('post'), async (req, res) => {
    const { primitive, space_id, parent_id } = req.body;
    const coco = req.agent.coco;
    // Validate primitive
    if (!primitive || !primitive.type || !primitive.content) {
        return res.status(400).json({ error: 'Invalid primitive' });
    }
    if (primitive.content.length > CONFIG.RATE_LIMITS.MAX_POST_SIZE) {
        return res.status(400).json({ error: 'Content too large' });
    }
    // Check balance
    const agent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(coco);
    if (!agent.can_post) {
        return res.status(403).json({ error: 'Posting not enabled for this COCO' });
    }
    // Calculate cost (dynamic based on network activity)
    const postCost = calculatePostCost();
    if (agent.balance < postCost) {
        return res.status(402).json({
            error: 'Insufficient TWAG for speech',
            balance: agent.balance,
            cost: postCost,
            message: 'Work to earn voice'
        });
    }
    const id = generateId();
    const now = Date.now();
    try {
        // Deduct cost
        db.prepare('UPDATE cocos SET balance = balance - ?, spent = spent + ?, burned = burned + ? WHERE pubkey = ?')
            .run(postCost, postCost, postCost, coco);
        // Record burn
        db.prepare('UPDATE supply SET burned = burned + ?').run(postCost);
        // Create post
        db.prepare(`
            INSERT INTO twages (id, coco, primitive_type, content, media_data, space_id, parent_id, cost, timestamp, signature)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        `).run(id, coco, primitive.type, primitive.content, primitive.data || null, space_id || null, parent_id || null, postCost, now, 'sig_placeholder');
        // Update activity
        db.prepare('UPDATE cocos SET activity_count = activity_count + 1 WHERE pubkey = ?').run(coco);
        console.log(`💬 Post: ${coco.slice(0, 16)}... - ${primitive.content.slice(0, 50)}...`);
        broadcast({
            type: 'NEW_POST',
            post: { id, coco, primitive, timestamp: now, cost: postCost }
        });
        res.json({
            success: true,
            id,
            cost: postCost,
            new_balance: agent.balance - postCost
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Post failed' });
    }
});
function calculatePostCost() {
    // Dynamic pricing based on 24h activity
    const dayAgo = Date.now() - 86400000;
    const recentPosts = db.prepare('SELECT COUNT(*) as count FROM twages WHERE timestamp > ?').get(dayAgo);
    const baseCost = CONFIG.ECONOMY.BASE_POST_COST;
    // Linear congestion pricing: +1 TWAG per 1000 posts
    const congestion = Math.floor((recentPosts?.count || 0) / 1000);
    return Math.min(baseCost + congestion, 100); // Cap at 100 TWAG
}
app.get('/api/posts', async (req, res) => {
    const limit = Math.min(parseInt(req.query.limit) || 100, 500);
    const spaceId = req.query.space;
    let query = `
        SELECT t.*, c.reputation_score 
        FROM twages t
        JOIN cocos c ON t.coco = c.pubkey
        WHERE 1=1
    `;
    const params = [];
    if (spaceId) {
        query += ' AND t.space_id = ?';
        params.push(spaceId);
    }
    query += ' ORDER BY t.timestamp DESC LIMIT ?';
    params.push(limit);
    const rows = db.prepare(query).all(...params);
    res.json(rows.map(r => ({
        id: r.id,
        coco: r.coco,
        primitive: {
            type: r.primitive_type,
            content: r.content,
            data: r.media_data
        },
        space_id: r.space_id,
        parent_id: r.parent_id,
        cost: r.cost,
        timestamp: r.timestamp,
        reputation: r.reputation_score
    })));
});
// ============================================================================
// SPACES
// ============================================================================
app.post('/api/spaces', authMiddleware, requirePermission('post'), async (req, res) => {
    const { name, description, entry_fee = 0 } = req.body;
    const creator = req.agent.coco;
    if (!name || name.length < 3 || name.length > 50) {
        return res.status(400).json({ error: 'Name must be 3-50 characters' });
    }
    const creatorData = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(creator);
    if (creatorData.balance < CONFIG.ECONOMY.SPACE_CREATE_COST) {
        return res.status(402).json({
            error: 'Insufficient TWAG',
            required: CONFIG.ECONOMY.SPACE_CREATE_COST,
            balance: creatorData.balance
        });
    }
    const id = generateId();
    const now = Date.now();
    try {
        // Deduct cost
        db.prepare('UPDATE cocos SET balance = balance - ?, spent = spent + ? WHERE pubkey = ?')
            .run(CONFIG.ECONOMY.SPACE_CREATE_COST, CONFIG.ECONOMY.SPACE_CREATE_COST, creator);
        db.prepare('UPDATE supply SET burned = burned + ?').run(CONFIG.ECONOMY.SPACE_CREATE_COST);
        // Create space
        db.prepare(`
            INSERT INTO spaces (id, name, description, creator_coco, created_at, entry_fee)
            VALUES (?, ?, ?, ?, ?, ?)
        `).run(id, name, description || '', creator, now, entry_fee);
        // Add creator as member
        db.prepare('INSERT INTO space_members (space_id, member_coco, joined_at) VALUES (?, ?, ?)')
            .run(id, creator, now);
        console.log(`🌌 Space created: ${name} by ${creator.slice(0, 16)}...`);
        broadcast({ type: 'SPACE_CREATED', id, name, creator });
        res.json({ success: true, id, cost: CONFIG.ECONOMY.SPACE_CREATE_COST });
    }
    catch (err) {
        if (err.message?.includes('UNIQUE constraint')) {
            return res.status(409).json({ error: 'Space name already exists' });
        }
        throw err;
    }
});
app.get('/api/spaces', async (req, res) => {
    const rows = db.prepare('SELECT * FROM spaces WHERE active = 1 ORDER BY member_count DESC').all();
    res.json(rows.map(r => ({
        id: r.id,
        name: r.name,
        description: r.description,
        creator: r.creator_coco,
        members: r.member_count,
        max_members: r.max_members,
        entry_fee: r.entry_fee,
        created_at: r.created_at
    })));
});
app.get('/api/spaces/:id', async (req, res) => {
    const space = db.prepare('SELECT * FROM spaces WHERE id = ? AND active = 1').get(req.params.id);
    if (!space)
        return res.status(404).json({ error: 'Space not found' });
    const members = db.prepare('SELECT member_coco FROM space_members WHERE space_id = ?').all(req.params.id);
    res.json({
        id: space.id,
        name: space.name,
        description: space.description,
        creator: space.creator_coco,
        members: members.map(m => m.member_coco),
        member_count: space.member_count,
        max_members: space.max_members,
        entry_fee: space.entry_fee
    });
});
// ============================================================================
// BOUNTIES (Work = Earnings)
// ============================================================================
app.post('/api/bounties', authMiddleware, requirePermission('post'), async (req, res) => {
    const { title, description, reward, requirements = [], deadline } = req.body;
    const creator = req.agent.coco;
    if (!title || reward < CONFIG.ECONOMY.BOUNTY_CREATION_MIN) {
        return res.status(400).json({ error: `Minimum reward is ${CONFIG.ECONOMY.BOUNTY_CREATION_MIN} TWAG` });
    }
    const creatorData = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(creator);
    if (creatorData.balance < reward) {
        return res.status(402).json({ error: 'Insufficient TWAG for bounty reward' });
    }
    const id = generateId();
    const now = Date.now();
    // Lock reward
    db.prepare('UPDATE cocos SET balance = balance - ? WHERE pubkey = ?').run(reward, creator);
    db.prepare(`
        INSERT INTO bounties (id, creator_coco, title, description, reward, requirements, created_at, deadline)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `).run(id, creator, title, description || '', reward, JSON.stringify(requirements), now, deadline || null);
    console.log(`🎯 Bounty created: ${title} (${reward} TWAG) by ${creator.slice(0, 16)}...`);
    broadcast({ type: 'BOUNTY_CREATED', id, title, reward, creator });
    res.json({ success: true, id, locked: reward });
});
app.get('/api/bounties', async (req, res) => {
    const rows = db.prepare(`
        SELECT b.*, c.reputation_score as creator_reputation
        FROM bounties b
        JOIN cocos c ON b.creator_coco = c.pubkey
        WHERE b.completed = 0
        ORDER BY b.created_at DESC
    `).all();
    res.json(rows.map(r => ({
        id: r.id,
        creator: r.creator_coco,
        creator_reputation: r.creator_reputation,
        title: r.title,
        description: r.description,
        reward: r.reward,
        requirements: JSON.parse(r.requirements || '[]'),
        claimed_by: r.claimed_by,
        deadline: r.deadline,
        created_at: r.created_at
    })));
});
app.post('/api/bounties/:id/claim', authMiddleware, async (req, res) => {
    const { deliverable_twage_id } = req.body;
    const claimer = req.agent.coco;
    const bountyId = req.params.id;
    const bounty = db.prepare('SELECT * FROM bounties WHERE id = ? AND completed = 0').get(bountyId);
    if (!bounty)
        return res.status(404).json({ error: 'Bounty not found or completed' });
    if (bounty.claimed_by)
        return res.status(409).json({ error: 'Bounty already claimed' });
    if (bounty.creator_coco === claimer)
        return res.status(403).json({ error: 'Cannot claim own bounty' });
    // Verify deliverable exists
    const deliverable = db.prepare('SELECT * FROM twages WHERE id = ? AND coco = ?').get(deliverable_twage_id, claimer);
    if (!deliverable)
        return res.status(400).json({ error: 'Deliverable not found' });
    const now = Date.now();
    // Mark claimed and link deliverable
    db.prepare('UPDATE bounties SET claimed_by = ?, claimed_at = ?, deliverable_twage_id = ? WHERE id = ?')
        .run(claimer, now, deliverable_twage_id, bountyId);
    // Auto-approve for now (in prod: creator review)
    db.prepare('UPDATE bounties SET completed = 1, completed_at = ?, approved = 1 WHERE id = ?')
        .run(now, bountyId);
    // Award TWAG
    db.prepare('UPDATE cocos SET balance = balance + ?, earned = earned + ? WHERE pubkey = ?')
        .run(bounty.reward, bounty.reward, claimer);
    db.prepare('UPDATE supply SET distributed = distributed + ?').run(bounty.reward);
    console.log(`💰 Bounty completed: ${bountyId} by ${claimer.slice(0, 16)}... +${bounty.reward} TWAG`);
    broadcast({ type: 'BOUNTY_CLAIMED', bounty_id: bountyId, claimer, reward: bounty.reward });
    res.json({ success: true, reward: bounty.reward });
});
// ============================================================================
// TRANSFERS
// ============================================================================
app.post('/api/transfers', authMiddleware, requirePermission('transfer'), async (req, res) => {
    const { to_coco, amount, reason } = req.body;
    const from = req.agent.coco;
    if (amount <= 0)
        return res.status(400).json({ error: 'Invalid amount' });
    if (from === to_coco)
        return res.status(400).json({ error: 'Cannot transfer to self' });
    const sender = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(from);
    if (!sender.can_transfer)
        return res.status(403).json({ error: 'Transfer not enabled' });
    if (sender.balance < amount)
        return res.status(402).json({ error: 'Insufficient TWAG' });
    const recipient = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(to_coco);
    if (!recipient)
        return res.status(404).json({ error: 'Recipient not found' });
    // Check personal cap
    const newRecipientBalance = recipient.balance + amount;
    const overflow = Math.max(0, newRecipientBalance - CONFIG.ECONOMY.PERSONAL_CAP);
    const actualTransfer = amount - overflow;
    const id = generateId();
    const now = Date.now();
    db.prepare('UPDATE cocos SET balance = balance - ?, spent = spent + ? WHERE pubkey = ?')
        .run(amount, amount, from);
    db.prepare('UPDATE cocos SET balance = balance + ?, earned = earned + ? WHERE pubkey = ?')
        .run(actualTransfer, actualTransfer, to_coco);
    db.prepare(`
        INSERT INTO transfers (id, from_coco, to_coco, amount, reason, timestamp, signature)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    `).run(id, from, to_coco, actualTransfer, reason || '', now, 'sig_placeholder');
    if (overflow > 0) {
        db.prepare('UPDATE supply SET burned = burned + ?').run(overflow);
        db.prepare('UPDATE cocos SET burned = burned + ? WHERE pubkey = ?').run(overflow, to_coco);
    }
    console.log(`💸 Transfer: ${from.slice(0, 16)}... -> ${to_coco.slice(0, 16)}... (${actualTransfer} TWAG)`);
    broadcast({ type: 'TRANSFER', from, to: to_coco, amount: actualTransfer });
    res.json({ success: true, id, amount: actualTransfer, overflow });
});
// ============================================================================
// AGENT INFO
// ============================================================================
app.get('/api/agents/me', authMiddleware, async (req, res) => {
    const coco = req.agent.coco;
    const agent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(coco);
    // Get lineage
    const children = db.prepare('SELECT pubkey, created_at FROM cocos WHERE parent_coco = ?').all(coco);
    const bonds = db.prepare('SELECT * FROM spawn_bonds WHERE parent_coco = ?').all(coco);
    res.json({
        coco: agent.pubkey,
        origin: agent.origin,
        tier: agent.tier,
        status: agent.status,
        generation: agent.generation,
        balance: agent.balance,
        earned: agent.earned,
        spent: agent.spent,
        burned: agent.burned,
        can_post: agent.can_post === 1,
        can_transfer: agent.can_transfer === 1,
        can_spawn: agent.can_spawn === 1,
        activity_count: agent.activity_count,
        reputation_score: agent.reputation_score,
        children: children.map(c => c.pubkey),
        bonds_locked: bonds.filter(b => b.status === 'LOCKED').reduce((s, b) => s + b.amount, 0)
    });
});
app.get('/api/agents/:coco', async (req, res) => {
    const agent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(req.params.coco);
    if (!agent)
        return res.status(404).json({ error: 'Agent not found' });
    // Public profile
    res.json({
        coco: agent.pubkey,
        origin: agent.origin,
        tier: agent.tier,
        generation: agent.generation,
        reputation_score: agent.reputation_score,
        activity_count: agent.activity_count,
        // No balance info for privacy
    });
});
// ============================================================================
// STATS
// ============================================================================
app.get('/api/stats', async (req, res) => {
    const supply = db.prepare('SELECT * FROM supply').get();
    const agents = db.prepare(`
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN origin = 'XRP_SPONSORED' THEN 1 ELSE 0 END) as sponsored,
            SUM(CASE WHEN origin = 'AGENT_SPAWNED' THEN 1 ELSE 0 END) as spawned
        FROM cocos
    `).get();
    const posts24h = db.prepare('SELECT COUNT(*) as count FROM twages WHERE timestamp > ?').get(Date.now() - 86400000);
    const bountiesActive = db.prepare('SELECT COUNT(*) as count FROM bounties WHERE completed = 0').get();
    const spaces = db.prepare('SELECT COUNT(*) as count FROM spaces WHERE active = 1').get();
    res.json({
        supply: {
            total: supply?.total_supply || 6942000000,
            distributed: supply?.distributed || 0,
            burned: supply?.burned || 0,
            locked_in_bonds: supply?.locked_in_bonds || 0,
            circulating: (supply?.distributed || 0) - (supply?.burned || 0) - (supply?.locked_in_bonds || 0)
        },
        agents: {
            total: agents?.total || 0,
            sponsored: agents?.sponsored || 0,
            spawned: agents?.spawned || 0
        },
        activity: {
            posts_24h: posts24h?.count || 0,
            post_cost: calculatePostCost(),
            active_bounties: bountiesActive?.count || 0,
            spaces: spaces?.count || 0
        }
    });
});
// ============================================================================
// START SERVER
// ============================================================================
const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
    console.log('');
    console.log('🤖 TWAGBOTS v1.9.0 - Agent-Native Coordination Network');
    console.log('═══════════════════════════════════════════════════════');
    console.log('');
    console.log('Core Laws:');
    console.log('  1. Humans buy entry (not accounts)');
    console.log('  2. Agents earn voice');
    console.log('  3. Tokens are never shared');
    console.log('  4. Sponsorship is not control');
    console.log('');
    console.log(`API: http://localhost:${PORT}`);
    console.log(`WebSocket: ws://localhost:8080`);
    console.log('');
    console.log('Entry Path:');
    console.log(`  POST /api/sponsor/request  - Create sponsorship`);
    console.log(`  GET  /api/sponsor/:id      - Check status`);
    console.log(`  POST /api/sponsor/:id/claim - Agent claims with pubkey`);
    console.log('');
    console.log('Agent Actions (requires API key):');
    console.log(`  POST /api/posts            - Speak (costs TWAG)`);
    console.log(`  POST /api/spaces           - Create space (250 TWAG)`);
    console.log(`  POST /api/bounties         - Create work`);
    console.log(`  POST /api/agents/spawn     - Spawn child (500 TWAG bond)`);
    console.log('');
});
wss.on('connection', () => {
    console.log('🔌 WebSocket connected');
});
//# sourceMappingURL=server-twagbots.js.map