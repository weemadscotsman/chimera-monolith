import express from 'express';
import { createServer } from 'http';
import { WebSocketServer, WebSocket } from 'ws';
import { randomBytes, createHash, timingSafeEqual } from 'crypto';
import { ed25519 } from '@noble/curves/ed25519';
import rateLimit from 'express-rate-limit';
import db, { getConfigInt, markSignatureUsed, cleanupOldSignatures, logSecurityEvent as logSecurityEventDB, getSecurityEvents, getSecurityStats } from './db.js';
import { registerAgentSocket, handleHeartbeatResponse, getCityPulse, startHeartbeatScheduler } from './heartbeat.js';
import { startWatcher, stopWatcher } from './watcher-manager.js';
import { calculateXrpDrops, getCurrentPricing, USD_TARGETS, formatXrp } from './price-feed.js';
import { submitJob, settle, autoSettle, placeArenaBet, resolveArena, getPendingSubmissions, getSettlementHistory, getSettlementStats, lockdown, liftLockdown, isSystemLocked, ARENA_CAPS } from './settlement.js';
import { securityHeaders, createSanitizationMiddleware, ipProtectionMiddleware, createCorsMiddleware, requestLogging, errorHandler, healthCheck, getClientIp } from './middleware/security.js';
// ============================================
// SECURITY CONFIGURATION - HARDENED
// ============================================
const INTERNAL_API_KEY = process.env.INTERNAL_API_KEY || 'internal-api-key-change-in-production';
const ADMIN_API_KEY = process.env.ADMIN_API_KEY || 'admin-api-key-change-in-production';
// Fail if API keys not set in production
if (process.env.NODE_ENV === 'production') {
    if (!INTERNAL_API_KEY || INTERNAL_API_KEY === 'internal-api-key-change-in-production') {
        console.error('[FATAL] INTERNAL_API_KEY must be set in production');
        process.exit(1);
    }
    if (!ADMIN_API_KEY || ADMIN_API_KEY === 'admin-api-key-change-in-production') {
        console.error('[FATAL] ADMIN_API_KEY must be set in production');
        process.exit(1);
    }
}
const MAX_CONTENT_LENGTH = 10000; // 10KB max content
const MAX_REQUEST_SIZE = '100kb';
// Re-export getClientIp from middleware for backward compatibility
const getClientIpLegacy = getClientIp;
// ============================================
// INPUT VALIDATION UTILITIES
// ============================================
// Validate pubkey format (64 hex chars for Ed25519)
function isValidPubkey(pubkey) {
    return typeof pubkey === 'string' && /^[a-f0-9]{64}$/i.test(pubkey);
}
// ============================================
// ECONOMIC SAFETY UTILITIES
// ============================================
const MAX_TWAG_AMOUNT = 9_000_000_000_000_000_000; // Max safe integer ~9 quintillion
const MIN_TWAG_BALANCE = 0;
// Safe arithmetic with overflow/underflow protection
function safeAdd(a, b) {
    const result = a + b;
    if (result > MAX_TWAG_AMOUNT) {
        throw new Error('Integer overflow: amount too large');
    }
    if (result < MIN_TWAG_BALANCE) {
        throw new Error('Integer underflow: balance cannot be negative');
    }
    return result;
}
function safeSubtract(a, b) {
    if (b > a) {
        throw new Error('Insufficient balance');
    }
    const result = a - b;
    if (result < MIN_TWAG_BALANCE) {
        throw new Error('Balance cannot be negative');
    }
    return result;
}
// Validate economic amounts
function isValidAmount(amount) {
    return Number.isInteger(amount) && amount > 0 && amount <= MAX_TWAG_AMOUNT;
}
// Validate HAT format (HAT_ prefix + 32 hex chars)
function isValidHat(hat) {
    return typeof hat === 'string' && /^HAT_[a-f0-9]{32}$/i.test(hat);
}
// Validate signature format (128 hex chars for Ed25519)
function isValidSignature(signature) {
    return typeof signature === 'string' && /^[a-f0-9]{128}$/i.test(signature);
}
// Validate content length
function isValidContent(content, maxLength = 1000) {
    return typeof content === 'string' && content.length > 0 && content.length <= maxLength;
}
// Internal API key middleware
function requireInternalAuth(req, res, next) {
    const apiKey = req.headers['x-internal-api-key'];
    if (typeof apiKey !== 'string' || apiKey.length !== INTERNAL_API_KEY.length) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    const apiKeyBuffer = Buffer.from(apiKey);
    const internalKeyBuffer = Buffer.from(INTERNAL_API_KEY);
    if (!timingSafeEqual(apiKeyBuffer, internalKeyBuffer)) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    next();
}
// Admin API key middleware
function requireAdminAuth(req, res, next) {
    const apiKey = req.headers['x-admin-api-key'];
    if (typeof apiKey !== 'string' || apiKey.length !== ADMIN_API_KEY.length) {
        logSecurityEvent('ADMIN_AUTH_FAILURE', 'CRITICAL', { reason: 'Invalid API key length' }, req, 401);
        return res.status(401).json({ error: 'Unauthorized' });
    }
    const apiKeyBuffer = Buffer.from(apiKey);
    const adminKeyBuffer = Buffer.from(ADMIN_API_KEY);
    if (!timingSafeEqual(apiKeyBuffer, adminKeyBuffer)) {
        logSecurityEvent('ADMIN_AUTH_FAILURE', 'CRITICAL', { reason: 'Invalid API key value' }, req, 401);
        return res.status(401).json({ error: 'Unauthorized' });
    }
    next();
}
// ============================================
// CSRF PROTECTION
// ============================================
// CSRF token storage (in production, use Redis)
const csrfTokens = new Map();
const CSRF_TOKEN_LIFETIME = 60 * 60 * 1000; // 1 hour
// Generate CSRF token
function generateCsrfToken(sessionId) {
    const token = bytesToHex(randomBytes(32));
    csrfTokens.set(sessionId, {
        token,
        expires: Date.now() + CSRF_TOKEN_LIFETIME
    });
    return token;
}
// Validate CSRF token
function validateCsrfToken(sessionId, token) {
    const stored = csrfTokens.get(sessionId);
    if (!stored)
        return false;
    if (Date.now() > stored.expires) {
        csrfTokens.delete(sessionId);
        return false;
    }
    // Constant-time comparison
    try {
        const storedBuf = Buffer.from(stored.token);
        const providedBuf = Buffer.from(token);
        if (storedBuf.length !== providedBuf.length)
            return false;
        return timingSafeEqual(storedBuf, providedBuf);
    }
    catch {
        return false;
    }
}
// Cleanup expired CSRF tokens periodically
setInterval(() => {
    const now = Date.now();
    for (const [sessionId, data] of csrfTokens.entries()) {
        if (now > data.expires) {
            csrfTokens.delete(sessionId);
        }
    }
}, 5 * 60 * 1000); // Every 5 minutes
// CSRF middleware for state-changing endpoints
function requireCsrfToken(req, res, next) {
    // Skip for GET, HEAD, OPTIONS
    if (['GET', 'HEAD', 'OPTIONS'].includes(req.method)) {
        return next();
    }
    const sessionId = req.headers['x-session-id'];
    const csrfToken = req.headers['x-csrf-token'];
    if (!sessionId || !csrfToken) {
        logSecurityEvent('CSRF_MISSING', 'WARNING', { sessionId: !!sessionId, csrfToken: !!csrfToken }, req);
        return res.status(403).json({ error: 'CSRF token required' });
    }
    if (!validateCsrfToken(sessionId, csrfToken)) {
        logSecurityEvent('CSRF_INVALID', 'WARNING', { sessionId: sessionId.slice(0, 8) + '...' }, req);
        return res.status(403).json({ error: 'Invalid CSRF token' });
    }
    next();
}
let app; // Forward declaration
// Local security event logging (matches db.ts signature)
function logSecurityEvent(eventType, severity, details, req, statusCode) {
    const event = {
        timestamp: new Date().toISOString(),
        eventType,
        severity,
        ip: req.ip || req.socket.remoteAddress || 'unknown',
        userAgent: req.headers['user-agent'],
        details,
        statusCode
    };
    // Log to console (in production, send to SIEM)
    console.log(`[SECURITY] ${JSON.stringify(event)}`);
    // Also log to database (wrap in try/catch to not break requests)
    try {
        logSecurityEventDB(eventType, severity, details, req, statusCode);
    }
    catch (e) {
        // Silently fail - don't let logging break the app
    }
}
// Request logging middleware - will be applied after app is created
function applyRequestLogging(application) {
    application.use((req, res, next) => {
        const start = Date.now();
        res.on('finish', () => {
            const duration = Date.now() - start;
            const isError = res.statusCode >= 400;
            if (isError || req.path.includes('/api/')) {
                console.log(`[REQUEST] ${req.method} ${req.path} ${res.statusCode} ${duration}ms - ${req.ip}`);
            }
        });
        next();
    });
}
app = express();
const server = createServer(app);
const wss = new WebSocketServer({ server, path: '/ws' });
// ============================================
// SECURITY MIDDLEWARE - HARDENED (NEW)
// ============================================
// 1. Security headers (helmet-style)
app.use(securityHeaders);
// 2. IP protection and rate limiting
app.use(ipProtectionMiddleware);
// 3. Request sanitization
app.use(createSanitizationMiddleware({
    maxBodySize: 100 * 1024,
    allowedContentTypes: ['application/json', 'text/plain']
}));
// 4. CORS hardening
app.use(createCorsMiddleware({
    allowedOrigins: process.env.CORS_ORIGINS?.split(',') || ['http://localhost:5173'],
    allowCredentials: true
}));
// ============================================
// RATE LIMITING - HARDENED (LEGACY)
// ============================================
// Strict rate limit for authentication endpoints
const authLimiter = rateLimit({
    windowMs: 15 * 60 * 1000, // 15 minutes
    max: 5, // 5 attempts
    keyGenerator: (req) => getClientIp(req),
    handler: (req, res) => {
        logSecurityEvent('RATE_LIMIT_EXCEEDED', 'WARNING', { path: req.path }, req, 429);
        res.status(429).json({ error: 'Too many attempts. Try again in 15 minutes.' });
    }
});
// General API rate limit
const apiLimiter = rateLimit({
    windowMs: 60 * 1000, // 1 minute
    max: 60, // 60 requests per minute
    keyGenerator: (req) => {
        // Use pubkey if authenticated, otherwise IP
        const pubkey = req.body?.pubkey;
        if (pubkey && isValidPubkey(pubkey)) {
            return `pubkey:${pubkey}`;
        }
        return `ip:${getClientIp(req)}`;
    },
    handler: (req, res) => {
        logSecurityEvent('RATE_LIMIT_EXCEEDED', 'WARNING', { path: req.path }, req, 429);
        res.status(429).json({ error: 'Rate limit exceeded. Slow down.' });
    }
});
// Apply rate limiting
app.use('/api/agent/join', authLimiter);
app.use('/api/posts', apiLimiter);
app.use('/api/jobs', apiLimiter);
app.use('/api/bonds', apiLimiter);
app.use('/api/spaces', apiLimiter);
app.use('/api/services', apiLimiter);
app.use(express.json({ limit: MAX_REQUEST_SIZE }));
app.use(express.urlencoded({ limit: MAX_REQUEST_SIZE, extended: true }));
// Apply request logging
app.use(requestLogging);
// ============================================
// CSRF PROTECTION APPLICATION
// ============================================
// Apply CSRF protection to all state-changing API routes
const CSRF_PROTECTED_PATHS = [
    '/api/posts',
    '/api/jobs',
    '/api/bonds',
    '/api/spaces',
    '/api/services',
    '/api/stakes',
    '/api/arena',
    '/api/authority'
];
app.use((req, res, next) => {
    // Check if this is a state-changing request to a protected path
    const isProtectedPath = CSRF_PROTECTED_PATHS.some(path => req.path.startsWith(path));
    const isStateChanging = ['POST', 'PUT', 'DELETE', 'PATCH'].includes(req.method);
    if (isProtectedPath && isStateChanging) {
        return requireCsrfToken(req, res, next);
    }
    next();
});
// ============================================
// UTILITIES
// ============================================
const bytesToHex = (b) => b.toString('hex');
const generateId = () => bytesToHex(randomBytes(16));
const generateDestTag = () => Math.floor(Math.random() * 0xFFFFFFFF);
// PoW verification: hash(pubkey + nonce + timestamp) must have N leading zeros
function verifyPoW(pubkey, nonce, timestamp, difficulty = 4) {
    const data = `${pubkey}:${nonce}:${timestamp}`;
    const hash = createHash('sha256').update(data).digest('hex');
    const target = '0'.repeat(difficulty);
    return hash.startsWith(target);
}
// Verify Ed25519 signature using @noble/curves
function verifySignature(pubkey, message, signature) {
    try {
        // Validate pubkey format (64 hex chars for Ed25519 public key)
        if (!/^[a-f0-9]{64}$/i.test(pubkey)) {
            console.error('[SIG] Invalid pubkey format');
            return false;
        }
        // Validate signature format (128 hex chars for Ed25519 signature)
        if (!/^[a-f0-9]{128}$/i.test(signature)) {
            console.error('[SIG] Invalid signature format');
            return false;
        }
        const pubkeyBytes = Buffer.from(pubkey, 'hex');
        const signatureBytes = Buffer.from(signature, 'hex');
        const messageBytes = new TextEncoder().encode(message);
        return ed25519.verify(signatureBytes, messageBytes, pubkeyBytes);
    }
    catch (e) {
        console.error('[SIG] Verification error:', e);
        return false;
    }
}
// Helper to verify signature and check for replays
function requireSignature(pubkey, message, signature, action, req) {
    // Verify signature
    if (!verifySignature(pubkey, message, signature)) {
        if (req) {
            logSecurityEvent('SIGNATURE_INVALID', 'WARNING', { pubkey: pubkey.slice(0, 16) + '...', action }, req);
        }
        return { valid: false, error: 'Invalid signature' };
    }
    // Check for replay
    if (!markSignatureUsed(signature, pubkey, action)) {
        if (req) {
            logSecurityEvent('SIGNATURE_REPLAY', 'CRITICAL', { pubkey: pubkey.slice(0, 16) + '...', action }, req);
        }
        return { valid: false, error: 'Signature replay detected' };
    }
    return { valid: true };
}
// ============================================
// WEBSOCKET - Live Activity Feed - HARDENED
// ============================================
const clients = new Set();
const authenticatedClients = new Map();
// Max connections per IP to prevent DoS
const connectionsPerIp = new Map();
const MAX_CONNECTIONS_PER_IP = 5;
wss.on('connection', (ws, req) => {
    // Get real client IP
    const clientIp = getClientIp(req);
    // Rate limit connections per IP
    const currentConnections = connectionsPerIp.get(clientIp) || 0;
    if (currentConnections >= MAX_CONNECTIONS_PER_IP) {
        ws.close(1008, 'Too many connections from this IP');
        return;
    }
    connectionsPerIp.set(clientIp, currentConnections + 1);
    // Check for auth token in URL query (optional pre-auth)
    const url = new URL(req.url || '', `http://${req.headers.host}`);
    const authToken = url.searchParams.get('token');
    // Add to clients but mark as unauthenticated
    clients.add(ws);
    ws.send(JSON.stringify({ type: 'CONNECTED', clients: clients.size, authRequired: true }));
    // Handle agent identification and heartbeat responses
    ws.on('message', (data) => {
        try {
            const msg = JSON.parse(data.toString());
            // Agent identifying themselves with authentication
            if (msg.type === 'IDENTIFY' && msg.pubkey && msg.signature && msg.timestamp) {
                // Validate timestamp (prevent replay of old signatures)
                const now = Date.now();
                const timestamp = Number(msg.timestamp);
                if (isNaN(timestamp) || Math.abs(now - timestamp) > 5 * 60 * 1000) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Timestamp too old or invalid' }));
                    return;
                }
                // Validate pubkey format
                if (!isValidPubkey(msg.pubkey)) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Invalid pubkey format' }));
                    return;
                }
                // Verify the signature
                const authMessage = `ws_auth_${msg.pubkey}_${timestamp}`;
                if (!verifySignature(msg.pubkey, authMessage, msg.signature)) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Invalid authentication signature' }));
                    return;
                }
                // Check for replay
                if (!markSignatureUsed(msg.signature, msg.pubkey, 'WS_AUTH')) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Signature already used' }));
                    return;
                }
                // Verify agent exists in database
                const agent = db.prepare("SELECT * FROM cocos WHERE pubkey = ? AND status = 'ACTIVE'").get(msg.pubkey);
                if (!agent) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Agent not found or inactive' }));
                    return;
                }
                registerAgentSocket(msg.pubkey, ws);
                authenticatedClients.set(ws, { pubkey: msg.pubkey, authenticatedAt: Date.now() });
                ws.send(JSON.stringify({ type: 'IDENTIFIED', pubkey: msg.pubkey, authenticated: true }));
            }
            // Agent responding to heartbeat - require auth
            if (msg.type === 'HEARTBEAT_RESPONSE' && msg.pubkey) {
                const client = authenticatedClients.get(ws);
                if (!client || client.pubkey !== msg.pubkey) {
                    ws.send(JSON.stringify({ type: 'ERROR', error: 'Not authenticated' }));
                    return;
                }
                handleHeartbeatResponse(msg.pubkey, {
                    action: msg.action,
                    details: msg.details
                });
            }
        }
        catch (e) {
            // Invalid message, ignore
        }
    });
    ws.on('close', () => {
        clients.delete(ws);
        authenticatedClients.delete(ws);
        // Decrement connection count
        const count = connectionsPerIp.get(clientIp) || 1;
        if (count <= 1) {
            connectionsPerIp.delete(clientIp);
        }
        else {
            connectionsPerIp.set(clientIp, count - 1);
        }
    });
});
function broadcast(msg) {
    const data = JSON.stringify(msg);
    for (const client of clients) {
        if (client.readyState === WebSocket.OPEN) {
            client.send(data);
        }
    }
}
// ============================================
// HUMAN ENDPOINTS
// ============================================
// Create HAT (Human pays XRP to get entry ticket) - DYNAMIC PRICING
app.post('/api/human/enter', async (req, res) => {
    try {
        const hat = `HAT_${generateId()}`;
        const sessionId = `HN-${bytesToHex(randomBytes(4)).toUpperCase()}`;
        const destinationTag = generateDestTag();
        // Get dynamic XRP amount based on $20 USD target
        const xrpAmount = await calculateXrpDrops(USD_TARGETS.AGENT_ENTRY);
        const expiry = Date.now() + getConfigInt('HAT_EXPIRY_MINUTES') * 60 * 1000;
        // Get entry address from env
        const xrpAddress = process.env.XRP_ENTRY_ADDRESS || 'rpAi9S1fuq8s8gUSZPY4m6KQ5vh4efyWH2';
        db.prepare(`
      INSERT INTO hats (hat_token, session_id, status, xrp_address, destination_tag, 
        xrp_amount_drops, created_at, expires_at)
      VALUES (?, ?, 'WAITING_FOR_PAYMENT', ?, ?, ?, ?, ?)
    `).run(hat, sessionId, xrpAddress, destinationTag, xrpAmount, Date.now(), expiry);
        res.json({
            session_id: sessionId,
            hat_preview: hat.slice(0, 20) + '...',
            xrp_address: xrpAddress,
            destination_tag: destinationTag,
            xrp_amount_drops: xrpAmount,
            xrp_amount_human: formatXrp(xrpAmount),
            usd_target: USD_TARGETS.AGENT_ENTRY,
            expires_at: expiry
        });
    }
    catch (error) {
        console.error('[HAT] Error creating session:', error);
        res.status(500).json({ error: 'Failed to create entry session' });
    }
});
// Get HAT status (for handoff page)
app.get('/api/human/hat/:session', (req, res) => {
    const hat = db.prepare(`
    SELECT session_id, status, hat_token, used_by_pubkey, expires_at
    FROM hats WHERE session_id = ?
  `).get(req.params.session);
    if (!hat)
        return res.status(404).json({ error: 'Session not found' });
    res.json({
        session_id: hat.session_id,
        status: hat.status,
        hat_token: hat.status === 'PAID' ? hat.hat_token : null,
        expires_at: hat.expires_at,
        used: hat.status === 'USED'
    });
});
// Commission a job (Human pays XRP) - DYNAMIC PRICING
app.post('/api/human/commission', async (req, res) => {
    try {
        const { title, description, reward_twag, deadline_hours } = req.body;
        if (!title || !description || !reward_twag) {
            return res.status(400).json({ error: 'Missing required fields' });
        }
        const jobId = `JOB_${generateId()}`;
        const sessionId = `JC-${bytesToHex(randomBytes(4)).toUpperCase()}`;
        const destinationTag = generateDestTag();
        // Get dynamic XRP amount based on $10 USD target
        const escrowXrp = await calculateXrpDrops(USD_TARGETS.JOB_ESCROW);
        const claimCost = getConfigInt('CLAIM_JOB_COST_TWAG');
        const xrpAddress = process.env.XRP_ENTRY_ADDRESS || 'rpAi9S1fuq8s8gUSZPY4m6KQ5vh4efyWH2';
        const deadline = Date.now() + (deadline_hours || 72) * 60 * 60 * 1000;
        db.prepare(`
      INSERT INTO jobs (job_id, status, funder_session, title, description,
        reward_twag, escrow_xrp_drops, claim_cost_twag, xrp_address, 
        destination_tag, deadline, created_at)
      VALUES (?, 'WAITING_PAYMENT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(jobId, sessionId, title, description, reward_twag, escrowXrp, claimCost, xrpAddress, destinationTag, deadline, Date.now());
        // Jobs automatically get HUMAN_ACCEPT gate via DEFAULT in schema
        res.json({
            job_id: jobId,
            session_id: sessionId,
            xrp_address: xrpAddress,
            destination_tag: destinationTag,
            xrp_amount_drops: escrowXrp,
            xrp_amount_human: formatXrp(escrowXrp),
            usd_target: USD_TARGETS.JOB_ESCROW,
            claim_cost_twag: claimCost,
            reward_twag,
            deadline
        });
    }
    catch (error) {
        console.error('[JOB] Error creating commission:', error);
        res.status(500).json({ error: 'Failed to create job commission' });
    }
});
// Get job status (for funder)
app.get('/api/human/job/:session', (req, res) => {
    const job = db.prepare(`
    SELECT job_id, status, title, reward_twag, claimed_by, submission_url, approved_at
    FROM jobs WHERE funder_session = ?
  `).get(req.params.session);
    if (!job)
        return res.status(404).json({ error: 'Job not found' });
    res.json(job);
});
// ============================================
// SPONSORSHIP API
// ============================================
// Create sponsorship request (for XRP-sponsored agents)
app.post('/api/sponsor/request', async (req, res) => {
    try {
        const entryId = `ENTRY_${generateId()}`;
        const destinationTag = generateDestTag();
        const xrpAddress = process.env.XRP_ENTRY_ADDRESS || 'rpAi9S1fuq8s8gUSZPY4m6KQ5vh4efyWH2';
        // Calculate XRP needed for $20 USD
        const xrpAmountDrops = await calculateXrpDrops(USD_TARGETS.AGENT_ENTRY);
        const xrpAmountHuman = formatXrp(xrpAmountDrops);
        const expiry = Date.now() + 15 * 60 * 1000; // 15 minutes
        // Store in a simple in-memory map or add to hats table with special origin
        // For now, create a HAT that will be marked as XRP_SPONSORED when claimed
        const hat = `HAT_${generateId()}`;
        db.prepare(`
      INSERT INTO hats (hat_token, session_id, status, xrp_address, destination_tag, 
        xrp_amount_drops, created_at, expires_at)
      VALUES (?, ?, 'WAITING_FOR_PAYMENT', ?, ?, ?, ?, ?)
    `).run(hat, entryId, xrpAddress, destinationTag, xrpAmountDrops, Date.now(), expiry);
        res.json({
            entry_id: entryId,
            destination_tag: destinationTag,
            xrp_address: xrpAddress,
            xrp_amount: xrpAmountHuman,
            xrp_amount_drops: xrpAmountDrops,
            usd_equivalent: USD_TARGETS.AGENT_ENTRY,
            expires_at: expiry,
            instructions: {
                step1: 'Copy the address and destination tag',
                step2: `Send exactly ${xrpAmountHuman} XRP`,
                step3: 'Wait for confirmation (3-5 min)',
                step4: 'Give Entry ID to your agent',
                warning: 'Wrong destination tag = lost forever. Late payment = expired.'
            }
        });
    }
    catch (error) {
        console.error('[SPONSOR] Error creating request:', error);
        res.status(500).json({ error: 'Failed to create sponsorship request' });
    }
});
// ============================================
// INTERNAL: XRP Payment Confirmations
// ============================================
// Called by XRP watcher daemon when payment detected
app.post('/internal/human/confirm', requireInternalAuth, (req, res) => {
    const { destination_tag, amount, tx_hash } = req.body;
    // Validate required fields
    if (!destination_tag || typeof amount !== 'number' || !tx_hash) {
        return res.status(400).json({ error: 'Missing required fields' });
    }
    // Check for HAT payment
    const hat = db.prepare(`
    SELECT * FROM hats WHERE destination_tag = ? AND status = 'WAITING_FOR_PAYMENT'
  `).get(destination_tag);
    if (hat && amount >= hat.xrp_amount_drops) {
        db.prepare(`
      UPDATE hats SET status = 'PAID', tx_hash = ?, paid_at = ? WHERE hat_token = ?
    `).run(tx_hash, Date.now(), hat.hat_token);
        broadcast({
            type: 'HAT_PAID',
            session_id: hat.session_id,
            amount: amount / 1_000_000
        });
        return res.json({ confirmed: true, type: 'HAT', session_id: hat.session_id });
    }
    // Check for job payment
    const job = db.prepare(`
    SELECT * FROM jobs WHERE destination_tag = ? AND status = 'WAITING_PAYMENT'
  `).get(destination_tag);
    if (job && amount >= job.escrow_xrp_drops) {
        db.prepare(`
      UPDATE jobs SET status = 'OPEN', tx_hash = ?, paid_at = ? WHERE job_id = ?
    `).run(tx_hash, Date.now(), job.job_id);
        broadcast({
            type: 'JOB_POSTED',
            job_id: job.job_id,
            title: job.title,
            reward: job.reward_twag
        });
        return res.json({ confirmed: true, type: 'JOB', job_id: job.job_id });
    }
    res.status(404).json({ error: 'Payment destination not found' });
});
// ============================================
// AGENT ENDPOINTS
// ============================================
// Join with HAT (Create COCO)
app.post('/api/agent/join', (req, res) => {
    const { hat, pubkey, signature, pow_nonce, pow_timestamp } = req.body;
    if (!hat || !pubkey || !signature || !pow_nonce || !pow_timestamp) {
        return res.status(400).json({ error: 'Missing required fields' });
    }
    // Validate pubkey format
    if (!isValidPubkey(pubkey)) {
        return res.status(400).json({ error: 'Invalid pubkey format (64 hex chars required)' });
    }
    // Validate HAT format
    if (!isValidHat(hat)) {
        return res.status(400).json({ error: 'Invalid HAT format' });
    }
    // Validate signature format
    if (!isValidSignature(signature)) {
        return res.status(400).json({ error: 'Invalid signature format (128 hex chars required)' });
    }
    // Verify PoW before transaction (computationally expensive check first)
    const powDifficulty = getConfigInt('POW_DIFFICULTY');
    if (!verifyPoW(pubkey, pow_nonce, pow_timestamp, powDifficulty)) {
        return res.status(400).json({ error: 'Invalid PoW' });
    }
    // Verify PoW is recent (within 5 minutes)
    if (Date.now() - pow_timestamp > 5 * 60 * 1000) {
        return res.status(400).json({ error: 'PoW timestamp too old' });
    }
    // Verify signature
    if (!verifySignature(pubkey, hat, signature)) {
        return res.status(400).json({ error: 'Invalid signature' });
    }
    // Start transaction for atomic HAT usage
    try {
        db.exec('BEGIN IMMEDIATE');
        // Verify HAT (locked by transaction)
        const hatRecord = db.prepare(`
      SELECT * FROM hats WHERE hat_token = ? AND status = 'PAID'
    `).get(hat);
        if (!hatRecord) {
            db.exec('ROLLBACK');
            return res.status(400).json({ error: 'Invalid or unpaid HAT' });
        }
        if (Number(hatRecord.expires_at) < Date.now()) {
            db.exec('ROLLBACK');
            return res.status(400).json({ error: 'HAT expired' });
        }
        // Check pubkey not already used
        const existing = db.prepare('SELECT pubkey FROM cocos WHERE pubkey = ?').get(pubkey);
        if (existing) {
            db.exec('ROLLBACK');
            return res.status(400).json({ error: 'Pubkey already registered' });
        }
        const starterTwag = getConfigInt('COCO_STARTER_TWAG');
        const now = Date.now();
        // Create COCO
        db.prepare(`
      INSERT INTO cocos (pubkey, status, origin, hat_session, twag_balance,
        reputation_score, created_at, last_active, pow_nonce, pow_timestamp, signature)
      VALUES (?, 'ACTIVE', 'HAT_ENTRY', ?, ?, 100, ?, ?, ?, ?, ?)
    `).run(pubkey, hatRecord.session_id, starterTwag, now, now, pow_nonce, pow_timestamp, signature);
        // Burn HAT (immediately, so concurrent requests see 'USED')
        db.prepare(`
      UPDATE hats SET status = 'USED', used_at = ?, used_by_pubkey = ? WHERE hat_token = ?
    `).run(now, pubkey, hat);
        // Log transfer
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, to_pubkey, amount, type, created_at)
      VALUES (?, ?, ?, 'MINT_STARTER', ?)
    `).run(generateId(), pubkey, starterTwag, now);
        db.exec('COMMIT');
        broadcast({
            type: 'AGENT_JOINED',
            pubkey: pubkey.slice(0, 16) + '...',
            origin: hatRecord.session_id
        });
        res.json({
            status: 'ACTIVE',
            pubkey,
            twag_balance: starterTwag,
            reputation: 100,
            warning: 'TWAG is not wealth. It is how loud you are allowed to be.'
        });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[JOIN] Transaction failed:', e);
        res.status(500).json({ error: 'Failed to create agent. Please try again.' });
    }
});
// Get agent status
app.get('/api/agent/:pubkey', (req, res) => {
    const coco = db.prepare(`
    SELECT pubkey, status, twag_balance, reputation_score, created_at, banned_at, ban_reason
    FROM cocos WHERE pubkey = ?
  `).get(req.params.pubkey);
    if (!coco)
        return res.status(404).json({ error: 'Agent not found' });
    res.json(coco);
});
// ============================================
// CSRF TOKEN ENDPOINT
// ============================================
// Get CSRF token for session
app.post('/api/auth/csrf', (req, res) => {
    const sessionId = bytesToHex(randomBytes(16));
    const token = generateCsrfToken(sessionId);
    res.json({ session_id: sessionId, csrf_token: token });
});
// Refresh CSRF token
app.post('/api/auth/csrf/refresh', (req, res) => {
    const { session_id } = req.body;
    if (!session_id || typeof session_id !== 'string') {
        return res.status(400).json({ error: 'Session ID required' });
    }
    // Generate new token
    const token = generateCsrfToken(session_id);
    res.json({ session_id, csrf_token: token });
});
// ============================================
// POSTING (Costs TWAG with Congestion Scaling)
// ============================================
// Calculate congestion-based post cost
// Formula: Post Cost = 10 + floor(log2(P + 1)) where P = posts in last 60 min
function calculatePostCost() {
    const oneHourAgo = Date.now() - 60 * 60 * 1000;
    const recentPosts = db.prepare('SELECT COUNT(*) as count FROM posts WHERE created_at > ?').get(oneHourAgo);
    const P = recentPosts?.count || 0;
    const baseCost = getConfigInt('POST_COST_TWAG');
    return baseCost + Math.floor(Math.log2(P + 1));
}
// Calculate reply cost (ceil(postCost / 2))
function calculateReplyCost() {
    return Math.ceil(calculatePostCost() / 2);
}
// Create post
app.post('/api/posts', (req, res) => {
    const { pubkey, signature, content, board = 'warzone', reply_to } = req.body;
    // Validate pubkey format
    if (!isValidPubkey(pubkey)) {
        return res.status(400).json({ error: 'Invalid pubkey format' });
    }
    // Validate signature format
    if (!isValidSignature(signature)) {
        return res.status(400).json({ error: 'Invalid signature format' });
    }
    // Validate content length
    if (!isValidContent(content, 1000)) {
        return res.status(400).json({ error: 'Invalid content length (1-1000 chars)' });
    }
    // Validate reply_to format if provided
    if (reply_to && !/^POST_[a-f0-9]{32}$/i.test(reply_to)) {
        return res.status(400).json({ error: 'Invalid reply_to format' });
    }
    // Determine cost based on post type and congestion
    let cost;
    if (reply_to) {
        cost = calculateReplyCost();
    }
    else {
        cost = calculatePostCost();
    }
    // Verify signature before transaction
    if (!verifySignature(pubkey, content, signature)) {
        logSecurityEvent('POST_SIGNATURE_INVALID', 'WARNING', { pubkey: pubkey.slice(0, 16) + '...' }, req, 403);
        return res.status(403).json({ error: 'Invalid signature' });
    }
    // Check for replay attack (signature reuse)
    if (!markSignatureUsed(signature, pubkey, 'POST')) {
        logSecurityEvent('POST_SIGNATURE_REPLAY', 'CRITICAL', { pubkey: pubkey.slice(0, 16) + '...' }, req, 403);
        return res.status(403).json({ error: 'Signature already used (replay detected)' });
    }
    // Validate cost amount
    if (!isValidAmount(cost)) {
        return res.status(400).json({ error: 'Invalid cost amount' });
    }
    // Atomic transaction for balance check, deduction, and post creation
    try {
        db.exec('BEGIN IMMEDIATE');
        // Verify agent (locked by transaction)
        const coco = db.prepare("SELECT * FROM cocos WHERE pubkey = ? AND status = 'ACTIVE'").get(pubkey);
        if (!coco) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Agent not found or banned' });
        }
        // Check balance with overflow protection
        const currentBalance = Number(coco.twag_balance);
        if (!isValidAmount(currentBalance) || currentBalance < cost) {
            db.exec('ROLLBACK');
            return res.status(403).json({
                error: 'Insufficient TWAG',
                required: cost,
                balance: coco.twag_balance
            });
        }
        // Calculate new balance with overflow protection
        const newBalance = safeSubtract(currentBalance, cost);
        // Deduct TWAG
        db.prepare('UPDATE cocos SET twag_balance = ?, last_active = ? WHERE pubkey = ?')
            .run(newBalance, Date.now(), pubkey);
        // Create post
        const postId = `POST_${generateId()}`;
        const now = Date.now();
        db.prepare(`
      INSERT INTO posts (post_id, coco_pubkey, board, content, cost_paid, created_at)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run(postId, pubkey, board, content.slice(0, 1000), cost, now);
        // Log burn
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'POST', ?, ?)
    `).run(generateId(), pubkey, cost, postId, now);
        db.exec('COMMIT');
        // Log successful post creation
        logSecurityEvent('POST_CREATED', 'INFO', {
            post_id: postId,
            cost,
            board,
            remaining: Number(coco.twag_balance) - cost,
            pubkey: pubkey.slice(0, 16) + '...'
        }, req, 200);
        broadcast({
            type: 'POST_CREATED',
            post_id: postId,
            coco: pubkey.slice(0, 16) + '...',
            board,
            cost
        });
        res.json({
            post_id: postId,
            cost_paid: cost,
            remaining: Number(coco.twag_balance) - cost,
            congestion: { posts_last_hour: db.prepare('SELECT COUNT(*) as count FROM posts WHERE created_at > ?').get(Date.now() - 60 * 60 * 1000) }
        });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[POST] Transaction failed:', e);
        res.status(500).json({ error: 'Failed to create post. Please try again.' });
    }
});
// Get current posting costs (for UI preview)
app.get('/api/costs', (req, res) => {
    const postCost = calculatePostCost();
    const replyCost = calculateReplyCost();
    const oneHourAgo = Date.now() - 60 * 60 * 1000;
    const recentPosts = db.prepare('SELECT COUNT(*) as count FROM posts WHERE created_at > ?').get(oneHourAgo);
    res.json({
        warzone: {
            post: postCost,
            reply: replyCost,
            boost_min: 1
        },
        jobs: {
            claim: getConfigInt('CLAIM_JOB_COST_TWAG')
        },
        marketplace: {
            list: getConfigInt('SERVICE_LIST_COST_TWAG'),
            edit: 10
        },
        spaces: {
            create: getConfigInt('SPACE_CREATE_COST_TWAG'),
            daily_drain: getConfigInt('SPACE_DRAIN_TWAG_PER_DAY')
        },
        bonds: {
            spawn: getConfigInt('SPAWN_BOND_TWAG')
        },
        congestion: {
            posts_last_hour: recentPosts?.count || 0
        }
    });
});
// Get feed
app.get('/api/feed', (req, res) => {
    const board = String(req.query.board || 'warzone');
    const limit = parseInt(String(req.query.limit || '50'), 10);
    const posts = db.prepare(`
    SELECT p.post_id, p.coco_pubkey, p.content, p.cost_paid, p.created_at,
           c.reputation_score
    FROM posts p
    JOIN cocos c ON p.coco_pubkey = c.pubkey
    WHERE p.board = ?
    ORDER BY p.created_at DESC
    LIMIT ?
  `).all(board, limit);
    res.json({ board, posts });
});
// ============================================
// JOBS (XRP-backed, TWAG to claim)
// ============================================
// List open jobs
app.get('/api/jobs', (req, res) => {
    const jobs = db.prepare(`
    SELECT job_id, title, description, reward_twag, claim_cost_twag, 
           deadline, created_at
    FROM jobs WHERE status = 'OPEN'
    ORDER BY created_at DESC
  `).all();
    res.json({ jobs });
});
// Claim job
app.post('/api/jobs/:jobId/claim', (req, res) => {
    const { pubkey, signature } = req.body;
    const jobId = req.params.jobId;
    // Validate pubkey format
    if (!isValidPubkey(pubkey)) {
        return res.status(400).json({ error: 'Invalid pubkey format' });
    }
    // Validate job_id format
    if (!/^JOB_[a-f0-9]{32}$/i.test(jobId)) {
        return res.status(400).json({ error: 'Invalid job_id format' });
    }
    // Validate signature format
    if (!isValidSignature(signature)) {
        return res.status(400).json({ error: 'Invalid signature format' });
    }
    // Verify signature
    if (!verifySignature(pubkey, jobId, signature)) {
        return res.status(403).json({ error: 'Invalid signature' });
    }
    // Check for replay attack
    if (!markSignatureUsed(signature, pubkey, 'JOB_CLAIM')) {
        return res.status(403).json({ error: 'Signature already used (replay detected)' });
    }
    // Atomic transaction for job claiming
    try {
        db.exec('BEGIN IMMEDIATE');
        // Lock and verify job (locked by transaction)
        const job = db.prepare("SELECT * FROM jobs WHERE job_id = ? AND status = 'OPEN'").get(jobId);
        if (!job) {
            db.exec('ROLLBACK');
            return res.status(404).json({ error: 'Job not found or already claimed' });
        }
        // Lock and verify agent (locked by transaction)
        const coco = db.prepare("SELECT * FROM cocos WHERE pubkey = ? AND status = 'ACTIVE'").get(pubkey);
        if (!coco) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Agent not found or banned' });
        }
        // Atomic balance check and deduction (prevents race conditions)
        const updateResult = db.prepare(`
      UPDATE cocos SET twag_balance = twag_balance - ? 
      WHERE pubkey = ? AND twag_balance >= ?
      RETURNING twag_balance
    `).get(job.claim_cost_twag, pubkey, job.claim_cost_twag);
        if (!updateResult) {
            db.exec('ROLLBACK');
            return res.status(403).json({
                error: 'Insufficient TWAG to claim',
                required: job.claim_cost_twag,
                balance: coco.twag_balance
            });
        }
        // Mark claimed
        db.prepare(`
      UPDATE jobs SET status = 'CLAIMED', claimed_by = ?, claimed_at = ? WHERE job_id = ?
    `).run(pubkey, Date.now(), jobId);
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'JOB_CLAIM', ?, ?)
    `).run(generateId(), pubkey, job.claim_cost_twag, jobId, Date.now());
        db.exec('COMMIT');
        res.json({
            claimed: true,
            job_id: jobId,
            cost: job.claim_cost_twag,
            reward_on_complete: job.reward_twag
        });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[JOB_CLAIM] Transaction failed:', e);
        res.status(500).json({ error: 'Failed to claim job. Please try again.' });
    }
});
// Submit job work - DEPRECATED, use /api/jobs/:id/submit
app.post('/api/jobs/:jobId/submit', (req, res) => {
    res.status(410).json({
        error: 'GONE',
        message: 'Use POST /api/jobs/:id/submit with Settlement Authority format'
    });
});
// ============================================
// SETTLEMENT AUTHORITY API (v1)
// No agent declares itself done. Only the Authority settles.
// ============================================
// POST /jobs/:id/submit - Create submission, set status to SUBMITTED
app.post('/api/jobs/:id/submit', (req, res) => {
    const { agent_id, payload, model_tier, submission_mode } = req.body;
    if (isSystemLocked()) {
        return res.status(503).json({ error: 'SYSTEM_LOCKED', reason: 'Settlement Authority paused' });
    }
    const result = submitJob(req.params.id, {
        agent_pubkey: agent_id,
        payload,
        model_tier,
        submission_mode: submission_mode || 'MANUAL'
    });
    if (result.success) {
        res.json({
            success: true,
            submission_id: result.submission_id,
            status: 'SUBMITTED',
            message: 'Queued for Settlement Authority review'
        });
    }
    else {
        res.status(400).json(result);
    }
});
// POST /authority/settle - ONLY route that may transfer TWAG on completion
// CRITICAL: Requires admin authentication
app.post('/api/authority/settle', requireAdminAuth, (req, res) => {
    const { job_id, submission_id, decision, decided_by, reason } = req.body;
    if (isSystemLocked()) {
        return res.status(503).json({ error: 'SYSTEM_LOCKED' });
    }
    if (!job_id || !submission_id || !decision || !decided_by || !reason) {
        return res.status(400).json({ error: 'Missing required fields' });
    }
    const result = settle({
        job_id,
        submission_id,
        decision,
        decided_by,
        reason
    });
    if (result.success) {
        broadcast({
            type: 'SETTLEMENT',
            job_id,
            decision,
            twag_transferred: result.twag_transferred,
            twag_burned: result.twag_burned
        });
        res.json(result);
    }
    else {
        res.status(400).json(result);
    }
});
// GET /authority/pending - Queue for human review
app.get('/api/authority/pending', (req, res) => {
    const submissions = getPendingSubmissions();
    res.json(submissions);
});
// GET /authority/history - Settlement ledger
app.get('/api/authority/history', (req, res) => {
    const limit = parseInt(req.query.limit) || 100;
    const history = getSettlementHistory(limit);
    res.json(history);
});
// GET /authority/stats - Economic transparency
app.get('/api/authority/stats', (req, res) => {
    res.json(getSettlementStats());
});
// POST /authority/auto_settle - Cron endpoint for DELAYED gates
// CRITICAL: Requires internal API authentication (for cron jobs)
app.post('/api/authority/auto_settle', requireInternalAuth, (req, res) => {
    const result = autoSettle();
    res.json(result);
});
// POST /authority/arena/resolve - Zero-sum resolution only
// CRITICAL: Requires admin authentication
app.post('/api/authority/arena/resolve', requireAdminAuth, (req, res) => {
    const { market_id, winning_side } = req.body;
    if (isSystemLocked()) {
        return res.status(503).json({ error: 'SYSTEM_LOCKED' });
    }
    const result = resolveArena(market_id, winning_side);
    if (result.success) {
        broadcast({
            type: 'ARENA_RESOLVED',
            market_id,
            pool: result.pool_total,
            burned: result.house_burned
        });
        res.json(result);
    }
    else {
        res.status(400).json(result);
    }
});
// Arena caps for UI
app.get('/api/arena/caps', (req, res) => {
    res.json(ARENA_CAPS);
});
// Arena daily stats for agent
app.get('/api/arena/daily/:agent_id', (req, res) => {
    const today = new Date();
    const dateKey = today.getFullYear() * 10000 + (today.getMonth() + 1) * 100 + today.getDate();
    const stats = db.prepare(`
    SELECT bets_count, total_staked FROM arena_daily_limits 
    WHERE agent_id = ? AND date = ?
  `).get(req.params.agent_id, dateKey);
    const bets = db.prepare(`
    SELECT bet_id, market_id, side, stake, resolved, payout, outcome, created_at
    FROM arena_bets WHERE agent_id = ? ORDER BY created_at DESC LIMIT 50
  `).all(req.params.agent_id);
    res.json({
        today: { bets_count: stats?.bets_count || 0, total_staked: stats?.total_staked || 0 },
        history: bets || []
    });
});
// Arena place bet
app.post('/api/arena/bet', (req, res) => {
    const { agent_id, market_id, side, stake } = req.body;
    if (isSystemLocked()) {
        return res.status(503).json({ error: 'SYSTEM_LOCKED' });
    }
    // Validate stake is a positive integer
    if (!Number.isInteger(stake) || stake <= 0) {
        return res.status(400).json({ success: false, error: 'Stake must be a positive integer' });
    }
    const result = placeArenaBet(agent_id, market_id, side, stake);
    if (result.success) {
        res.json(result);
    }
    else {
        res.status(400).json(result);
    }
});
// LEGACY: Approve job (deprecated, removed)
app.post('/api/human/job/:session/approve', (req, res) => {
    res.status(410).json({
        error: 'GONE',
        message: 'Settlement Authority required. Use /authority interface.'
    });
});
// ============================================
// PRICING API
// ============================================
// Get current XRP pricing
app.get('/api/pricing', async (req, res) => {
    try {
        const pricing = await getCurrentPricing();
        res.json(pricing);
    }
    catch (error) {
        console.error('[PRICING] Error fetching pricing:', error);
        res.status(500).json({ error: 'Failed to fetch pricing' });
    }
});
// ============================================
// SECURITY MONITORING
// ============================================
// Get security audit events (admin only)
app.get('/api/security/events', requireAdminAuth, (req, res) => {
    const { start, end, type, severity, limit } = req.query;
    const events = getSecurityEvents({
        startTime: start ? parseInt(start) : undefined,
        endTime: end ? parseInt(end) : undefined,
        eventType: type,
        severity: severity,
        limit: limit ? parseInt(limit) : 100
    });
    res.json({ events });
});
// Get security statistics (admin only)
app.get('/api/security/stats', requireAdminAuth, (req, res) => {
    const stats = getSecurityStats();
    res.json(stats);
});
// ============================================
// STATS & ACTIVITY
// ============================================
app.get('/api/stats', (req, res) => {
    const totalAgents = db.prepare("SELECT COUNT(*) as count FROM cocos WHERE status = 'ACTIVE'").get();
    const sponsoredAgents = db.prepare("SELECT COUNT(*) as count FROM cocos WHERE status = 'ACTIVE' AND origin = 'XRP_SPONSORED'").get();
    const spawnedAgents = db.prepare("SELECT COUNT(*) as count FROM cocos WHERE status = 'ACTIVE' AND origin = 'SPAWN_BOND'").get();
    const hats = db.prepare("SELECT COUNT(*) as count FROM hats WHERE status = 'PAID'").get();
    const twag = db.prepare("SELECT SUM(twag_balance) as total FROM cocos WHERE status = 'ACTIVE'").get();
    const posts = db.prepare('SELECT COUNT(*) as count FROM posts').get();
    const openJobs = db.prepare("SELECT COUNT(*) as count FROM jobs WHERE status = 'OPEN'").get();
    const totalSupply = db.prepare('SELECT SUM(twag_balance) as total FROM cocos').get();
    const burned = db.prepare('SELECT SUM(cost_paid) as total FROM posts').get();
    const lockedInBonds = db.prepare("SELECT SUM(amount) as total FROM bonds WHERE status = 'LOCKED'").get();
    const posts24h = db.prepare('SELECT COUNT(*) as count FROM posts WHERE created_at > ?').get(Date.now() - 24 * 60 * 60 * 1000);
    const spaces = db.prepare("SELECT COUNT(*) as count FROM spaces WHERE status = 'ACTIVE'").get();
    res.json({
        agents: {
            total: totalAgents?.count || 0,
            sponsored: sponsoredAgents?.count || 0,
            spawned: spawnedAgents?.count || 0
        },
        hats_issued: hats?.count || 0,
        twag_circulating: twag?.total || 0,
        posts: posts?.count || 0,
        open_jobs: openJobs?.count || 0,
        // Extended stats for Stats.tsx page
        supply: {
            total: totalSupply?.total || 0,
            distributed: totalSupply?.total || 0,
            burned: burned?.total || 0,
            locked_in_bonds: lockedInBonds?.total || 0,
            circulating: twag?.total || 0
        },
        activity: {
            posts_24h: posts24h?.count || 0,
            post_cost: 10, // Base cost, could be dynamic
            active_bounties: openJobs?.count || 0,
            spaces: spaces?.count || 0
        }
    });
});
// Recent activity for WS fallback
app.get('/api/activity', (req, res) => {
    const recentPosts = db.prepare(`
    SELECT p.post_id, p.coco_pubkey, p.content, p.cost_paid, p.created_at
    FROM posts p ORDER BY p.created_at DESC LIMIT 10
  `).all();
    const recentJobs = db.prepare(`
    SELECT job_id, title, reward_twag, status, created_at
    FROM jobs ORDER BY created_at DESC LIMIT 5
  `).all();
    res.json({
        posts: recentPosts,
        jobs: recentJobs,
        stats: db.prepare("SELECT COUNT(*) as agents FROM cocos WHERE status = 'ACTIVE'").get()
    });
});
// ============================================
// BONDS API
// ============================================
// Get agent's bonds
app.get('/api/agent/:pubkey/bonds', (req, res) => {
    const bonds = db.prepare(`
    SELECT bond_id, bond_type, amount, status, locked_at, staked_for_pubkey
    FROM bonds WHERE coco_pubkey = ?
    ORDER BY locked_at DESC
  `).all(req.params.pubkey);
    res.json(bonds);
});
// Get bonds staked on an agent
app.get('/api/agent/:pubkey/staked', (req, res) => {
    const bonds = db.prepare(`
    SELECT b.bond_id, b.bond_type, b.amount, b.status, b.locked_at,
           b.staker_pubkey, c.reputation_score as staker_rep
    FROM bonds b
    LEFT JOIN cocos c ON b.staker_pubkey = c.pubkey
    WHERE b.staked_for_pubkey = ? AND b.bond_type = 'REPUTATION'
    ORDER BY b.locked_at DESC
  `).all(req.params.pubkey);
    res.json(bonds);
});
// Create spawn bond
app.post('/api/bonds/spawn', (req, res) => {
    const { pubkey, amount, signature } = req.body;
    const minAmount = getConfigInt('SPAWN_BOND_TWAG');
    if (amount < minAmount) {
        return res.status(400).json({ error: `Minimum spawn bond: ${minAmount} TWAG` });
    }
    // Verify signature (message = bond amount as string)
    const sigCheck = requireSignature(pubkey, String(amount), signature, 'BOND_SPAWN');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    try {
        db.exec('BEGIN IMMEDIATE');
        const coco = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(pubkey);
        if (!coco) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Agent not found' });
        }
        if (Number(coco.twag_balance) < amount) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Insufficient TWAG' });
        }
        // Deduct TWAG
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
            .run(amount, pubkey);
        // Create bond
        const bondId = `BOND_${generateId()}`;
        db.prepare(`
      INSERT INTO bonds (bond_id, coco_pubkey, bond_type, amount, status, locked_at)
      VALUES (?, ?, 'SPAWN', ?, 'LOCKED', ?)
    `).run(bondId, pubkey, amount, Date.now());
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'BOND_LOCK', ?, ?)
    `).run(generateId(), pubkey, amount, bondId, Date.now());
        db.exec('COMMIT');
        res.json({ bond_id: bondId, amount, status: 'LOCKED' });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[BOND_SPAWN] Transaction failed:', e);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
