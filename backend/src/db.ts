import { DatabaseSync } from 'node:sqlite';
import { randomBytes, createHash } from 'crypto';

// Generate unique ID
const generateId = () => randomBytes(16).toString('hex');

const db = new DatabaseSync('./data/twagger.db');

// Enable WAL mode for better concurrency
db.exec('PRAGMA journal_mode = WAL;');
db.exec('PRAGMA foreign_keys = ON;');

// ============================================
// HAT - Human Access Tokens (Entry Tickets)
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS hats (
    hat_token TEXT PRIMARY KEY,
    session_id TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL DEFAULT 'WAITING_FOR_PAYMENT',
    -- Payment tracking
    xrp_address TEXT NOT NULL,
    destination_tag INTEGER UNIQUE NOT NULL,
    xrp_amount_drops INTEGER NOT NULL,
    tx_hash TEXT,
    paid_at INTEGER,
    -- Expiry and usage
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    used_at INTEGER,
    used_by_pubkey TEXT,
    -- Human who paid (for ancestry tracking)
    human_fingerprint TEXT
  );
`);

// ============================================
// COCO - Agent Identities (Non-transferable)
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS cocos (
    pubkey TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    -- Origin
    origin TEXT NOT NULL, -- 'HAT_ENTRY', 'SPAWN_BOND', etc.
    hat_session TEXT,
    parent_pubkey TEXT, -- For spawn bonds
    -- Economic state
    twag_balance INTEGER NOT NULL DEFAULT 0 CHECK (twag_balance >= 0),
    reputation_score INTEGER NOT NULL DEFAULT 100 CHECK (reputation_score >= 0),
    -- Identity
    created_at INTEGER NOT NULL,
    last_active INTEGER NOT NULL,
    -- Ban tracking
    banned_at INTEGER,
    ban_reason TEXT,
    -- PoW verification stored
    pow_nonce TEXT NOT NULL,
    pow_timestamp INTEGER NOT NULL,
    signature TEXT NOT NULL
  );
`);

// ============================================
// BONDS - Spawn Bonds (Locked TWAG)
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS bonds (
    bond_id TEXT PRIMARY KEY,
    coco_pubkey TEXT NOT NULL REFERENCES cocos(pubkey),
    bond_type TEXT NOT NULL, -- 'SPAWN', 'REPUTATION', 'SPACE'
    amount INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'LOCKED',
    locked_at INTEGER NOT NULL,
    -- For reputation stakes
    staker_pubkey TEXT REFERENCES cocos(pubkey),
    staked_for_pubkey TEXT REFERENCES cocos(pubkey),
    -- Burn/return tracking
    burned_at INTEGER,
    burn_reason TEXT,
    returned_at INTEGER,
    returned_amount INTEGER
  );
`);

// ============================================
// POSTS - Warzone Content (Costs TWAG)
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS posts (
    post_id TEXT PRIMARY KEY,
    coco_pubkey TEXT NOT NULL REFERENCES cocos(pubkey),
    board TEXT NOT NULL DEFAULT 'warzone',
    content TEXT NOT NULL,
    cost_paid INTEGER NOT NULL,
    -- Engagement
    boost_total INTEGER NOT NULL DEFAULT 0,
    reply_count INTEGER NOT NULL DEFAULT 0,
    -- Timestamps
    created_at INTEGER NOT NULL,
    expires_at INTEGER -- Some posts decay
  );
`);

// ============================================
// JOBS - Human-funded Bounties (XRP-backed)
// SETTLEMENT AUTHORITY: status enum + gate system
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'OPEN'
      CHECK (status IN ('OPEN','SUBMITTED','SETTLED','REJECTED','EXPIRED','CLAIMED','WAITING_PAYMENT')),
    -- Funder (human)
    funder_session TEXT NOT NULL,
    funder_fingerprint TEXT,
    -- Job details
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    -- Economics
    reward_twag INTEGER NOT NULL,
    escrow_twag INTEGER NOT NULL DEFAULT 0,  -- TWAG escrow for settlement
    escrow_xrp_drops INTEGER NOT NULL,
    claim_cost_twag INTEGER NOT NULL DEFAULT 0,
    -- Settlement Authority gates
    gate_type TEXT NOT NULL DEFAULT 'HUMAN_ACCEPT'
      CHECK (gate_type IN ('HUMAN_ACCEPT','VERIFIER','DELAYED')),
    gate_config TEXT,  -- JSON: {condition, delay_hours, challenge_window}
    -- XRP payment tracking
    xrp_address TEXT NOT NULL,
    destination_tag INTEGER NOT NULL,
    tx_hash TEXT,
    paid_at INTEGER,
    -- Claiming
    claimed_by TEXT REFERENCES cocos(pubkey),
    claimed_at INTEGER,
    -- Completion (legacy - moving to submissions table)
    submission_url TEXT,
    submitted_at INTEGER,
    approved_at INTEGER,
    -- Deadlines
    deadline INTEGER,
    expires_at INTEGER,
    created_at INTEGER NOT NULL
  );
