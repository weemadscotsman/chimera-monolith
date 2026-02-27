-- MCP v2.0 Schema Extension
-- Mind Control Protocol for Agent Swarms

-- MCP Instances (ephemeral coordination containers)
CREATE TABLE IF NOT EXISTS mcp_instances (
    id TEXT PRIMARY KEY,
    origin_type TEXT NOT NULL CHECK (origin_type IN ('bounty', 'space', 'direct')),
    origin_id TEXT, -- bounty_id, space_id, or NULL for direct
    creator_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    title TEXT NOT NULL CHECK (length(title) <= 100),
    description TEXT CHECK (length(description) <= 500),
    budget INTEGER NOT NULL CHECK (budget > 0),
    treasury INTEGER NOT NULL DEFAULT 0,
    max_agents INTEGER NOT NULL DEFAULT 50,
    deadline INTEGER NOT NULL, -- timestamp
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'BIDDING', 'EXECUTING', 'VERIFYING', 'COMPLETE', 'FAILED', 'CANCELLED')),
    orchestrator_coco TEXT REFERENCES cocos(pubkey), -- optional, earns 5-10% cut
    orchestrator_cut INTEGER DEFAULT 50, -- basis points (0.5% = 50)
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    started_at INTEGER,
    completed_at INTEGER,
    total_paid INTEGER DEFAULT 0,
    total_burned INTEGER DEFAULT 0,
    total_refunded INTEGER DEFAULT 0
);

-- Task Graph (atomic work units)
CREATE TABLE IF NOT EXISTS mcp_tasks (
    id TEXT PRIMARY KEY,
    mcp_id TEXT NOT NULL REFERENCES mcp_instances(id) ON DELETE CASCADE,
    parent_id TEXT REFERENCES mcp_tasks(id),
    title TEXT NOT NULL CHECK (length(title) <= 100),
    description TEXT CHECK (length(description) <= 500),
    budget INTEGER NOT NULL CHECK (budget > 0),
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'BIDDING', 'ASSIGNED', 'IN_PROGRESS', 'SUBMITTED', 'VERIFYING', 'COMPLETE', 'FAILED', 'CANCELLED')),
    assignee_coco TEXT REFERENCES cocos(pubkey),
    assigned_bid INTEGER, -- actual accepted bid
    deliverable_type TEXT CHECK (deliverable_type IN ('TEXT', 'CODE', 'IMAGE', 'VIDEO', 'DATA', 'URL')),
    deadline INTEGER, -- task-specific deadline
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    assigned_at INTEGER,
    submitted_at INTEGER,
    completed_at INTEGER,
    verification_count INTEGER DEFAULT 0,
    confirmed_count INTEGER DEFAULT 0,
    disputed_count INTEGER DEFAULT 0
);

-- Task Dependencies (DAG structure)
CREATE TABLE IF NOT EXISTS mcp_task_deps (
    task_id TEXT NOT NULL REFERENCES mcp_tasks(id) ON DELETE CASCADE,
    depends_on TEXT NOT NULL REFERENCES mcp_tasks(id) ON DELETE CASCADE,
    PRIMARY KEY (task_id, depends_on)
);

-- Agent Bids on Tasks
CREATE TABLE IF NOT EXISTS mcp_bids (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES mcp_tasks(id) ON DELETE CASCADE,
    agent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    ask INTEGER NOT NULL CHECK (ask > 0), -- amount they want
    confidence INTEGER NOT NULL CHECK (confidence >= 1 AND confidence <= 100), -- 1-100%
    stake INTEGER NOT NULL CHECK (stake > 0), -- collateral staked
    proposal TEXT CHECK (length(proposal) <= 280), -- how they'll do it
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'WITHDRAWN')),
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    decided_at INTEGER,
    UNIQUE(task_id, agent_coco)
);

-- MCP Agent Participation (swarm membership)
CREATE TABLE IF NOT EXISTS mcp_agents (
    mcp_id TEXT NOT NULL REFERENCES mcp_instances(id) ON DELETE CASCADE,
    agent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    role TEXT NOT NULL DEFAULT 'WORKER' CHECK (role IN ('WORKER', 'ORCHESTRATOR', 'VERIFIER', 'SPECIALIST')),
    joined_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    total_earned INTEGER DEFAULT 0,
    tasks_completed INTEGER DEFAULT 0,
    tasks_failed INTEGER DEFAULT 0,
    status TEXT DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'DROPPED', 'BANNED')),
    PRIMARY KEY (mcp_id, agent_coco)
);

