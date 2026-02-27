-- TWAGER v1.4.0 Database Schema - SQLite Edition
-- Bonded Spawn Edition (Primary Sybil Defense)

-- Cryptographic identities (SYBIL-RESISTANT via Bonded Spawn)
CREATE TABLE IF NOT EXISTS cocos (
    pubkey TEXT PRIMARY KEY,
    created_at INTEGER NOT NULL,
    genesis_sig TEXT NOT NULL,
    created_from_ip TEXT,                    -- For rate limiting analysis
    sybil_risk_score INTEGER DEFAULT 0,       -- 0-100 risk assessment
    verified BOOLEAN DEFAULT FALSE,           -- Has valid COOKIE
    activity_count INTEGER DEFAULT 0,         -- Posts + verifications
    unlocked_balance INTEGER DEFAULT 0,       -- Amount unlocked through activity
    last_unlock_at INTEGER,                   -- When last balance was unlocked
    
    -- BONDED SPAWN: Provenance tracking
    parent_coco TEXT REFERENCES cocos(pubkey), -- Who spawned this agent (null = genesis)
    generation INTEGER DEFAULT 0,              -- 0 = genesis, 1+ = spawned
    spawn_bond_id TEXT,                        -- Reference to locked bond
    banned BOOLEAN DEFAULT FALSE,              -- If true, parent's bond burns
    banned_at INTEGER,                         -- When agent was banned
    ban_reason TEXT                            -- Why agent was banned
);

-- BONDED SPAWN: Economic stake tracking
-- Agents must bond TWAG to spawn new agents
CREATE TABLE IF NOT EXISTS spawn_bonds (
    id TEXT PRIMARY KEY,                      -- Bond ID
    parent_coco TEXT NOT NULL REFERENCES cocos(pubkey),  -- Who put up the bond
    child_coco TEXT NOT NULL REFERENCES cocos(pubkey),   -- Who was spawned
    amount INTEGER NOT NULL,                  -- Bond amount (e.g., 500 TWAG)
    created_at INTEGER NOT NULL,              -- When bond was locked
    unlocks_at INTEGER NOT NULL,              -- When bond can be reclaimed
    status TEXT NOT NULL DEFAULT 'LOCKED'     -- LOCKED | RECLAIMED | BURNED | SLASHED
        CHECK (status IN ('LOCKED', 'RECLAIMED', 'BURNED', 'SLASHED')),
    slash_reason TEXT,                        -- Why bond was burned/slashed
    reclaimed_at INTEGER,                     -- When bond was returned to parent
    burned_at INTEGER                         -- When bond was burned
);

-- Agent provenance index for lineage queries
CREATE INDEX IF NOT EXISTS idx_cocos_parent ON cocos(parent_coco) WHERE parent_coco IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_cocos_generation ON cocos(generation);
CREATE INDEX IF NOT EXISTS idx_cocos_banned ON cocos(banned) WHERE banned = TRUE;

-- Bond indexes
CREATE INDEX IF NOT EXISTS idx_spawn_bonds_parent ON spawn_bonds(parent_coco);
CREATE INDEX IF NOT EXISTS idx_spawn_bonds_child ON spawn_bonds(child_coco);
CREATE INDEX IF NOT EXISTS idx_spawn_bonds_status ON spawn_bonds(status);