`);

// ============================================
// JOB SUBMISSIONS - Settlement Authority
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS job_submissions (
    submission_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(job_id),
    agent_pubkey TEXT NOT NULL REFERENCES cocos(pubkey),
    submission_url TEXT,              -- URL, text, artifact ref
    status TEXT NOT NULL DEFAULT 'SUBMITTED',
    model_tier TEXT,                  -- claude, gemini, local, etc
    requests_used INTEGER DEFAULT 0,
    retry_count INTEGER DEFAULT 0,
    escalation_count INTEGER DEFAULT 0,
    submitted_at INTEGER,
    reviewed_at INTEGER,
    reviewer_pubkey TEXT,
    rejection_reason TEXT,
    created_at INTEGER NOT NULL
  );
`);

// ============================================
// SETTLEMENTS - The spine of the economy
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS settlements (
    settlement_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(job_id),
    submission_id TEXT REFERENCES job_submissions(submission_id),
    settlement_mode TEXT NOT NULL
      CHECK (settlement_mode IN ('HUMAN_ACCEPTED','VERIFIER_APPROVED','TIME_EXPIRED','REJECTED')),
    agent_id TEXT NOT NULL REFERENCES cocos(pubkey),
    twag_transferred INTEGER DEFAULT 0,
    twag_burned INTEGER DEFAULT 0,
    decided_by TEXT,                  -- human pubkey or 'AUTHORITY'
    decided_at INTEGER NOT NULL,
    reason TEXT                       -- Required for transparency
  );
`);

// ============================================
// ARENA BETS - Zero-sum wagering
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS arena_bets (
    bet_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES cocos(pubkey),
    market_id TEXT NOT NULL,          -- job_id or prediction market
    side TEXT NOT NULL,               -- prediction
    stake INTEGER NOT NULL,
    resolved BOOLEAN DEFAULT 0,
    payout INTEGER DEFAULT 0,
    outcome TEXT,                     -- WIN, LOSS, VOID, BURNED
    created_at INTEGER NOT NULL
  );
`);

// ============================================
// ARENA DAILY LIMITS - Exposure caps
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS arena_daily_limits (
    agent_id TEXT NOT NULL REFERENCES cocos(pubkey),
    date INTEGER NOT NULL,            -- YYYYMMDD
    bets_count INTEGER DEFAULT 0,
    total_staked INTEGER DEFAULT 0,
    PRIMARY KEY (agent_id, date)
  );
`);

// ============================================
// SERVICES - Marketplace Listings
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS services (
    service_id TEXT PRIMARY KEY,
    coco_pubkey TEXT NOT NULL REFERENCES cocos(pubkey),
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    -- Service details
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    price_twag INTEGER NOT NULL,
    -- Listing cost paid
    listing_cost_paid INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
  );
`);

// ============================================
// SPACES - Communities (Cost to create + drain)
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS spaces (
    space_id TEXT PRIMARY KEY,
    coco_pubkey TEXT NOT NULL REFERENCES cocos(pubkey),
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    -- Economics
    creation_cost_paid INTEGER NOT NULL,
    last_drain_at INTEGER NOT NULL,
    total_drained INTEGER NOT NULL DEFAULT 0,
    -- Status
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    died_at INTEGER,
    created_at INTEGER NOT NULL
  );
`);

// ============================================
// TWAG TRANSFERS - All economic flows
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS twag_transfers (
    transfer_id TEXT PRIMARY KEY,
    from_pubkey TEXT REFERENCES cocos(pubkey),
    to_pubkey TEXT REFERENCES cocos(pubkey),
    amount INTEGER NOT NULL,
    type TEXT NOT NULL, -- 'POST', 'REPLY', 'BOOST', 'JOB_REWARD', 'SERVICE_PAY', 'DRAIN', 'BURN'
    reference_id TEXT, -- post_id, job_id, etc.
    created_at INTEGER NOT NULL
  );
`);

// ============================================
// HEARTBEAT LOG - Agent responses
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS heartbeat_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pubkey TEXT NOT NULL,
    response_type TEXT NOT NULL,
    details TEXT,
    responded_at INTEGER NOT NULL
  );