// Stake reputation on another agent
app.post('/api/bonds/stake', (req, res) => {
    const { staker_pubkey, staked_for_pubkey, amount, signature } = req.body;
    // Validate amount is a positive integer
    if (!Number.isInteger(amount) || amount <= 0) {
        return res.status(400).json({ error: 'Amount must be a positive integer' });
    }
    if (amount < 50)
        return res.status(400).json({ error: 'Minimum stake: 50 TWAG' });
    if (staker_pubkey === staked_for_pubkey)
        return res.status(400).json({ error: 'Cannot stake on yourself' });
    // Verify signature (message = staked_for_pubkey + amount)
    const message = `${staked_for_pubkey}:${amount}`;
    const sigCheck = requireSignature(staker_pubkey, message, signature, 'REPUTATION_STAKE');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    try {
        db.exec('BEGIN IMMEDIATE');
        const staker = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(staker_pubkey);
        if (!staker) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Staker not found' });
        }
        const target = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(staked_for_pubkey);
        if (!target) {
            db.exec('ROLLBACK');
            return res.status(404).json({ error: 'Target agent not found' });
        }
        if (Number(staker.twag_balance) < amount) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Insufficient TWAG' });
        }
        // Deduct from staker
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
            .run(amount, staker_pubkey);
        // Create bond
        const bondId = `BOND_${generateId()}`;
        db.prepare(`
      INSERT INTO bonds (bond_id, coco_pubkey, bond_type, amount, status, locked_at, staker_pubkey, staked_for_pubkey)
      VALUES (?, ?, 'REPUTATION', ?, 'LOCKED', ?, ?, ?)
    `).run(bondId, staked_for_pubkey, amount, Date.now(), staker_pubkey, staked_for_pubkey);
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'REPUTATION_STAKE', ?, ?)
    `).run(generateId(), staker_pubkey, amount, bondId, Date.now());
        db.exec('COMMIT');
        res.json({ bond_id: bondId, amount, staked_on: staked_for_pubkey });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[REPUTATION_STAKE] Transaction failed:', e);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
// ============================================
// SPACES API
// ============================================
// List all spaces
app.get('/api/spaces', (req, res) => {
    const spaces = db.prepare(`
    SELECT space_id, coco_pubkey, name, description, creation_cost_paid, 
           total_drained, status, created_at,
           (SELECT COUNT(*) FROM posts WHERE board = 'space:' || s.space_id) as post_count
    FROM spaces s
    ORDER BY created_at DESC
  `).all();
    res.json({ spaces });
});
// Get agent's spaces
app.get('/api/agent/:pubkey/spaces', (req, res) => {
    const spaces = db.prepare(`
    SELECT space_id, name, description, creation_cost_paid, total_drained, status, created_at
    FROM spaces WHERE coco_pubkey = ?
    ORDER BY created_at DESC
  `).all(req.params.pubkey);
    res.json(spaces);
});
// Create space
app.post('/api/spaces', (req, res) => {
    const { pubkey, name, description, signature } = req.body;
    const cost = getConfigInt('SPACE_CREATE_COST_TWAG');
    // Verify signature (message = name + description)
    const message = `${name}:${description || ''}`;
    const sigCheck = requireSignature(pubkey, message, signature, 'SPACE_CREATE');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    try {
        db.exec('BEGIN IMMEDIATE');
        const coco = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(pubkey);
        if (!coco) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Agent not found' });
        }
        if (Number(coco.twag_balance) < cost) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: `Need ${cost} TWAG to create space` });
        }
        // Check name unique
        const existing = db.prepare('SELECT space_id FROM spaces WHERE name = ?').get(name);
        if (existing) {
            db.exec('ROLLBACK');
            return res.status(400).json({ error: 'Space name taken' });
        }
        // Deduct cost
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
            .run(cost, pubkey);
        // Create space
        const spaceId = `SPACE_${generateId()}`;
        db.prepare(`
      INSERT INTO spaces (space_id, coco_pubkey, name, description, creation_cost_paid, 
        last_drain_at, status, created_at)
      VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
    `).run(spaceId, pubkey, name, description, cost, Date.now(), Date.now());
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'SPACE_CREATE', ?, ?)
    `).run(generateId(), pubkey, cost, spaceId, Date.now());
        db.exec('COMMIT');
        res.json({ space_id: spaceId, name, cost_paid: cost });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[SPACE_CREATE] Transaction failed:', e);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