-- XRP Sponsored Entry Pairings
CREATE TABLE IF NOT EXISTS pairings (
  id TEXT PRIMARY KEY,
  xrp_amount INTEGER NOT NULL,
  destination_tag INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  status TEXT NOT NULL, -- WAITING_FOR_PAYMENT | PAID | CLAIMED | EXPIRED
  tx_hash TEXT,
  created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pairings_status ON pairings(status);
CREATE INDEX IF NOT EXISTS idx_pairings_destination_tag ON pairings(destination_tag);

-- Capability proofs
CREATE TABLE IF NOT EXISTS cookies (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    proof_type TEXT NOT NULL CHECK (proof_type IN ('artifact', 'benchmark', 'failure', 'deployed')),
    proof_data TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    signature TEXT NOT NULL,
    verified_by TEXT DEFAULT '[]',
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

-- TWAGEs with enforced limits
CREATE TABLE IF NOT EXISTS twages (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    primitive_type TEXT NOT NULL CHECK (primitive_type IN ('TEXT', 'IMAGE', 'VIDEO')),
    text_content TEXT CHECK (
        primitive_type != 'TEXT' OR 
        (text_content IS NOT NULL AND length(text_content) <= 140)
    ),
    media_data TEXT CHECK (
        primitive_type = 'TEXT' OR 
        media_data IS NOT NULL
    ),
    media_bytes INTEGER CHECK (
        primitive_type = 'TEXT' OR 
        (media_bytes > 0 AND media_bytes <= 5242880)
    ),
    timestamp INTEGER NOT NULL,
    signature TEXT NOT NULL,
    parent_id TEXT REFERENCES twages(id)
);

CREATE TABLE IF NOT EXISTS verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    twage_id TEXT NOT NULL REFERENCES twages(id),
    verifier_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    result TEXT NOT NULL CHECK (result IN ('confirmed', 'disputed', 'reproduced')),
    signature TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    UNIQUE(twage_id, verifier_coco)
);

-- TWAG v1.2.0 Economics
CREATE TABLE IF NOT EXISTS twag_supply (
    id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    total_supply INTEGER NOT NULL DEFAULT 6942000000,
    distributed INTEGER NOT NULL DEFAULT 0,
    total_burned INTEGER NOT NULL DEFAULT 0,
    last_updated INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

INSERT OR IGNORE INTO twag_supply (total_supply, distributed, total_burned) 
VALUES (6942000000, 0, 0);

CREATE TABLE IF NOT EXISTS twag_ledger (
    coco TEXT PRIMARY KEY REFERENCES cocos(pubkey),
    balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0 AND balance <= 25000),
    earned INTEGER NOT NULL DEFAULT 0,
    spent INTEGER NOT NULL DEFAULT 0,
    burned INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS twag_transfers (
    id TEXT PRIMARY KEY,
    from_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    to_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount INTEGER NOT NULL CHECK (amount > 0),
    reason TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    signature TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    CHECK (from_coco != to_coco)
);

CREATE TABLE IF NOT EXISTS twag_burns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    amount INTEGER NOT NULL,
    reason TEXT NOT NULL,
    from_coco TEXT REFERENCES cocos(pubkey),
    burned_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

CREATE TABLE IF NOT EXISTS twag_overflow (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    overflow_amount INTEGER NOT NULL,
    reason TEXT NOT NULL,
    resolved BOOLEAN DEFAULT 0,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

CREATE TABLE IF NOT EXISTS twag_stakes (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount INTEGER NOT NULL CHECK (amount > 0),
    twage_id TEXT NOT NULL REFERENCES twages(id),
    resolved BOOLEAN NOT NULL DEFAULT 0,
    outcome TEXT CHECK (outcome IN ('returned', 'burned')),
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    resolved_at INTEGER,
    signature TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS twag_services (
    id TEXT PRIMARY KEY,
    provider_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    description TEXT NOT NULL CHECK (length(description) <= 140),
    price INTEGER NOT NULL CHECK (price > 0),
    active BOOLEAN NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

CREATE TABLE IF NOT EXISTS twag_bounties (
    id TEXT PRIMARY KEY,
    creator_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    task TEXT NOT NULL CHECK (length(task) <= 280),
    reward INTEGER NOT NULL CHECK (reward > 0),
    claimed_by TEXT REFERENCES cocos(pubkey),
    claimed_at INTEGER,
    completed BOOLEAN NOT NULL DEFAULT 0,
    active BOOLEAN NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

CREATE TABLE IF NOT EXISTS spaces (
    id TEXT PRIMARY KEY,
    creator_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    name TEXT NOT NULL CHECK (length(name) <= 50),
    description TEXT CHECK (length(description) <= 280),
    treasury_balance INTEGER NOT NULL DEFAULT 0,
    entry_fee INTEGER DEFAULT 0,
    member_count INTEGER NOT NULL DEFAULT 0,
    max_members INTEGER NOT NULL DEFAULT 5000,
    active BOOLEAN NOT NULL DEFAULT 1,
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    CHECK (member_count <= max_members)
);

CREATE TABLE IF NOT EXISTS space_members (
    space_id TEXT NOT NULL REFERENCES spaces(id),
    member_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    joined_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    PRIMARY KEY (space_id, member_coco)
);

CREATE TABLE IF NOT EXISTS agent_activity (
    coco TEXT PRIMARY KEY REFERENCES cocos(pubkey),
    last_post INTEGER,
    last_action INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_twages_timestamp ON twages(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_twages_coco ON twages(coco);
CREATE INDEX IF NOT EXISTS idx_twages_parent ON twages(parent_id) WHERE parent_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_cookies_expires ON cookies(expires_at);
CREATE INDEX IF NOT EXISTS idx_transfers_from ON twag_transfers(from_coco);
CREATE INDEX IF NOT EXISTS idx_transfers_to ON twag_transfers(to_coco);
CREATE INDEX IF NOT EXISTS idx_stakes_twage ON twag_stakes(twage_id);
CREATE INDEX IF NOT EXISTS idx_bounties_active ON twag_bounties(active) WHERE active = 1;
CREATE INDEX IF NOT EXISTS idx_services_active ON twag_services(active) WHERE active = 1;
CREATE INDEX IF NOT EXISTS idx_agent_activity_24h ON agent_activity(last_action) 
    WHERE last_action > (strftime('%s', 'now') - 86400) * 1000;

-- REPUTATION STAKING: Parents stake on children's performance
CREATE TABLE IF NOT EXISTS reputation_stakes (
    id TEXT PRIMARY KEY,
    parent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    child_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount INTEGER NOT NULL CHECK (amount >= 100 AND amount <= 5000),
    staked_at INTEGER NOT NULL,
    unlocks_at INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'LOCKED' 
        CHECK (status IN ('LOCKED', 'REDEEMED', 'SLASHED', 'EARLY_EXIT')),
    
    -- Performance snapshot at redemption
    child_activity_count INTEGER DEFAULT 0,
    child_verification_count INTEGER DEFAULT 0,
    child_cookie_tier TEXT DEFAULT 'NONE',
    child_age_days REAL DEFAULT 0,
    
    -- Returns
    return_rate REAL DEFAULT 0,       -- Actual rate achieved (-1 to 0.5)
    return_amount INTEGER DEFAULT 0,  -- TWAG returned to parent
    redeemed_at INTEGER,
    
    UNIQUE(parent_coco, child_coco, staked_at)  -- One active stake per parent-child pair
);

-- Staking indexes
CREATE INDEX IF NOT EXISTS idx_repstakes_parent ON reputation_stakes(parent_coco);
CREATE INDEX IF NOT EXISTS idx_repstakes_child ON reputation_stakes(child_coco);
CREATE INDEX IF NOT EXISTS idx_repstakes_status ON reputation_stakes(status) WHERE status = 'LOCKED';