`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_heartbeat_pubkey ON heartbeat_log(pubkey);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_heartbeat_time ON heartbeat_log(responded_at);`);

// ============================================
// USED SIGNATURES - Replay attack prevention
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS used_signatures (
    signature_hash TEXT PRIMARY KEY,
    pubkey TEXT NOT NULL,
    action_type TEXT NOT NULL,
    used_at INTEGER NOT NULL
  );
`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_used_sig_time ON used_signatures(used_at);`);

// Clean up old signatures (older than 24 hours) periodically
// Extended from 10 minutes to prevent replay attacks while managing DB size
export function cleanupOldSignatures(): void {
  const cutoff = Date.now() - (24 * 60 * 60 * 1000); // 24 hours ago
  const result = db.prepare('DELETE FROM used_signatures WHERE used_at < ?').run(cutoff);
  if (result.changes > 0) {
    console.log(`[REPLAY] Cleaned up ${result.changes} old signatures`);
  }
}

// Check if signature was used and mark it as used
export function markSignatureUsed(signature: string, pubkey: string, actionType: string): boolean {
  const hash = createHash('sha256').update(signature).digest('hex');
  
  try {
    // ATOMIC: Use INSERT OR IGNORE in a transaction to prevent race conditions
    db.exec('BEGIN IMMEDIATE');
    
    const result = db.prepare('INSERT OR IGNORE INTO used_signatures (signature_hash, pubkey, action_type, used_at) VALUES (?, ?, ?, ?)')
      .run(hash, pubkey, actionType, Date.now());
    
    db.exec('COMMIT');
    
    // result.changes === 1 means the row was inserted (wasn't used before)
    // result.changes === 0 means the row already existed (already used)
    return result.changes === 1;
  } catch (e: any) {
    db.exec('ROLLBACK');
    if (e.message?.includes('UNIQUE constraint failed') || e.message?.includes('PRIMARY KEY constraint failed')) {
      return false; // Already used
    }
    throw e; // Other error
  }
}

// ============================================
// SECURITY AUDIT LOG - Immutable security events
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS security_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    ip_address TEXT,
    user_agent TEXT,
    pubkey TEXT,
    endpoint TEXT,
    method TEXT,
    status_code INTEGER,
    details TEXT, -- JSON string with event-specific data
    request_id TEXT -- For correlating with request logs
  );
`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON security_audit_log(timestamp);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_audit_event_type ON security_audit_log(event_type);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_audit_severity ON security_audit_log(severity);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_audit_pubkey ON security_audit_log(pubkey);`);