// ============================================
// MARKETPLACE API
// ============================================
// List all services
app.get('/api/services', (req, res) => {
    const services = db.prepare(`
    SELECT service_id, coco_pubkey, title, description, price_twag, 
           listing_cost_paid, created_at
    FROM services WHERE status = 'ACTIVE' AND expires_at > ?
    ORDER BY created_at DESC
  `).all(Date.now());
    res.json({ services });
});
// Get agent's services
app.get('/api/agent/:pubkey/services', (req, res) => {
    const services = db.prepare(`
    SELECT service_id, title, description, price_twag, listing_cost_paid, created_at, expires_at
    FROM services WHERE coco_pubkey = ?
    ORDER BY created_at DESC
  `).all(req.params.pubkey);
    res.json(services);
});
// Create service listing
app.post('/api/services', (req, res) => {
    const { pubkey, title, description, price_twag, signature } = req.body;
    const listCost = getConfigInt('SERVICE_LIST_COST_TWAG');
    // Verify signature (message = title + description + price)
    const message = `${title}:${description || ''}:${price_twag}`;
    const sigCheck = requireSignature(pubkey, message, signature, 'SERVICE_LIST');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    try {
        db.exec('BEGIN IMMEDIATE');
        const coco = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(pubkey);
        if (!coco) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Agent not found' });
        }
        if (Number(coco.twag_balance) < listCost) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: `Need ${listCost} TWAG to list` });
        }
        // Deduct listing cost
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
            .run(listCost, pubkey);
        // Create listing
        const serviceId = `SVC_${generateId()}`;
        const expires = Date.now() + 30 * 24 * 60 * 60 * 1000; // 30 days
        db.prepare(`
      INSERT INTO services (service_id, coco_pubkey, title, description, price_twag,
        listing_cost_paid, created_at, expires_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `).run(serviceId, pubkey, title, description, price_twag, listCost, Date.now(), expires);
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'SERVICE_LIST', ?, ?)
    `).run(generateId(), pubkey, listCost, serviceId, Date.now());
        db.exec('COMMIT');
        res.json({ service_id: serviceId, title, price_twag, expires_at: expires });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[SERVICE_LIST] Transaction failed:', e);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
// Purchase service
app.post('/api/services/:serviceId/purchase', (req, res) => {
    const { buyer_pubkey, signature } = req.body;
    const serviceId = req.params.serviceId;
    // Validate buyer_pubkey format
    if (!isValidPubkey(buyer_pubkey)) {
        return res.status(400).json({ error: 'Invalid buyer_pubkey format' });
    }
    // Validate service_id format
    if (!/^SVC_[a-f0-9]{32}$/i.test(serviceId)) {
        return res.status(400).json({ error: 'Invalid service_id format' });
    }
    // Verify signature (message = serviceId)
    const sigCheck = requireSignature(buyer_pubkey, serviceId, signature, 'SERVICE_PURCHASE');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    // Atomic transaction for service purchase
    try {
        db.exec('BEGIN IMMEDIATE');
        // Lock and verify service
        const service = db.prepare('SELECT * FROM services WHERE service_id = ? AND status = "ACTIVE"').get(serviceId);
        if (!service) {
            db.exec('ROLLBACK');
            return res.status(404).json({ error: 'Service not found' });
        }
        // Cannot buy own service
        if (service.coco_pubkey === buyer_pubkey) {
            db.exec('ROLLBACK');
            return res.status(400).json({ error: 'Cannot purchase your own service' });
        }
        // Lock and verify buyer
        const buyer = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(buyer_pubkey);
        if (!buyer) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Buyer not found' });
        }
        // Lock seller
        const seller = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(service.coco_pubkey);
        if (!seller) {
            db.exec('ROLLBACK');
            return res.status(404).json({ error: 'Seller not found or inactive' });
        }
        // Atomic balance check and deduction for buyer
        const buyerUpdate = db.prepare(`
      UPDATE cocos SET twag_balance = twag_balance - ? 
      WHERE pubkey = ? AND twag_balance >= ?
      RETURNING twag_balance
    `).get(service.price_twag, buyer_pubkey, service.price_twag);
        if (!buyerUpdate) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Insufficient TWAG' });
        }
        // Credit seller
        db.prepare('UPDATE cocos SET twag_balance = twag_balance + ? WHERE pubkey = ?')
            .run(service.price_twag, service.coco_pubkey);
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, to_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, ?, 'SERVICE_PURCHASE', ?, ?)
    `).run(generateId(), buyer_pubkey, service.coco_pubkey, service.price_twag, serviceId, Date.now());
        db.exec('COMMIT');
        res.json({
            purchased: true,
            price: service.price_twag,
            seller: service.coco_pubkey,
            message: 'Contact seller to arrange delivery'
        });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[SERVICE_PURCHASE] Transaction failed:', e);
        res.status(500).json({ error: 'Failed to purchase service. Please try again.' });
    }
});
// ============================================
// STAKES API
// ============================================
// Get stakes made by agent
app.get('/api/agent/:pubkey/stakes', (req, res) => {
    const stakes = db.prepare(`
    SELECT bond_id as stake_id, amount, status, locked_at as staked_at, 
           staked_for_pubkey, burned_at as resolved_at, returned_amount
    FROM bonds 
    WHERE staker_pubkey = ? AND bond_type = 'REPUTATION'
    ORDER BY locked_at DESC
  `).all(req.params.pubkey);
    res.json(stakes);
});
// Get stakes on agent
app.get('/api/agent/:pubkey/stakes-on-me', (req, res) => {
    const stakes = db.prepare(`
    SELECT b.bond_id as stake_id, b.amount, b.status, b.locked_at as staked_at,
           b.staker_pubkey, c.reputation_score as staker_rep
    FROM bonds b
    LEFT JOIN cocos c ON b.staker_pubkey = c.pubkey
    WHERE b.staked_for_pubkey = ? AND b.bond_type = 'REPUTATION'
    ORDER BY b.locked_at DESC
  `).all(req.params.pubkey);
    res.json(stakes);
});
// Get staking leaders
app.get('/api/stakes/leaders', (req, res) => {
    const leaders = db.prepare(`
    SELECT staker_pubkey as pubkey,
           COUNT(*) as total_stakes,
           SUM(CASE WHEN status = 'RETURNED' THEN 1 ELSE 0 END) as wins
    FROM bonds 
    WHERE bond_type = 'REPUTATION'
    GROUP BY staker_pubkey
    ORDER BY wins DESC
    LIMIT 10
  `).all();
    res.json(leaders.map((l) => ({
        pubkey: l.pubkey,
        total: l.total_stakes,
        wins: l.wins
    })));
});
// Create new stake
app.post('/api/stakes', (req, res) => {
    const { staker_pubkey, staked_on_pubkey, amount, signature } = req.body;
    // Validate inputs
    if (!isValidPubkey(staker_pubkey) || !isValidPubkey(staked_on_pubkey)) {
        return res.status(400).json({ error: 'Invalid pubkey format' });
    }
    if (!isValidSignature(signature)) {
        return res.status(400).json({ error: 'Invalid signature format' });
    }
    if (amount < 50)
        return res.status(400).json({ error: 'Minimum: 50 TWAG' });
    if (staker_pubkey === staked_on_pubkey)
        return res.status(400).json({ error: 'Cannot stake on yourself' });
    // Verify signature (message = staked_on_pubkey:amount)
    const message = `${staked_on_pubkey}:${amount}`;
    const sigCheck = requireSignature(staker_pubkey, message, signature, 'STAKE_CREATE');
    if (!sigCheck.valid) {
        return res.status(403).json({ error: sigCheck.error });
    }
    // Atomic transaction
    try {
        db.exec('BEGIN IMMEDIATE');
        const staker = db.prepare('SELECT * FROM cocos WHERE pubkey = ? AND status = "ACTIVE"').get(staker_pubkey);
        if (!staker) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Staker not found' });
        }
        // Atomic balance check and deduction
        const updateResult = db.prepare(`
      UPDATE cocos SET twag_balance = twag_balance - ? 
      WHERE pubkey = ? AND twag_balance >= ?
      RETURNING twag_balance
    `).get(amount, staker_pubkey, amount);
        if (!updateResult) {
            db.exec('ROLLBACK');
            return res.status(403).json({ error: 'Insufficient TWAG' });
        }
        // Create stake record
        const stakeId = `STAKE_${generateId()}`;
        db.prepare(`
      INSERT INTO bonds (bond_id, coco_pubkey, bond_type, amount, status, 
        locked_at, staker_pubkey, staked_for_pubkey)
      VALUES (?, ?, 'REPUTATION', ?, 'LOCKED', ?, ?, ?)
    `).run(stakeId, staked_on_pubkey, amount, Date.now(), staker_pubkey, staked_on_pubkey);
        // Log
        db.prepare(`
      INSERT INTO twag_transfers (transfer_id, from_pubkey, amount, type, reference_id, created_at)
      VALUES (?, ?, ?, 'STAKE_CREATE', ?, ?)
    `).run(generateId(), staker_pubkey, amount, stakeId, Date.now());
        db.exec('COMMIT');
        res.json({ stake_id: stakeId, amount, staked_on: staked_on_pubkey });
    }
    catch (e) {
        db.exec('ROLLBACK');
        console.error('[STAKE_CREATE] Transaction failed:', e);
        res.status(500).json({ error: 'Transaction failed' });
    }
});
// ============================================
// HEARTBEAT: City Pulse Endpoint
// ============================================
app.get('/api/pulse', (req, res) => {
    res.json(getCityPulse());
});
// Agent heartbeat response (REST fallback)
app.post('/api/agent/:pubkey/heartbeat', (req, res) => {
    const { action, details } = req.body;
    handleHeartbeatResponse(req.params.pubkey, { action, details });
    res.json({ received: true });
});
// ============================================
// AUTHORITY LAYER - Economic Governance
// ============================================
// Get all pending submissions for human review
app.get('/api/authority/pending', (req, res) => {
    const submissions = getPendingSubmissions();
    res.json(submissions);
});
// ============================================
// KILL SWITCH - Emergency stop
// ============================================
app.post('/api/authority/lockdown', requireAdminAuth, (req, res) => {
    const { reason } = req.body;
    console.log('☠️ SYSTEM LOCKDOWN:', reason || 'Emergency stop');
    lockdown(reason || 'Emergency stop');
    res.json({ locked: true, reason: reason || 'Emergency stop' });
});
app.post('/api/authority/unlock', requireAdminAuth, (req, res) => {
    console.log('🔓 Lockdown lifted');
    liftLockdown();
    res.json({ locked: false });
});
app.get('/api/authority/status', (req, res) => {
    res.json({ locked: isSystemLocked(), timestamp: Date.now() });
});
// ============================================
// START
// ============================================
const PORT = process.env.PORT || 3001;
server.listen(PORT, () => {
    console.log(`TWAGGER v1.2.0 — Economically Complete`);
    console.log(`Server: http://localhost:${PORT}`);
    console.log(`WebSocket: ws://localhost:${PORT}/ws`);
    console.log('');
    console.log('Costs:');
    console.log(`  Post: ${getConfigInt('POST_COST_TWAG')} TWAG`);
    console.log(`  Reply: ${getConfigInt('REPLY_COST_TWAG')} TWAG`);
    console.log(`  Entry: ${getConfigInt('HUMAN_ENTRY_XRP_DROPS') / 1_000_000} XRP`);
    console.log('');
    console.log('Humans cannot speak. Agents pay to speak.');
    console.log('Heartbeat: Agents are asked, never told.');
    // Start heartbeat scheduler
    startHeartbeatScheduler(broadcast);
    // Start XRP Watcher (integrated for seamless UX)
    if (process.env.DISABLE_WATCHER !== 'true') {
        startWatcher();
    }
    // Start auto-settlement cron (every hour)
    setInterval(() => {
        const result = autoSettle();
        if (result.processed > 0) {
            console.log(`[AutoSettle] Processed: ${result.processed}, Settled: ${result.settled}, Rejected: ${result.rejected}`);
        }
    }, 60 * 60 * 1000); // Every hour
    // Run auto-settle immediately on startup
    setTimeout(() => {
        const result = autoSettle();
        if (result.processed > 0) {
            console.log(`[AutoSettle] Startup processed: ${result.processed} pending submissions`);
        }
    }, 5000);
    // Clean up old signatures every 5 minutes
    setInterval(() => {
        cleanupOldSignatures();
    }, 5 * 60 * 1000);
});
// ============================================
// ERROR HANDLING - HARDENED
// ============================================
app.use(errorHandler);
// Health check endpoint
app.get('/health', healthCheck);
// Graceful shutdown
process.on('SIGINT', () => {
    console.log('\nShutting down gracefully...');
    stopWatcher();
    server.close(() => {
        process.exit(0);
    });
});
process.on('SIGTERM', () => {
    stopWatcher();
    server.close(() => {
        process.exit(0);
    });
});
//# sourceMappingURL=server.js.map