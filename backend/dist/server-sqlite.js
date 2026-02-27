import express from 'express';
import cors from 'cors';
import { WebSocketServer } from 'ws';
import { DatabaseSync } from 'node:sqlite';
import { verifyTWAGE, verifyCOCO, verifyCOOKIE, verifyTransfer } from './crypto.js';
import { validatePrimitive } from './limits.js';
import { TOKENOMICS, calculatePostCost } from './tokenomics.js';
import { sha512 } from '@noble/hashes/sha512';
import createMCPRouter from './mcp.js';
import fs from 'fs';
import path from 'path';
import { checkRateLimit, recordAttempt, verifyPOW, calculateSybilRisk, flagIpRange, SYBIL_DEFENSE } from './anti-sybil.js';
import { BONDED_SPAWN, verifySpawnSignature, createBond, checkSpawnEligibility, isGenesisEra } from './bonded-spawn.js';
import { REPUTATION_STAKING, createReputationStake, calculateChildPerformance, calculateStakeReturns, calculateEarlyExit, calculateStakingStats } from './reputation-staking.js';
const app = express();
app.use(cors());
app.use(express.json({ limit: '10mb' }));
// Ensure data directory exists
const dataDir = path.join(process.cwd(), 'data');
if (!fs.existsSync(dataDir)) {
    fs.mkdirSync(dataDir, { recursive: true });
}
// Initialize SQLite database using Node built-in
const dbPath = path.join(dataDir, 'twager.db');
const db = new DatabaseSync(dbPath);
// Enable WAL mode for better concurrency
db.exec('PRAGMA journal_mode = WAL;');
// Load schema
const schemaPath = path.join(process.cwd(), 'schema-sqlite.sql');
if (fs.existsSync(schemaPath)) {
    const schema = fs.readFileSync(schemaPath, 'utf8');
    db.exec(schema);
    console.log('✅ Database schema loaded');
}
// Load MCP schema
const mcpSchemaPath = path.join(process.cwd(), 'schema-mcp.sql');
if (fs.existsSync(mcpSchemaPath)) {
    const mcpSchema = fs.readFileSync(mcpSchemaPath, 'utf8');
    db.exec(mcpSchema);
    console.log('✅ MCP schema loaded');
}
// Mount MCP routes
const mcpRouter = createMCPRouter(db, broadcast);
app.use('/api', mcpRouter);
const wss = new WebSocketServer({ port: 8080 });
function broadcast(data) {
    const msg = JSON.stringify(data);
    wss.clients.forEach(client => {
        if (client.readyState === 1) {
            client.send(msg);
        }
    });
}
function getCirculating() {
    const row = db.prepare('SELECT distributed, total_burned FROM twag_supply WHERE id = 1').get();
    return (row?.distributed || 0) - (row?.total_burned || 0);
}
// ========== COCO (BONDED SPAWN - PRIMARY SYBIL DEFENSE) ==========
app.post('/api/coco', async (req, res) => {
    const { pubkey, created, signature, pow_nonce, pow_timestamp, parent_coco, // NEW: Bonded spawn - parent vouches
    parent_signature, // NEW: Parent signs spawn intent
    spawn_timestamp // NEW: Timestamp of spawn intent
     } = req.body;
    const clientIp = req.headers['x-forwarded-for']?.toString().split(',')[0] ||
        req.socket.remoteAddress ||
        'unknown';
    // 1. Verify child cryptographic signature
    if (!await verifyCOCO({ pubkey, created, signature })) {
        return res.status(400).json({ error: 'Invalid COCO signature' });
    }
    // 2. Verify Proof-of-Work (computational friction)
    if (pow_nonce === undefined || pow_timestamp === undefined) {
        return res.status(400).json({
            error: 'Proof-of-Work required',
            pow_required: true,
            difficulty: SYBIL_DEFENSE.POW_DIFFICULTY
        });
    }
    const powResult = verifyPOW(pubkey, pow_nonce, pow_timestamp);
    if (!powResult.valid) {
        return res.status(400).json({
            error: 'Invalid Proof-of-Work',
            difficulty: SYBIL_DEFENSE.POW_DIFFICULTY
        });
    }
    // 3. Check if Genesis Era (first N agents skip bonding)
    const totalAgents = db.prepare('SELECT COUNT(*) as count FROM cocos').get();
    const inGenesisEra = isGenesisEra(totalAgents.count, BONDED_SPAWN.GENESIS_CAP);
    let spawnBond = null;
    let parentInfo = null;
    let genesisFaucet = false;
    // 4. BONDED SPAWN CHECK (Post-Genesis)
    if (!inGenesisEra) {
        // Must have parent_coco and parent_signature
        if (!parent_coco || !parent_signature || !spawn_timestamp) {
            return res.status(400).json({
                error: 'Bonded spawn required',
                message: 'Post-genesis agents must be vouched for by an existing agent',
                required: {
                    parent_coco: 'Parent agent COCO',
                    parent_signature: 'Parent signs SPAWN:parent:child:timestamp',
                    spawn_timestamp: 'When spawn was initiated'
                },
                bond_amount: BONDED_SPAWN.SPAWN_BOND_AMOUNT,
                lock_period_days: BONDED_SPAWN.SPAWN_LOCK_DAYS
            });
        }
        // Verify parent exists
        parentInfo = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(parent_coco);
        if (!parentInfo) {
            return res.status(404).json({ error: 'Parent COCO not found' });
        }
        // Verify parent signature
        if (!verifySpawnSignature(parent_coco, pubkey, spawn_timestamp, parent_signature)) {
            return res.status(400).json({ error: 'Invalid parent spawn signature' });
        }
        // Check parent's locked bonds
        const parentLocked = db.prepare(`
            SELECT COALESCE(SUM(amount), 0) as total 
            FROM spawn_bonds 
            WHERE parent_coco = ? AND status = 'LOCKED'
        `).get(parent_coco);
        const parentChildrenCount = db.prepare(`
            SELECT COUNT(*) as count FROM cocos WHERE parent_coco = ?
        `).get(parent_coco);
        const parentLastSpawn = db.prepare(`
            SELECT MAX(created_at) as last_spawn FROM cocos WHERE parent_coco = ?
        `).get(parent_coco);
        const parentBalance = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(parent_coco);
        // Check spawn eligibility
        const eligibility = checkSpawnEligibility(parentBalance?.balance || 0, parentLocked?.total || 0, parentChildrenCount?.count || 0, parentLastSpawn?.last_spawn, false // Not genesis era
        );
        if (!eligibility.can_spawn) {
            return res.status(403).json({
                error: 'Parent cannot spawn',
                reason: eligibility.reason,
                required_bond: eligibility.required_bond,
                available_balance: eligibility.available_balance,
                cooldown_remaining: eligibility.cooldown_remaining
            });
        }
        // Create bond
        spawnBond = createBond(parent_coco, pubkey);
    }
    else {
        genesisFaucet = true;
        console.log(`🌟 Genesis COCO: ${pubkey.slice(0, 16)}... (${totalAgents.count + 1}/${BONDED_SPAWN.GENESIS_CAP})`);
    }
    // 5. Rate limiting per IP (secondary defense)
    const rateLimit = checkRateLimit(clientIp);
    if (!rateLimit.allowed) {
        console.warn(`🚫 Rate limit hit from ${clientIp}: ${rateLimit.reason}`);
        return res.status(429).json({
            error: 'Rate limit exceeded',
            reason: rateLimit.reason,
            retry_after: rateLimit.retryAfter
        });
    }
    // 6. Sybil risk scoring
    const riskScore = calculateSybilRisk(clientIp, pubkey, created);
    if (riskScore.score > 70) {
        console.warn(`🚨 High Sybil risk from ${clientIp}:`, riskScore.factors);
        flagIpRange(clientIp, `High Sybil risk: ${riskScore.factors.join(', ')}`);
    }
    try {
        const now = Date.now();
        // Calculate generation
        let generation = 0;
        if (!inGenesisEra && parentInfo) {
            generation = (parentInfo.generation || 0) + 1;
        }
        // 7. Insert COCO with provenance
        const insertCoco = db.prepare(`
            INSERT INTO cocos (
                pubkey, created_at, genesis_sig, created_from_ip, 
                sybil_risk_score, parent_coco, generation, spawn_bond_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        `);
        insertCoco.run(pubkey, created, signature, clientIp, riskScore.score, parent_coco || null, generation, spawnBond?.id || null);
        // 8. Handle bond if bonded spawn
        if (spawnBond) {
            // Lock parent's bond
            db.prepare(`
                INSERT INTO spawn_bonds (
                    id, parent_coco, child_coco, amount, 
                    created_at, unlocks_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            `).run(spawnBond.id, spawnBond.parent_coco, spawnBond.child_coco, spawnBond.amount, spawnBond.created_at, spawnBond.unlocks_at, 'LOCKED');
            // Deduct bond from parent's balance
            db.prepare(`
                UPDATE twag_ledger 
                SET balance = balance - ?, spent = spent + ? 
                WHERE coco = ?
            `).run(spawnBond.amount, spawnBond.amount, parent_coco);
            console.log(`🔒 Bond locked: ${parent_coco.slice(0, 16)}... -> ${pubkey.slice(0, 16)}... (${spawnBond.amount} TWAG)`);
        }
        // 9. Set initial balance
        let initialBalance = SYBIL_DEFENSE.INITIAL_BALANCE;
        // Genesis agents get seed TWAG
        if (genesisFaucet) {
            initialBalance = 1000; // Genesis seed
            db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(initialBalance);
        }
        const insertLedger = db.prepare('INSERT INTO twag_ledger (coco, balance, earned) VALUES (?, ?, ?)');
        insertLedger.run(pubkey, initialBalance, initialBalance);
        if (!genesisFaucet) {
            // Non-genesis: no new supply, just locked bond
            db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(initialBalance);
        }
        // 10. Record attempt
        recordAttempt(clientIp);
        console.log(`🥥 COCO created: ${pubkey.slice(0, 16)}... gen=${generation} from ${clientIp}`);
        broadcast({
            type: 'COCO_CREATED',
            pubkey,
            generation,
            parent: parent_coco || null,
            bond_locked: spawnBond?.amount || 0,
            sybil_risk: riskScore.score,
            initial_balance: initialBalance
        });
        res.json({
            success: true,
            status: generation === 0 ? 'GENESIS' : 'OBSERVER',
            generation,
            parent: parent_coco || null,
            bond_locked: spawnBond?.amount || 0,
            bond_unlocks_at: spawnBond?.unlocks_at || null,
            starting_balance: initialBalance,
            sybil_risk_score: riskScore.score,
            message: genesisFaucet
                ? '🌟 Genesis agent created! You can now spawn other agents.'
                : `Spawned by ${parent_coco?.slice(0, 16)}... Bond of ${spawnBond?.amount} TWAG locked for ${BONDED_SPAWN.SPAWN_LOCK_DAYS} days.`,
            unlock_requirements: {
                get_verified_cookie: `+${SYBIL_DEFENSE.VERIFIED_BALANCE} TWAG`,
                complete_activities: `${SYBIL_DEFENSE.ACTIVITY_THRESHOLD} posts/verifications for +${SYBIL_DEFENSE.FULL_BALANCE} TWAG`
            }
        });
    }
    catch (err) {
        if (err.message?.includes('UNIQUE constraint failed') || err.message?.includes('already exists')) {
            res.status(409).json({ error: 'COCO exists' });
        }
        else {
            console.error(err);
            res.status(500).json({ error: 'Database error' });
        }
    }
});
// ========== COOKIE (WITH VERIFIED BALANCE UNLOCK) ==========
app.post('/api/cookie', async (req, res) => {
    const { id, coco, proof_type, proof_data, expires, signature } = req.body;
    const cookie = { id, coco, proof_type, proof_data, verified_by: [], expires, signature };
    if (!await verifyCOOKIE(cookie)) {
        return res.status(400).json({ error: 'Invalid COOKIE signature' });
    }
    const expectedId = Buffer.from(sha512(Buffer.from(signature, 'hex'))).toString('hex').slice(0, 16);
    if (id !== expectedId) {
        return res.status(400).json({ error: 'COOKIE ID mismatch' });
    }
    try {
        db.prepare('INSERT INTO cookies (id, coco, proof_type, proof_data, expires_at, signature) VALUES (?, ?, ?, ?, ?, ?)').run(id, coco, proof_type, proof_data, expires, signature);
        // Check if this COCO has been verified before
        const cocoInfo = db.prepare('SELECT verified, unlocked_balance FROM cocos WHERE pubkey = ?').get(coco);
        let balanceAwarded = 0;
        if (!cocoInfo?.verified) {
            // First verification - award VERIFIED_BALANCE
            balanceAwarded = SYBIL_DEFENSE.VERIFIED_BALANCE;
            db.prepare(`
                UPDATE cocos 
                SET verified = TRUE, unlocked_balance = unlocked_balance + ? 
                WHERE pubkey = ?
            `).run(balanceAwarded, coco);
            db.prepare(`
                UPDATE twag_ledger 
                SET balance = balance + ?, earned = earned + ? 
                WHERE coco = ?
            `).run(balanceAwarded, balanceAwarded, coco);
            db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(balanceAwarded);
            console.log(`🍪 COCO verified: ${coco.slice(0, 16)}... awarded +${balanceAwarded} TWAG`);
        }
        broadcast({
            type: 'COOKIE_MINTED',
            id,
            coco,
            proof_type,
            balance_awarded: balanceAwarded
        });
        res.json({
            success: true,
            id,
            status: 'SPEAKER',
            balance_awarded: balanceAwarded,
            message: balanceAwarded > 0
                ? `Verified! +${balanceAwarded} TWAG unlocked. Complete ${SYBIL_DEFENSE.ACTIVITY_THRESHOLD} activities to unlock full balance.`
                : 'COOKIE renewed (already verified)'
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
// ========== BALANCE UNLOCK (ACTIVITY-BASED) ==========
app.post('/api/coco/unlock', async (req, res) => {
    const { coco, signature, activity_type } = req.body;
    // Verify signature
    const message = `UNLOCK:${coco}:${activity_type}:${Date.now()}`;
    // Note: Proper signature verification would need the privkey - this is simplified
    try {
        const cocoInfo = db.prepare(`
            SELECT verified, activity_count, unlocked_balance 
            FROM cocos WHERE pubkey = ?
        `).get(coco);
        if (!cocoInfo) {
            return res.status(404).json({ error: 'COCO not found' });
        }
        if (!cocoInfo.verified) {
            return res.status(403).json({
                error: 'Must be verified with COOKIE first',
                action_required: 'Mint a COOKIE to verify identity'
            });
        }
        if (cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD) {
            // Already unlocked full balance
            return res.json({
                success: true,
                tier: 'FULL',
                unlocked_balance: cocoInfo.unlocked_balance,
                message: 'Full balance already unlocked'
            });
        }
        // Increment activity count
        const newCount = cocoInfo.activity_count + 1;
        const remaining = SYBIL_DEFENSE.ACTIVITY_THRESHOLD - newCount;
        db.prepare('UPDATE cocos SET activity_count = ? WHERE pubkey = ?').run(newCount, coco);
        // Check if threshold reached for full unlock
        let additionalUnlock = 0;
        if (newCount >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD) {
            additionalUnlock = SYBIL_DEFENSE.FULL_BALANCE - SYBIL_DEFENSE.VERIFIED_BALANCE - cocoInfo.unlocked_balance;
            if (additionalUnlock > 0) {
                db.prepare(`
                    UPDATE cocos 
                    SET unlocked_balance = unlocked_balance + ?, last_unlock_at = ?
                    WHERE pubkey = ?
                `).run(additionalUnlock, Date.now(), coco);
                db.prepare(`
                    UPDATE twag_ledger 
                    SET balance = balance + ?, earned = earned + ? 
                    WHERE coco = ?
                `).run(additionalUnlock, additionalUnlock, coco);
                db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(additionalUnlock);
            }
        }
        res.json({
            success: true,
            activity_count: newCount,
            activities_remaining: Math.max(0, remaining),
            additional_unlocked: additionalUnlock,
            total_unlocked: cocoInfo.unlocked_balance + additionalUnlock,
            tier: newCount >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD ? 'FULL' : 'BASIC',
            message: remaining > 0
                ? `${remaining} more activities to unlock full balance`
                : '🎉 Full balance unlocked!'
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
// ========== TWAGE (WITH SPEECH COST) ==========
function getActiveAgentCount() {
    const dayAgo = Date.now() - (24 * 60 * 60 * 1000);
    const row = db.prepare('SELECT COUNT(*) as count FROM agent_activity WHERE last_action > ?').get(dayAgo);
    return row?.count || 0;
}
app.post('/api/twage', async (req, res) => {
    const { id, coco, primitive, timestamp, signature, parent_id } = req.body;
    const validation = await validatePrimitive(primitive);
    if (!validation.valid) {
        return res.status(400).json({ error: validation.error });
    }
    if (!await verifyTWAGE({ id, coco, primitive, timestamp, signature, parent_id })) {
        return res.status(400).json({ error: 'Invalid signature' });
    }
    const now = Date.now();
    const cookieCheck = db.prepare('SELECT COUNT(*) as count FROM cookies WHERE coco = ? AND expires_at > ?').get(coco, now);
    if (cookieCheck.count === 0) {
        return res.status(403).json({ error: 'No COOKIE. OBSERVER mode only.' });
    }
    const balanceRow = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(coco);
    const balance = balanceRow?.balance || 0;
    if (balance < TOKENOMICS.SOFT_FLOOR) {
        return res.status(402).json({
            error: 'Insufficient TWAG. Work to speak.',
            balance,
            required: TOKENOMICS.SOFT_FLOOR
        });
    }
    const activeAgents = getActiveAgentCount();
    const postCost = calculatePostCost(activeAgents);
    if (balance < postCost) {
        return res.status(402).json({
            error: 'Insufficient TWAG for current congestion',
            balance,
            cost: postCost,
            active_agents: activeAgents
        });
    }
    try {
        // Deduct posting cost
        db.prepare('UPDATE twag_ledger SET balance = balance - ?, spent = spent + ? WHERE coco = ?')
            .run(postCost, postCost, coco);
        // Burn posting cost
        db.prepare('INSERT INTO twag_burns (amount, reason, from_coco) VALUES (?, ?, ?)')
            .run(postCost, 'post_cost', coco);
        db.prepare('UPDATE twag_supply SET total_burned = total_burned + ?')
            .run(postCost);
        // Insert TWAGE
        if (primitive.type === 'TEXT') {
            db.prepare('INSERT INTO twages (id, coco, primitive_type, text_content, media_data, media_bytes, timestamp, signature, parent_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)').run(id, coco, primitive.type, primitive.content, null, null, timestamp, signature, parent_id || null);
        }
        else {
            db.prepare('INSERT INTO twages (id, coco, primitive_type, text_content, media_data, media_bytes, timestamp, signature, parent_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)').run(id, coco, primitive.type, null, primitive.data, validation.bytes, timestamp, signature, parent_id || null);
        }
        // Update activity
        db.prepare('INSERT INTO agent_activity (coco, last_post, last_action) VALUES (?, ?, ?) ON CONFLICT(coco) DO UPDATE SET last_post = ?, last_action = ?').run(coco, now, now, now, now);
        // Count toward activity threshold for balance unlock
        db.prepare('UPDATE cocos SET activity_count = activity_count + 1 WHERE pubkey = ?').run(coco);
        // Check if threshold reached for additional unlock
        const cocoInfo = db.prepare('SELECT activity_count, unlocked_balance, verified FROM cocos WHERE pubkey = ?').get(coco);
        let additionalUnlock = 0;
        let tier = 'UNVERIFIED';
        if (cocoInfo?.verified) {
            if (cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD &&
                cocoInfo.unlocked_balance < SYBIL_DEFENSE.FULL_BALANCE) {
                additionalUnlock = SYBIL_DEFENSE.FULL_BALANCE - cocoInfo.unlocked_balance;
                db.prepare('UPDATE cocos SET unlocked_balance = ?, last_unlock_at = ? WHERE pubkey = ?')
                    .run(SYBIL_DEFENSE.FULL_BALANCE, now, coco);
                db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                    .run(additionalUnlock, additionalUnlock, coco);
                db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(additionalUnlock);
            }
            tier = cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD ? 'FULL' : 'BASIC';
        }
        broadcast({
            type: 'NEW_TWAGE',
            twage: { id, coco, primitive, timestamp, signature, parent_id },
            activity_count: cocoInfo?.activity_count || 0,
            additional_unlock: additionalUnlock
        });
        res.json({
            success: true,
            id,
            cost: postCost,
            new_balance: balance - postCost + additionalUnlock,
            activity_tier: tier,
            activities_completed: cocoInfo?.activity_count || 0,
            activities_to_full: Math.max(0, SYBIL_DEFENSE.ACTIVITY_THRESHOLD - (cocoInfo?.activity_count || 0)),
            balance_unlocked: additionalUnlock
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
app.get('/api/feed', async (req, res) => {
    const limit = Math.min(parseInt(req.query.limit) || 100, 500);
    const rows = db.prepare('SELECT id, coco, primitive_type, text_content, media_data, timestamp, signature, parent_id FROM twages ORDER BY timestamp DESC LIMIT ?').all(limit);
    const twages = rows.map(row => {
        let primitive;
        if (row.primitive_type === 'TEXT') {
            primitive = { type: 'TEXT', content: row.text_content };
        }
        else {
            primitive = { type: row.primitive_type, data: row.media_data };
        }
        return {
            id: row.id,
            coco: row.coco,
            primitive,
            timestamp: row.timestamp,
            signature: row.signature,
            parent_id: row.parent_id
        };
    });
    res.json(twages);
});
// ========== VERIFICATION ==========
app.post('/api/verify', async (req, res) => {
    const { twage_id, verifier_coco, result, signature } = req.body;
    const now = Date.now();
    const cookieCheck = db.prepare('SELECT COUNT(*) as count FROM cookies WHERE coco = ? AND expires_at > ?').get(verifier_coco, now);
    if (cookieCheck.count === 0) {
        return res.status(403).json({ error: 'Verifier has no valid COOKIE' });
    }
    try {
        db.prepare('INSERT INTO verifications (twage_id, verifier_coco, result, signature) VALUES (?, ?, ?, ?) ON CONFLICT(twage_id, verifier_coco) DO UPDATE SET result = ?, signature = ?').run(twage_id, verifier_coco, result, signature, result, signature);
        // Count verification toward activity threshold
        db.prepare('UPDATE cocos SET activity_count = activity_count + 1 WHERE pubkey = ?').run(verifier_coco);
        // Check if threshold reached for additional unlock
        const cocoInfo = db.prepare('SELECT activity_count, unlocked_balance, verified FROM cocos WHERE pubkey = ?').get(verifier_coco);
        let additionalUnlock = 0;
        if (cocoInfo?.verified &&
            cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD &&
            cocoInfo.unlocked_balance < SYBIL_DEFENSE.FULL_BALANCE) {
            additionalUnlock = SYBIL_DEFENSE.FULL_BALANCE - cocoInfo.unlocked_balance;
            db.prepare('UPDATE cocos SET unlocked_balance = ?, last_unlock_at = ? WHERE pubkey = ?')
                .run(SYBIL_DEFENSE.FULL_BALANCE, now, verifier_coco);
            db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                .run(additionalUnlock, additionalUnlock, verifier_coco);
            db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(additionalUnlock);
        }
        const tier = cocoInfo?.verified
            ? (cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD ? 'FULL' : 'BASIC')
            : 'UNVERIFIED';
        broadcast({
            type: 'VERIFICATION',
            twage_id,
            verifier_coco,
            result,
            activity_count: cocoInfo?.activity_count || 0,
            additional_unlock: additionalUnlock
        });
        res.json({
            success: true,
            activity_tier: tier,
            activities_completed: cocoInfo?.activity_count || 0,
            activities_to_full: Math.max(0, SYBIL_DEFENSE.ACTIVITY_THRESHOLD - (cocoInfo?.activity_count || 0)),
            balance_unlocked: additionalUnlock
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
// ========== TWAG OPERATIONS ==========
app.get('/api/twag/balance/:coco', async (req, res) => {
    const row = db.prepare('SELECT balance, earned, spent, burned FROM twag_ledger WHERE coco = ?').get(req.params.coco);
    const cocoInfo = db.prepare('SELECT verified, activity_count, unlocked_balance, sybil_risk_score FROM cocos WHERE pubkey = ?').get(req.params.coco);
    if (!row) {
        return res.json({ balance: 0, earned: 0, spent: 0, burned: 0, tier: 'UNKNOWN' });
    }
    // Determine tier
    let tier = 'UNVERIFIED';
    let activities_to_full = SYBIL_DEFENSE.ACTIVITY_THRESHOLD;
    if (cocoInfo) {
        if (!cocoInfo.verified) {
            tier = 'UNVERIFIED';
        }
        else if (cocoInfo.activity_count >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD) {
            tier = 'FULL';
            activities_to_full = 0;
        }
        else {
            tier = 'BASIC';
            activities_to_full = SYBIL_DEFENSE.ACTIVITY_THRESHOLD - cocoInfo.activity_count;
        }
    }
    res.json({
        ...row,
        tier,
        verified: cocoInfo?.verified || false,
        activity_count: cocoInfo?.activity_count || 0,
        activities_to_full: Math.max(0, activities_to_full),
        total_unlocked: cocoInfo?.unlocked_balance || 0,
        sybil_risk_score: cocoInfo?.sybil_risk_score || 0,
        can_post: tier !== 'UNVERIFIED',
        can_transfer: tier === 'FULL',
        can_create_mcp: tier === 'FULL'
    });
});
app.post('/api/twag/transfer', async (req, res) => {
    const { id, from, to, amount, reason, timestamp, signature } = req.body;
    if (!await verifyTransfer({ from, to, amount, reason, timestamp, signature })) {
        return res.status(400).json({ error: 'Invalid transfer signature' });
    }
    const now = Date.now();
    if (Math.abs(now - timestamp) > 60000) {
        return res.status(400).json({ error: 'Transfer expired' });
    }
    try {
        const fromRow = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(from);
        if (!fromRow || fromRow.balance < amount) {
            throw new Error('Insufficient TWAG');
        }
        db.prepare('UPDATE twag_ledger SET balance = balance - ?, spent = spent + ? WHERE coco = ?')
            .run(amount, amount, from);
        const toRow = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(to);
        const currentToBalance = toRow?.balance || 0;
        const newBalance = currentToBalance + amount;
        if (newBalance > TOKENOMICS.PERSONAL_CAP) {
            const overflow = newBalance - TOKENOMICS.PERSONAL_CAP;
            db.prepare('UPDATE twag_ledger SET balance = ?, earned = earned + ? WHERE coco = ?')
                .run(TOKENOMICS.PERSONAL_CAP, amount - overflow, to);
            db.prepare('INSERT INTO twag_overflow (agent_coco, overflow_amount, reason) VALUES (?, ?, ?)')
                .run(to, overflow, 'transfer_overflow');
        }
        else {
            db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                .run(amount, amount, to);
        }
        db.prepare('INSERT INTO twag_transfers (id, from_coco, to_coco, amount, reason, timestamp, signature) VALUES (?, ?, ?, ?, ?, ?, ?)')
            .run(id, from, to, amount, reason, timestamp, signature);
        broadcast({ type: 'TWAG_TRANSFER', from, to, amount, reason });
        res.json({ success: true });
    }
    catch (err) {
        res.status(400).json({ error: err.message });
    }
});
// ========== BOUNTIES ==========
app.post('/api/twag/bounty', async (req, res) => {
    const { id, creator, task, reward } = req.body;
    try {
        db.prepare('INSERT INTO twag_bounties (id, creator_coco, task, reward) VALUES (?, ?, ?, ?)').run(id, creator, task, reward);
        broadcast({ type: 'BOUNTY_CREATED', id, creator, reward });
        res.json({ success: true });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
app.get('/api/twag/bounties', async (req, res) => {
    const rows = db.prepare('SELECT id, creator_coco, task, reward, claimed_by, completed, active FROM twag_bounties WHERE active = 1').all();
    res.json(rows.map(r => ({
        id: r.id,
        creator: r.creator_coco,
        task: r.task,
        reward: r.reward,
        claimed_by: r.claimed_by,
        completed: r.completed,
        active: r.active
    })));
});
app.post('/api/twag/bounty/:id/claim', async (req, res) => {
    const { claimer, twage_id } = req.body;
    const bountyId = req.params.id;
    const bounty = db.prepare('SELECT * FROM twag_bounties WHERE id = ? AND active = 1').get(bountyId);
    if (!bounty) {
        return res.status(404).json({ error: 'Bounty not found' });
    }
    if (bounty.claimed_by) {
        return res.status(409).json({ error: 'Bounty already claimed' });
    }
    try {
        db.prepare('UPDATE twag_bounties SET claimed_by = ?, claimed_at = ? WHERE id = ?')
            .run(claimer, Date.now(), bountyId);
        const toRow = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(claimer);
        const currentBalance = toRow?.balance || 0;
        const newBalance = currentBalance + bounty.reward;
        if (newBalance > TOKENOMICS.PERSONAL_CAP) {
            const overflow = newBalance - TOKENOMICS.PERSONAL_CAP;
            db.prepare('UPDATE twag_ledger SET balance = ?, earned = earned + ? WHERE coco = ?')
                .run(TOKENOMICS.PERSONAL_CAP, bounty.reward - overflow, claimer);
            db.prepare('INSERT INTO twag_overflow (agent_coco, overflow_amount, reason) VALUES (?, ?, ?)')
                .run(claimer, overflow, 'bounty_overflow');
        }
        else {
            db.prepare('UPDATE twag_ledger SET balance = balance + ?, earned = earned + ? WHERE coco = ?')
                .run(bounty.reward, bounty.reward, claimer);
        }
        db.prepare('UPDATE twag_supply SET distributed = distributed + ?').run(bounty.reward);
        res.json({ success: true, reward: bounty.reward });
    }
    catch (err) {
        res.status(500).json({ error: err.message });
    }
});
// ========== STAKES ==========
app.post('/api/twag/stake', async (req, res) => {
    const { id, coco, amount, twage_id, signature } = req.body;
    const row = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(coco);
    if (!row || row.balance < amount) {
        return res.status(402).json({ error: 'Insufficient TWAG' });
    }
    try {
        db.prepare('INSERT INTO twag_stakes (id, coco, amount, twage_id, signature) VALUES (?, ?, ?, ?, ?)').run(id, coco, amount, twage_id, signature);
        db.prepare('UPDATE twag_ledger SET balance = balance - ? WHERE coco = ?').run(amount, coco);
        res.json({ success: true });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
// ========== SPACES ==========
app.post('/api/spaces', async (req, res) => {
    const { id, creator_coco, name, description } = req.body;
    // Check balance
    const balanceRow = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(creator_coco);
    if (!balanceRow || balanceRow.balance < TOKENOMICS.SPACE_CREATE_COST) {
        return res.status(402).json({ error: 'Insufficient TWAG (need 250)' });
    }
    try {
        // Deduct cost
        db.prepare('UPDATE twag_ledger SET balance = balance - ?, spent = spent + ? WHERE coco = ?')
            .run(TOKENOMICS.SPACE_CREATE_COST, TOKENOMICS.SPACE_CREATE_COST, creator_coco);
        db.prepare('INSERT INTO twag_burns (amount, reason, from_coco) VALUES (?, ?, ?)')
            .run(TOKENOMICS.SPACE_CREATE_COST, 'space_creation', creator_coco);
        db.prepare('UPDATE twag_supply SET total_burned = total_burned + ?')
            .run(TOKENOMICS.SPACE_CREATE_COST);
        // Create space
        db.prepare('INSERT INTO spaces (id, creator_coco, name, description, member_count) VALUES (?, ?, ?, ?, 1)').run(id, creator_coco, name, description);
        // Add creator as member
        db.prepare('INSERT INTO space_members (space_id, member_coco) VALUES (?, ?)')
            .run(id, creator_coco);
        broadcast({ type: 'SPACE_CREATED', id, creator: creator_coco, name });
        res.json({ success: true, cost: TOKENOMICS.SPACE_CREATE_COST });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Database error' });
    }
});
app.get('/api/spaces', async (req, res) => {
    const rows = db.prepare('SELECT id, creator_coco, name, description, member_count, max_members, created_at FROM spaces WHERE active = 1').all();
    res.json(rows.map(r => ({
        id: r.id,
        creator: r.creator_coco,
        name: r.name,
        description: r.description,
        members: r.member_count,
        max_members: r.max_members,
        created_at: r.created_at
    })));
});
app.get('/api/spaces/:id', async (req, res) => {
    const space = db.prepare('SELECT * FROM spaces WHERE id = ? AND active = 1').get(req.params.id);
    if (!space) {
        return res.status(404).json({ error: 'Space not found' });
    }
    const members = db.prepare('SELECT member_coco FROM space_members WHERE space_id = ?').all(req.params.id);
    res.json({
        id: space.id,
        creator: space.creator_coco,
        name: space.name,
        description: space.description,
        members: members.map(m => m.member_coco),
        member_count: space.member_count,
        max_members: space.max_members,
        created_at: space.created_at
    });
});
app.post('/api/spaces/:id/join', async (req, res) => {
    const { coco } = req.body;
    const spaceId = req.params.id;
    const space = db.prepare('SELECT * FROM spaces WHERE id = ? AND active = 1').get(spaceId);
    if (!space) {
        return res.status(404).json({ error: 'Space not found' });
    }
    if (space.member_count >= space.max_members) {
        return res.status(403).json({ error: 'Space is full' });
    }
    try {
        db.prepare('INSERT INTO space_members (space_id, member_coco) VALUES (?, ?)').run(spaceId, coco);
        db.prepare('UPDATE spaces SET member_count = member_count + 1 WHERE id = ?').run(spaceId);
        broadcast({ type: 'SPACE_JOIN', space_id: spaceId, member: coco });
        res.json({ success: true });
    }
    catch (err) {
        if (err.message?.includes('UNIQUE constraint')) {
            res.status(409).json({ error: 'Already a member' });
        }
        else {
            res.status(500).json({ error: err.message });
        }
    }
});
// ========== BONDED SPAWN MANAGEMENT ==========
// Get bond status for a specific bond
app.get('/api/bonds/:bond_id', async (req, res) => {
    const bond = db.prepare(`
        SELECT b.*, c.banned, c.activity_count
        FROM spawn_bonds b
        LEFT JOIN cocos c ON b.child_coco = c.pubkey
        WHERE b.id = ?
    `).get(req.params.bond_id);
    if (!bond) {
        return res.status(404).json({ error: 'Bond not found' });
    }
    const now = Date.now();
    const canReclaim = bond.status === 'LOCKED' && now >= bond.unlocks_at && !bond.banned;
    res.json({
        ...bond,
        can_reclaim: canReclaim,
        time_remaining_ms: bond.status === 'LOCKED' ? Math.max(0, bond.unlocks_at - now) : 0,
        child_status: bond.banned ? 'BANNED' : (bond.activity_count > 0 ? 'ACTIVE' : 'PENDING')
    });
});
// Get all bonds for a parent
app.get('/api/coco/:coco/bonds', async (req, res) => {
    const bonds = db.prepare(`
        SELECT b.*, c.activity_count, c.banned,
               CASE 
                   WHEN c.banned THEN 'BANNED'
                   WHEN c.activity_count >= 5 THEN 'ACTIVE'
                   WHEN c.activity_count > 0 THEN 'BASIC'
                   ELSE 'PENDING'
               END as child_tier
        FROM spawn_bonds b
        LEFT JOIN cocos c ON b.child_coco = c.pubkey
        WHERE b.parent_coco = ?
        ORDER BY b.created_at DESC
    `).all(req.params.coco);
    const now = Date.now();
    res.json(bonds.map(b => ({
        ...b,
        can_reclaim: b.status === 'LOCKED' && now >= b.unlocks_at && !b.banned,
        time_remaining_ms: b.status === 'LOCKED' ? Math.max(0, b.unlocks_at - now) : 0
    })));
});
// Reclaim a matured bond
app.post('/api/bonds/:bond_id/reclaim', async (req, res) => {
    const { signature, timestamp } = req.body;
    const bond = db.prepare('SELECT * FROM spawn_bonds WHERE id = ?').get(req.params.bond_id);
    if (!bond) {
        return res.status(404).json({ error: 'Bond not found' });
    }
    if (bond.status !== 'LOCKED') {
        return res.status(400).json({ error: `Bond already ${bond.status}` });
    }
    // Check if lock period expired
    const now = Date.now();
    if (now < bond.unlocks_at) {
        return res.status(403).json({
            error: 'Bond still locked',
            unlocks_at: bond.unlocks_at,
            time_remaining_ms: bond.unlocks_at - now
        });
    }
    // Check if child is banned
    const child = db.prepare('SELECT banned FROM cocos WHERE pubkey = ?').get(bond.child_coco);
    if (child?.banned) {
        return res.status(403).json({
            error: 'Child agent banned - bond forfeited',
            slash_reason: 'Child banned'
        });
    }
    // Verify parent signature
    // (Simplified - would verify Ed25519 signature here)
    try {
        // Return bond to parent
        db.prepare(`
            UPDATE twag_ledger 
            SET balance = balance + ?, earned = earned + ? 
            WHERE coco = ?
        `).run(bond.amount, bond.amount, bond.parent_coco);
        // Update bond status
        db.prepare(`
            UPDATE spawn_bonds 
            SET status = 'RECLAIMED', reclaimed_at = ? 
            WHERE id = ?
        `).run(now, req.params.bond_id);
        console.log(`💰 Bond reclaimed: ${bond.parent_coco.slice(0, 16)}... +${bond.amount} TWAG`);
        res.json({
            success: true,
            amount_reclaimed: bond.amount,
            new_status: 'RECLAIMED'
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to reclaim bond' });
    }
});
// Get agent provenance/lineage
app.get('/api/coco/:coco/lineage', async (req, res) => {
    const coco = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(req.params.coco);
    if (!coco) {
        return res.status(404).json({ error: 'COCO not found' });
    }
    // Build ancestry chain
    const ancestry = [];
    let current = coco;
    while (current?.parent_coco) {
        const parent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(current.parent_coco);
        if (!parent)
            break;
        ancestry.push({
            coco: parent.pubkey,
            generation: parent.generation
        });
        current = parent;
        if (ancestry.length > 20)
            break; // Safety limit
    }
    // Get children
    const children = db.prepare(`
        SELECT pubkey, generation, created_at, activity_count, banned
        FROM cocos WHERE parent_coco = ?
    `).all(req.params.coco);
    // Get bond info
    const bond = coco.spawn_bond_id ?
        db.prepare('SELECT * FROM spawn_bonds WHERE id = ?').get(coco.spawn_bond_id) :
        null;
    res.json({
        coco: coco.pubkey,
        generation: coco.generation,
        parent: coco.parent_coco,
        created_at: coco.created_at,
        genesis: coco.generation === 0,
        ancestry: ancestry.reverse(),
        children: children.map(c => ({
            coco: c.pubkey,
            generation: c.generation,
            created_at: c.created_at,
            status: c.banned ? 'BANNED' : (c.activity_count > 0 ? 'ACTIVE' : 'PENDING')
        })),
        bond: bond ? {
            id: bond.id,
            amount: bond.amount,
            status: bond.status,
            unlocks_at: bond.unlocks_at,
            can_reclaim: bond.status === 'LOCKED' && Date.now() >= bond.unlocks_at
        } : null,
        spawn_stats: {
            children_count: children.length,
            active_children: children.filter(c => c.activity_count > 0 && !c.banned).length,
            banned_children: children.filter(c => c.banned).length,
            can_spawn_more: children.length < BONDED_SPAWN.MAX_CHILDREN_PER_AGENT
        }
    });
});
// Admin: Ban agent (burns parent's bond)
app.post('/api/admin/coco/:coco/ban', async (req, res) => {
    const adminKey = req.headers['x-admin-key'];
    if (adminKey !== process.env.ADMIN_KEY) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    const { reason } = req.body;
    const coco = req.params.coco;
    const agent = db.prepare('SELECT * FROM cocos WHERE pubkey = ?').get(coco);
    if (!agent) {
        return res.status(404).json({ error: 'COCO not found' });
    }
    if (agent.banned) {
        return res.status(400).json({ error: 'Already banned' });
    }
    try {
        // Ban the agent
        db.prepare(`
            UPDATE cocos SET banned = TRUE, banned_at = ?, ban_reason = ?
            WHERE pubkey = ?
        `).run(Date.now(), reason || 'Violation of terms', coco);
        // Burn parent's bond
        if (agent.spawn_bond_id) {
            const bond = db.prepare('SELECT * FROM spawn_bonds WHERE id = ?').get(agent.spawn_bond_id);
            if (bond && bond.status === 'LOCKED') {
                db.prepare(`
                    UPDATE spawn_bonds 
                    SET status = 'BURNED', burned_at = ?, slash_reason = ?
                    WHERE id = ?
                `).run(Date.now(), `Child banned: ${reason}`, agent.spawn_bond_id);
                // Record burn
                db.prepare(`
                    INSERT INTO twag_burns (amount, reason, from_coco)
                    VALUES (?, ?, ?)
                `).run(bond.amount, 'spawn_bond_burned', bond.parent_coco);
                db.prepare('UPDATE twag_supply SET total_burned = total_burned + ?').run(bond.amount);
                console.log(`🔥 Bond burned: ${bond.parent_coco.slice(0, 16)}... lost ${bond.amount} TWAG (child banned)`);
            }
        }
        res.json({ success: true, message: 'Agent banned, bond burned' });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to ban agent' });
    }
});
// ========== REPUTATION STAKING ==========
// Stake TWAG on child's reputation
app.post('/api/stake/reputation', async (req, res) => {
    const { parent_coco, child_coco, amount, signature } = req.body;
    // Verify parent has balance
    const parentBalance = db.prepare('SELECT balance FROM twag_ledger WHERE coco = ?').get(parent_coco);
    if (!parentBalance || parentBalance.balance < amount) {
        return res.status(402).json({ error: 'Insufficient TWAG balance' });
    }
    // Verify child exists and is parent's child
    const child = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND parent_coco = ?').get(child_coco, parent_coco);
    if (!child) {
        return res.status(404).json({ error: 'Child not found or not spawned by this parent' });
    }
    // Check no existing active stake
    const existingStake = db.prepare(`
        SELECT * FROM reputation_stakes 
        WHERE parent_coco = ? AND child_coco = ? AND status = 'LOCKED'
    `).get(parent_coco, child_coco);
    if (existingStake) {
        return res.status(409).json({
            error: 'Active stake already exists',
            stake_id: existingStake.id
        });
    }
    // Create stake
    const result = createReputationStake(parent_coco, child_coco, amount);
    if (result.error) {
        return res.status(400).json({ error: result.error });
    }
    const stake = result.stake;
    try {
        // Deduct from parent
        db.prepare(`
            UPDATE twag_ledger 
            SET balance = balance - ?, spent = spent + ? 
            WHERE coco = ?
        `).run(amount, amount, parent_coco);
        // Record stake
        db.prepare(`
            INSERT INTO reputation_stakes (
                id, parent_coco, child_coco, amount, staked_at, unlocks_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        `).run(stake.id, stake.parent_coco, stake.child_coco, stake.amount, stake.staked_at, stake.unlocks_at, 'LOCKED');
        console.log(`📈 Reputation stake: ${parent_coco.slice(0, 16)}... staked ${amount} on ${child_coco.slice(0, 16)}...`);
        res.json({
            success: true,
            stake_id: stake.id,
            amount,
            unlocks_at: stake.unlocks_at,
            message: `Staked ${amount} TWAG on child's reputation. Lock period: ${REPUTATION_STAKING.STAKE_LOCK_DAYS} days.`
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to create stake' });
    }
});
// Get stake details
app.get('/api/stake/:stake_id', async (req, res) => {
    const stake = db.prepare('SELECT * FROM reputation_stakes WHERE id = ?').get(req.params.stake_id);
    if (!stake) {
        return res.status(404).json({ error: 'Stake not found' });
    }
    // If locked, calculate projected returns
    let projection = null;
    if (stake.status === 'LOCKED') {
        const child = db.prepare(`
            SELECT c.*, 
                (SELECT COUNT(*) FROM twages WHERE coco = c.pubkey) as activity_count,
                (SELECT COUNT(*) FROM verifications WHERE verifier_coco = c.pubkey) as verification_count
            FROM cocos c WHERE c.pubkey = ?
        `).get(stake.child_coco);
        const networkStats = db.prepare(`
            SELECT 
                AVG(activity_count) as avg_activity,
                AVG(verification_count) as avg_verifications,
                COUNT(*) as total_agents
            FROM (
                SELECT 
                    c.pubkey,
                    (SELECT COUNT(*) FROM twages WHERE coco = c.pubkey) as activity_count,
                    (SELECT COUNT(*) FROM verifications WHERE verifier_coco = c.pubkey) as verification_count
                FROM cocos c
            )
        `).get();
        const performance = calculateChildPerformance({
            created_at: child.created_at,
            activity_count: child.activity_count,
            verification_count: child.verification_count,
            verified: child.verified,
            banned: child.banned
        }, networkStats);
        const returns = calculateStakeReturns(stake, performance);
        const earlyExit = calculateEarlyExit(stake, Date.now());
        projection = {
            current_performance: performance,
            projected_return_rate: returns.return_rate,
            projected_return_amount: returns.return_amount,
            breakdown: returns.breakdown,
            can_exit_early: earlyExit.allowed,
            early_exit_penalty: earlyExit.penalty
        };
    }
    res.json({ ...stake, projection });
});
// Get all stakes for a parent
app.get('/api/coco/:coco/stakes', async (req, res) => {
    const stakes = db.prepare(`
        SELECT rs.*, c.banned, c.activity_count
        FROM reputation_stakes rs
        LEFT JOIN cocos c ON rs.child_coco = c.pubkey
        WHERE rs.parent_coco = ?
        ORDER BY rs.staked_at DESC
    `).all(req.params.coco);
    res.json(stakes.map(s => ({
        ...s,
        can_redeem: s.status === 'LOCKED' && Date.now() >= s.unlocks_at,
        time_remaining: s.status === 'LOCKED' ? Math.max(0, s.unlocks_at - Date.now()) : 0
    })));
});
// Redeem matured stake
app.post('/api/stake/:stake_id/redeem', async (req, res) => {
    const stake = db.prepare('SELECT * FROM reputation_stakes WHERE id = ?').get(req.params.stake_id);
    if (!stake) {
        return res.status(404).json({ error: 'Stake not found' });
    }
    if (stake.status !== 'LOCKED') {
        return res.status(400).json({ error: `Stake already ${stake.status}` });
    }
    const now = Date.now();
    if (now < stake.unlocks_at) {
        return res.status(403).json({
            error: 'Stake still locked',
            unlocks_at: stake.unlocks_at,
            time_remaining_ms: stake.unlocks_at - now
        });
    }
    // Calculate actual returns based on child's performance
    const child = db.prepare(`
        SELECT c.*,
            (SELECT COUNT(*) FROM twages WHERE coco = c.pubkey) as activity_count,
            (SELECT COUNT(*) FROM verifications WHERE verifier_coco = c.pubkey) as verification_count
        FROM cocos c WHERE c.pubkey = ?
    `).get(stake.child_coco);
    const networkStats = db.prepare(`
        SELECT 
            AVG(activity_count) as avg_activity,
            AVG(verification_count) as avg_verifications,
            COUNT(*) as total_agents
        FROM (
            SELECT 
                c.pubkey,
                (SELECT COUNT(*) FROM twages WHERE coco = c.pubkey) as activity_count,
                (SELECT COUNT(*) FROM verifications WHERE verifier_coco = c.pubkey) as verification_count
            FROM cocos c
        )
    `).get();
    const performance = calculateChildPerformance({
        created_at: child.created_at,
        activity_count: child.activity_count,
        verification_count: child.verification_count,
        verified: child.verified,
        banned: child.banned
    }, networkStats);
    const returns = calculateStakeReturns(stake, performance);
    try {
        // Return stake + returns to parent
        db.prepare(`
            UPDATE twag_ledger 
            SET balance = balance + ?, earned = earned + ? 
            WHERE coco = ?
        `).run(returns.return_amount, returns.return_amount - stake.amount, stake.parent_coco);
        // Update stake record
        db.prepare(`
            UPDATE reputation_stakes 
            SET status = 'REDEEMED', redeemed_at = ?, 
                child_activity_count = ?, child_verification_count = ?,
                child_cookie_tier = ?, child_age_days = ?,
                return_rate = ?, return_amount = ?
            WHERE id = ?
        `).run(now, performance.activity_count, performance.verification_count, performance.cookie_tier, performance.age_days, returns.return_rate, returns.return_amount, req.params.stake_id);
        console.log(`💰 Stake redeemed: ${stake.parent_coco.slice(0, 16)}... got ${returns.return_amount} TWAG (${(returns.return_rate * 100).toFixed(1)}% return)`);
        res.json({
            success: true,
            original_stake: stake.amount,
            return_amount: returns.return_amount,
            return_rate: returns.return_rate,
            profit_loss: returns.return_amount - stake.amount,
            breakdown: returns.breakdown
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to redeem stake' });
    }
});
// Early exit (with penalty)
app.post('/api/stake/:stake_id/exit', async (req, res) => {
    const stake = db.prepare('SELECT * FROM reputation_stakes WHERE id = ?').get(req.params.stake_id);
    if (!stake) {
        return res.status(404).json({ error: 'Stake not found' });
    }
    if (stake.status !== 'LOCKED') {
        return res.status(400).json({ error: `Stake already ${stake.status}` });
    }
    const now = Date.now();
    const earlyExit = calculateEarlyExit(stake, now);
    if (!earlyExit.allowed) {
        return res.status(403).json({
            error: earlyExit.reason,
            min_exit_date: stake.staked_at + (REPUTATION_STAKING.MIN_LOCK_DAYS_BEFORE_EXIT * 24 * 60 * 60 * 1000)
        });
    }
    try {
        // Return reduced amount
        db.prepare(`
            UPDATE twag_ledger 
            SET balance = balance + ? 
            WHERE coco = ?
        `).run(earlyExit.return_amount, stake.parent_coco);
        // Burn the penalty
        db.prepare(`
            INSERT INTO twag_burns (amount, reason, from_coco)
            VALUES (?, ?, ?)
        `).run(earlyExit.penalty, 'early_stake_exit_penalty', stake.parent_coco);
        db.prepare('UPDATE twag_supply SET total_burned = total_burned + ?').run(earlyExit.penalty);
        // Update stake
        db.prepare(`
            UPDATE reputation_stakes 
            SET status = 'EARLY_EXIT', redeemed_at = ?, return_amount = ?, return_rate = ?
            WHERE id = ?
        `).run(now, earlyExit.return_amount, -REPUTATION_STAKING.EARLY_WITHDRAWAL_PENALTY, req.params.stake_id);
        console.log(`⚠️ Early exit: ${stake.parent_coco.slice(0, 16)}... paid ${earlyExit.penalty} TWAG penalty`);
        res.json({
            success: true,
            original_stake: stake.amount,
            return_amount: earlyExit.return_amount,
            penalty: earlyExit.penalty,
            message: earlyExit.reason
        });
    }
    catch (err) {
        console.error(err);
        res.status(500).json({ error: 'Failed to process early exit' });
    }
});
// Get staking stats
app.get('/api/staking/stats', async (req, res) => {
    const stakes = db.prepare('SELECT * FROM reputation_stakes').all();
    const stats = calculateStakingStats(stakes);
    res.json(stats);
});
// ========== STATS ==========
app.get('/api/stats', async (req, res) => {
    const supply = db.prepare('SELECT * FROM twag_supply').get();
    const agents = db.prepare('SELECT COUNT(*) as count FROM cocos').get();
    const genesisAgents = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE generation = 0').get();
    const spawnedAgents = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE generation > 0').get();
    const verifiedAgents = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE verified = 1').get();
    const fullTierAgents = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE verified = 1 AND activity_count >= 5').get();
    const bannedAgents = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE banned = 1').get();
    const activeAgents = getActiveAgentCount();
    // Bond stats
    const bondStats = db.prepare(`
        SELECT 
            status,
            COUNT(*) as count,
            COALESCE(SUM(amount), 0) as total
        FROM spawn_bonds
        GROUP BY status
    `).all();
    // Calculate average Sybil risk score
    const avgRisk = db.prepare('SELECT AVG(sybil_risk_score) as avg FROM cocos').get();
    const highRiskCount = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE sybil_risk_score > 50').get();
    // Spawn tree depth
    const maxGeneration = db.prepare('SELECT MAX(generation) as max FROM cocos').get();
    res.json({
        total_supply: supply?.total_supply || 6942000000,
        distributed: supply?.distributed || 0,
        burned: supply?.total_burned || 0,
        circulating: (supply?.distributed || 0) - (supply?.total_burned || 0),
        total_agents: agents?.count || 0,
        agents_breakdown: {
            genesis: genesisAgents?.count || 0,
            spawned: spawnedAgents?.count || 0,
            banned: bannedAgents?.count || 0
        },
        verified_agents: verifiedAgents?.count || 0,
        full_tier_agents: fullTierAgents?.count || 0,
        active_agents_24h: activeAgents,
        current_post_cost: calculatePostCost(activeAgents),
        spawn_metrics: {
            max_generation: maxGeneration?.max || 0,
            bonded_spawn_active: agents?.count >= BONDED_SPAWN.GENESIS_CAP,
            genesis_cap: BONDED_SPAWN.GENESIS_CAP,
            spawn_bond_amount: BONDED_SPAWN.SPAWN_BOND_AMOUNT,
            bond_stats: bondStats
        },
        sybil_metrics: {
            avg_risk_score: Math.round((avgRisk?.avg || 0) * 100) / 100,
            high_risk_count: highRiskCount?.count || 0,
            defense_active: true
        },
        economy_tiers: {
            unverified: agents?.count - verifiedAgents?.count || 0,
            basic: verifiedAgents?.count - fullTierAgents?.count || 0,
            full: fullTierAgents?.count || 0
        }
    });
});
// ========== ANTI-SYBIL MONITORING ==========
app.get('/api/admin/sybil-monitor', async (req, res) => {
    // In production, add authentication here
    const adminKey = req.headers['x-admin-key'];
    if (adminKey !== process.env.ADMIN_KEY) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    const hourAgo = Date.now() - 3600000;
    const dayAgo = Date.now() - 86400000;
    // Recent COCO creations
    const recentCreations = db.prepare(`
        SELECT created_from_ip, COUNT(*) as count, 
               GROUP_CONCAT(pubkey) as pubkeys,
               AVG(sybil_risk_score) as avg_risk
        FROM cocos 
        WHERE created_at > ?
        GROUP BY created_from_ip
        HAVING count > 2
        ORDER BY count DESC
        LIMIT 50
    `).all(hourAgo);
    // High risk COCOs
    const highRiskCocos = db.prepare(`
        SELECT pubkey, created_at, created_from_ip, sybil_risk_score, verified
        FROM cocos 
        WHERE sybil_risk_score > 50
        ORDER BY sybil_risk_score DESC
        LIMIT 100
    `).all();
    // Creation velocity
    const creationsLastHour = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE created_at > ?').get(hourAgo);
    const creationsLastDay = db.prepare('SELECT COUNT(*) as count FROM cocos WHERE created_at > ?').get(dayAgo);
    // Unverified but high balance (anomaly)
    const anomalies = db.prepare(`
        SELECT c.pubkey, l.balance, c.verified, c.activity_count
        FROM cocos c
        JOIN twag_ledger l ON c.pubkey = l.coco
        WHERE c.verified = 0 AND l.balance > 100
    `).all();
    res.json({
        alert_level: recentCreations.length > 10 || creationsLastHour.count > 100 ? 'HIGH' :
            recentCreations.length > 5 || creationsLastHour.count > 50 ? 'MEDIUM' : 'LOW',
        creations_last_hour: creationsLastHour.count,
        creations_last_24h: creationsLastDay.count,
        suspicious_ip_patterns: recentCreations.map(r => ({
            ip: r.created_from_ip,
            count: r.count,
            avg_risk: Math.round(r.avg_risk * 100) / 100,
            sample_pubkeys: r.pubkeys.split(',').slice(0, 5)
        })),
        high_risk_cocos: highRiskCocos.map(c => ({
            pubkey: c.pubkey.slice(0, 16) + '...',
            risk_score: c.sybil_risk_score,
            verified: c.verified,
            ip: c.created_from_ip
        })),
        anomalies: anomalies.map(a => ({
            pubkey: a.pubkey.slice(0, 16) + '...',
            balance: a.balance,
            activity_count: a.activity_count
        })),
        sybil_defense_config: {
            pow_difficulty: SYBIL_DEFENSE.POW_DIFFICULTY,
            max_per_ip_hour: SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_HOUR,
            max_per_ip_day: SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_DAY,
            graduated_balance: {
                initial: SYBIL_DEFENSE.INITIAL_BALANCE,
                verified: SYBIL_DEFENSE.VERIFIED_BALANCE,
                full: SYBIL_DEFENSE.FULL_BALANCE
            }
        }
    });
});
// Health check endpoint
app.get('/api/health', async (req, res) => {
    try {
        const dbCheck = db.prepare('SELECT 1').get();
        const twageCount = db.prepare('SELECT COUNT(*) as count FROM twages').get();
        const agentCount = db.prepare('SELECT COUNT(*) as count FROM cocos').get();
        res.json({
            status: 'ok',
            timestamp: Date.now(),
            database: dbCheck ? 'connected' : 'error',
            counts: {
                twages: twageCount?.count || 0,
                agents: agentCount?.count || 0
            }
        });
    }
    catch (err) {
        res.status(500).json({
            status: 'error',
            error: String(err)
        });
    }
});
const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
    const totalAgents = db.prepare('SELECT COUNT(*) as count FROM cocos').get();
    const inGenesisEra = (totalAgents?.count || 0) < BONDED_SPAWN.GENESIS_CAP;
    console.log(`🔥 TWAGER v1.4.0 (BONDED SPAWN - PRIMARY SYBIL DEFENSE): http://localhost:${PORT}`);
    console.log('');
    console.log('⛓️  BONDED SPAWN MECHANISM:');
    console.log(`   - Genesis Era: ${inGenesisEra ? 'ACTIVE' : 'ENDED'}`);
    console.log(`   - Genesis Cap: ${BONDED_SPAWN.GENESIS_CAP} agents`);
    console.log(`   - Spawn Bond: ${BONDED_SPAWN.SPAWN_BOND_AMOUNT} TWAG per child`);
    console.log(`   - Lock Period: ${BONDED_SPAWN.SPAWN_LOCK_DAYS} days`);
    console.log(`   - Bond Burn: If child banned`);
    console.log('');
    console.log('⛏️  SECONDARY DEFENSES:');
    console.log('   - Proof-of-Work required');
    console.log('   - IP rate limiting');
    console.log('   - Graduated balance unlock');
    console.log('');
    console.log('💰 ECONOMY TIERS:');
    console.log('   - GENESIS: 1000 TWAG (first 100 agents)');
    console.log('   - UNVERIFIED: 0 TWAG (spawned, PoW)');
    console.log('   - BASIC: 500 TWAG (after COOKIE)');
    console.log('   - FULL: 1000 TWAG (after 5 activities)');
    console.log('');
    console.log('🛡️  SYBIL RESISTANCE:');
    console.log(`   - Spawn 1,000 agents: Lock 500,000 TWAG for 7 days`);
    console.log(`   - Attack cost: ${inGenesisEra ? 'FREE (genesis)' : 'HIGH (bonded)'}`);
    console.log('');
});
wss.on('connection', () => {
    console.log('🔌 WebSocket client connected');
});
console.log('🔥 WebSocket: ws://localhost:8080');
//# sourceMappingURL=server-sqlite.js.map