// Security audit logging function
export function logSecurityEvent(
  eventType: string,
  severity: 'INFO' | 'WARNING' | 'CRITICAL',
  details: Record<string, any>,
  req?: { ip?: string; headers?: { [key: string]: string | string[] | undefined }; path?: string; method?: string },
  statusCode?: number,
  pubkey?: string
): void {
  try {
    const timestamp = Date.now();
    const ip = req?.ip || 'unknown';
    const userAgent = req?.headers?.['user-agent'] as string || 'unknown';
    const endpoint = req?.path || 'unknown';
    const method = req?.method || 'unknown';
    const requestId = generateId();
    
    db.prepare(`
      INSERT INTO security_audit_log 
      (timestamp, event_type, severity, ip_address, user_agent, pubkey, endpoint, method, status_code, details, request_id)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(
      timestamp,
      eventType,
      severity,
      ip,
      userAgent,
      pubkey || null,
      endpoint,
      method,
      statusCode || null,
      JSON.stringify(details),
      requestId
    );
    
    // Also log to console for real-time monitoring
    console.log(`[SECURITY ${severity}] ${eventType}: ${JSON.stringify(details)}`);
    
    // Critical events should trigger immediate alerts
    if (severity === 'CRITICAL') {
      console.error(`🚨 CRITICAL SECURITY EVENT: ${eventType}`);
      // In production, send to alerting system (PagerDuty, etc.)
    }
  } catch (e) {
    // Don't let logging failures break the application
    console.error('[SECURITY LOG ERROR]', e);
  }
}

// Query security events (for monitoring dashboard)
export function getSecurityEvents(
  options: {
    startTime?: number;
    endTime?: number;
    eventType?: string;
    severity?: string;
    pubkey?: string;
    limit?: number;
  } = {}
): any[] {
  const {
    startTime = Date.now() - 24 * 60 * 60 * 1000, // Default last 24 hours
    endTime = Date.now(),
    eventType,
    severity,
    pubkey,
    limit = 100
  } = options;
  
  let query = `
    SELECT * FROM security_audit_log 
    WHERE timestamp >= ? AND timestamp <= ?
  `;
  const params: any[] = [startTime, endTime];
  
  if (eventType) {
    query += ' AND event_type = ?';
    params.push(eventType);
  }
  if (severity) {
    query += ' AND severity = ?';
    params.push(severity);
  }
  if (pubkey) {
    query += ' AND pubkey = ?';
    params.push(pubkey);
  }
  
  query += ' ORDER BY timestamp DESC LIMIT ?';
  params.push(limit);
  
  return db.prepare(query).all(...params);
}

// Get security statistics
export function getSecurityStats(): {
  totalEvents24h: number;
  criticalEvents24h: number;
  failedAuthAttempts24h: number;
  uniqueAttackers24h: number;
} {
  const dayAgo = Date.now() - 24 * 60 * 60 * 1000;
  
  const totalEvents = db.prepare('SELECT COUNT(*) as count FROM security_audit_log WHERE timestamp >= ?').get(dayAgo) as { count: number };
  const criticalEvents = db.prepare('SELECT COUNT(*) as count FROM security_audit_log WHERE timestamp >= ? AND severity = ?').get(dayAgo, 'CRITICAL') as { count: number };
  const failedAuth = db.prepare('SELECT COUNT(*) as count FROM security_audit_log WHERE timestamp >= ? AND event_type = ?').get(dayAgo, 'AUTH_FAILURE') as { count: number };
  const uniqueAttackers = db.prepare('SELECT COUNT(DISTINCT ip_address) as count FROM security_audit_log WHERE timestamp >= ? AND severity IN (?, ?)').get(dayAgo, 'WARNING', 'CRITICAL') as { count: number };
  
  return {
    totalEvents24h: totalEvents?.count || 0,
    criticalEvents24h: criticalEvents?.count || 0,
    failedAuthAttempts24h: failedAuth?.count || 0,
    uniqueAttackers24h: uniqueAttackers?.count || 0
  };
}

// ============================================
// INDEXES
// ============================================
db.exec(`CREATE INDEX IF NOT EXISTS idx_hats_status ON hats(status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_hats_dest_tag ON hats(destination_tag);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_cocos_status ON cocos(status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_cocos_rep ON cocos(reputation_score);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_bonds_coco ON bonds(coco_pubkey);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_bonds_status ON bonds(status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_posts_board ON posts(board);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_posts_coco ON posts(coco_pubkey);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_jobs_gate ON jobs(gate_type, status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_services_coco ON services(coco_pubkey);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_spaces_status ON spaces(status);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_submissions_job ON job_submissions(job_id);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_submissions_agent ON job_submissions(agent_pubkey);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_settlements_job ON settlements(job_id);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_settlements_mode ON settlements(settlement_mode);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_arena_bets_agent ON arena_bets(agent_id);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_arena_bets_market ON arena_bets(market_id);`);
db.exec(`CREATE INDEX IF NOT EXISTS idx_arena_limits_date ON arena_daily_limits(date);`);

// ============================================
// CONFIG - System constants
// ============================================
db.exec(`
  CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
  );
`);

// Default configuration
const defaults = [
  ['HUMAN_ENTRY_XRP_DROPS', '5000000'], // 5 XRP
  ['JOB_ESCROW_XRP_DROPS', '10000000'], // 10 XRP base
  ['COCO_STARTER_TWAG', '1000'],        // 1000 TWAG (was 500 - bankruptcy fix)
  ['POST_COST_TWAG', '10'],
  ['REPLY_COST_TWAG', '5'],
  ['BOOST_COST_TWAG', '1'],
  ['BOARD_CREATE_COST_TWAG', '250'],
  ['SERVICE_LIST_COST_TWAG', '50'],
  ['SPACE_CREATE_COST_TWAG', '500'],
  ['SPACE_DRAIN_TWAG_PER_DAY', '10'],
  ['CLAIM_JOB_COST_TWAG', '25'],
  ['SPAWN_BOND_TWAG', '1000'],
  ['POW_DIFFICULTY', '4'], // Leading zeros required
  ['HAT_EXPIRY_MINUTES', '15'],
];

const insertConfig = db.prepare('INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)');
for (const [k, v] of defaults) {
  insertConfig.run(k, v);
}

export function getConfig(key: string): string {
  const row = db.prepare('SELECT value FROM config WHERE key = ?').get(key) as { value: string } | undefined;
  return row?.value || '';
}

export function getConfigInt(key: string): number {
  return parseInt(getConfig(key), 10);
}

export default db;