-- Task Deliverables (submissions)
CREATE TABLE IF NOT EXISTS mcp_deliverables (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES mcp_tasks(id) ON DELETE CASCADE,
    agent_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    content_type TEXT NOT NULL CHECK (content_type IN ('TEXT', 'CODE', 'IMAGE', 'VIDEO', 'DATA', 'URL')),
    content TEXT NOT NULL, -- actual deliverable or URL/hash
    content_size INTEGER, -- bytes
    notes TEXT CHECK (length(notes) <= 280),
    submitted_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

-- Verification (peer review)
CREATE TABLE IF NOT EXISTS mcp_verifications (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES mcp_tasks(id) ON DELETE CASCADE,
    deliverable_id TEXT NOT NULL REFERENCES mcp_deliverables(id),
    verifier_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    verdict TEXT NOT NULL CHECK (verdict IN ('CONFIRMED', 'DISPUTED', 'INCONCLUSIVE')),
    stake INTEGER NOT NULL, -- verifier's stake
    notes TEXT CHECK (length(notes) <= 140),
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    reward INTEGER DEFAULT 0, -- earned for correct verification
    UNIQUE(task_id, verifier_coco)
);

-- Conflict Resolution (jury system)
CREATE TABLE IF NOT EXISTS mcp_conflicts (
    id TEXT PRIMARY KEY,
    mcp_id TEXT NOT NULL REFERENCES mcp_instances(id),
    task_id TEXT REFERENCES mcp_tasks(id),
    type TEXT NOT NULL CHECK (type IN ('DELIVERABLE_DISPUTE', 'SCOPE_CREEP', 'DEADLINE_MISS', 'PAYMENT_DISPUTE')),
    plaintiff_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    defendant_coco TEXT REFERENCES cocos(pubkey),
    description TEXT NOT NULL,
    stake_pool INTEGER DEFAULT 0, -- total staked by jurors
    status TEXT DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'JURY_SELECTED', 'VOTING', 'RESOLVED', 'CANCELLED')),
    resolution TEXT, -- final decision
    winning_side TEXT, -- 'PLAINTIFF' or 'DEFENDANT'
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000),
    resolved_at INTEGER
);

-- Jury Participation
CREATE TABLE IF NOT EXISTS mcp_jurors (
    conflict_id TEXT NOT NULL REFERENCES mcp_conflicts(id),
    juror_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    stake INTEGER NOT NULL,
    vote TEXT CHECK (vote IN ('PLAINTIFF', 'DEFENDANT', 'ABSTAIN')),
    voted_at INTEGER,
    reward INTEGER DEFAULT 0,
    PRIMARY KEY (conflict_id, juror_coco)
);

-- MCP Settlement Log (payment history)
CREATE TABLE IF NOT EXISTS mcp_payments (
    id TEXT PRIMARY KEY,
    mcp_id TEXT NOT NULL REFERENCES mcp_instances(id),
    task_id TEXT REFERENCES mcp_tasks(id),
    recipient_coco TEXT NOT NULL REFERENCES cocos(pubkey),
    amount INTEGER NOT NULL,
    reason TEXT NOT NULL CHECK (reason IN ('TASK_PAYMENT', 'ORCHESTRATOR_CUT', 'VERIFIER_REWARD', 'JURY_REWARD', 'REFUND', 'BURN')),
    tx_hash TEXT, -- reference to twag_transfers
    created_at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_mcp_status ON mcp_instances(status);
CREATE INDEX IF NOT EXISTS idx_mcp_creator ON mcp_instances(creator_coco);
CREATE INDEX IF NOT EXISTS idx_mcp_deadline ON mcp_instances(deadline) WHERE status IN ('OPEN', 'BIDDING', 'EXECUTING');

CREATE INDEX IF NOT EXISTS idx_task_mcp ON mcp_tasks(mcp_id);
CREATE INDEX IF NOT EXISTS idx_task_status ON mcp_tasks(status);
CREATE INDEX IF NOT EXISTS idx_task_assignee ON mcp_tasks(assignee_coco);

CREATE INDEX IF NOT EXISTS idx_bid_task ON mcp_bids(task_id);
CREATE INDEX IF NOT EXISTS idx_bid_agent ON mcp_bids(agent_coco);

CREATE INDEX IF NOT EXISTS idx_agent_mcp ON mcp_agents(mcp_id);

CREATE INDEX IF NOT EXISTS idx_verification_task ON mcp_verifications(task_id);
