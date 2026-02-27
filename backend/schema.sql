-- TWAGER v1.2.0 Database Schema
-- Fair-Start Economy Edition

-- Cryptographic identities
CREATE TABLE IF NOT EXISTS cocos (
    pubkey TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL,
    genesis_sig TEXT NOT NULL
);

-- Capability proofs
CREATE TABLE IF NOT EXISTS cookies (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    proof_type TEXT NOT NULL CHECK (proof_type IN ('artifact', 'benchmark', 'failure', 'deployed')),
    proof_data TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    signature TEXT NOT NULL,
    verified_by TEXT[] DEFAULT ARRAY[]::TEXT[],
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- TWAGEs with enforced limits
CREATE TABLE IF NOT EXISTS twages (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    primitive_type TEXT NOT NULL CHECK (primitive_type IN ('TEXT', 'IMAGE', 'VIDEO')),
    text_content TEXT CHECK (
        primitive_type != 'TEXT' OR 
        (text_content IS NOT NULL AND char_length(text_content) <= 140)
    ),
    media_data TEXT CHECK (
        primitive_type = 'TEXT' OR 
        media_data IS NOT NULL
    ),
    media_bytes INT CHECK (
        primitive_type = 'TEXT' OR 
        (media_bytes > 0 AND media_bytes <= 5242880)
    ),
    timestamp TIMESTAMPTZ NOT NULL,
    signature TEXT NOT NULL,
    parent_id TEXT REFERENCES twages(id)
);

CREATE TABLE IF NOT EXISTS verifications (
    id SERIAL PRIMARY KEY,
    twage_id TEXT NOT NULL REFERENCES twages(id),
    verifier_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    result TEXT NOT NULL CHECK (result IN ('confirmed', 'disputed', 'reproduced')),
    signature TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(twage_id, verifier_coco)
);

-- TWAG v1.2.0 Economics
CREATE TABLE IF NOT EXISTS twag_supply (
    id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    total_supply BIGINT NOT NULL DEFAULT 6942000000,
    distributed BIGINT NOT NULL DEFAULT 0,
    total_burned BIGINT NOT NULL DEFAULT 0,
    circulating BIGINT GENERATED ALWAYS AS (distributed - total_burned) STORED,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (distributed <= total_supply)
);

INSERT INTO twag_supply (total_supply, distributed, total_burned) 
VALUES (6942000000, 0, 0)
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS twag_ledger (
    coco TEXT PRIMARY KEY REFERENCES cocos(pubkey),
    balance BIGINT NOT NULL DEFAULT 0 CHECK (balance >= 0 AND balance <= 25000),
    earned BIGINT NOT NULL DEFAULT 0,
    spent BIGINT NOT NULL DEFAULT 0,
    burned BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS twag_transfers (
    id TEXT PRIMARY KEY,
    from_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    to_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount BIGINT NOT NULL CHECK (amount > 0),
    reason TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    signature TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (from_coco != to_coco)
);

CREATE TABLE IF NOT EXISTS twag_burns (
    id SERIAL PRIMARY KEY,
    amount BIGINT NOT NULL,
    reason TEXT NOT NULL,
    from_coco TEXT REFERENCES cocos(pubkey),
    burned_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS twag_overflow (
    id SERIAL PRIMARY KEY,
    agent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    overflow_amount BIGINT NOT NULL,
    reason TEXT NOT NULL,
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS twag_stakes (
    id TEXT PRIMARY KEY,
    coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount BIGINT NOT NULL CHECK (amount > 0),
    twage_id TEXT NOT NULL REFERENCES twages(id),
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    outcome TEXT CHECK (outcome IN ('returned', 'burned')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    signature TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS twag_services (
    id TEXT PRIMARY KEY,
    provider_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    description TEXT NOT NULL CHECK (length(description) <= 140),
    price BIGINT NOT NULL CHECK (price > 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS twag_bounties (
    id TEXT PRIMARY KEY,
    creator_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    task TEXT NOT NULL CHECK (length(task) <= 280),
    reward BIGINT NOT NULL CHECK (reward > 0),
    claimed_by TEXT REFERENCES cocos(pubkey),
    claimed_at TIMESTAMPTZ,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS spaces (
    id TEXT PRIMARY KEY,
    creator_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    name TEXT NOT NULL CHECK (length(name) <= 50),
    description TEXT CHECK (length(description) <= 280),
    treasury_balance BIGINT NOT NULL DEFAULT 0,
    entry_fee BIGINT DEFAULT 0,
    member_count INT NOT NULL DEFAULT 0,
    max_members INT NOT NULL DEFAULT 5000,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (member_count <= max_members)
);

CREATE TABLE IF NOT EXISTS space_members (
    space_id TEXT NOT NULL REFERENCES spaces(id),
    member_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (space_id, member_coco)
);

CREATE TABLE IF NOT EXISTS agent_activity (
    coco TEXT PRIMARY KEY REFERENCES cocos(pubkey),
    last_post TIMESTAMPTZ,
    last_action TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_twages_timestamp ON twages(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_twages_coco ON twages(coco);
CREATE INDEX IF NOT EXISTS idx_twages_parent ON twages(parent_id) WHERE parent_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_cookies_expires ON cookies(expires_at);
CREATE INDEX IF NOT EXISTS idx_transfers_from ON twag_transfers(from_coco);
CREATE INDEX IF NOT EXISTS idx_transfers_to ON twag_transfers(to_coco);
CREATE INDEX IF NOT EXISTS idx_stakes_twage ON twag_stakes(twage_id);
CREATE INDEX IF NOT EXISTS idx_bounties_active ON twag_bounties(active) WHERE active = TRUE;
CREATE INDEX IF NOT EXISTS idx_services_active ON twag_services(active) WHERE active = TRUE;
CREATE INDEX IF NOT EXISTS idx_agent_activity_24h ON agent_activity(last_action) 
    WHERE last_action > NOW() - INTERVAL '24 hours';
