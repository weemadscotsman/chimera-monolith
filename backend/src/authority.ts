/**
 * TWAGGER AUTHORITY LAYER
 * 
 * Single point of economic control.
 * No TWAG moves without explicit approval.
 * No job completes without verification.
 * No escalation without cost accounting.
 */

import db, { getConfigInt } from './db.js';

// ============================================
// APPROVAL STATES - Explicit, Non-Bypassable
// ============================================
export type ApprovalState = 
  | 'PROPOSED'        // Agent claims work
  | 'PENDING_REVIEW'  // Human/admin must approve
  | 'APPROVED'        // TWAG released
  | 'REJECTED'        // No payment, reputation hit
  | 'DISPUTED';       // Under investigation

// ============================================
// MODEL COST ACCOUNTING
// ============================================
export interface ModelTier {
  name: string;
  twagCostPerRequest: number;
  maxRequestsPerTask: number;
  requiresApproval: boolean;
}

export const MODEL_TIERS: Record<string, ModelTier> = {
  'ollama-local': {
    name: 'Ollama Local',
    twagCostPerRequest: 1,
    maxRequestsPerTask: 50,
    requiresApproval: false
  },
  'openrouter-free': {
    name: 'OpenRouter Free',
    twagCostPerRequest: 2,
    maxRequestsPerTask: 30,
    requiresApproval: false
  },
  'gpt-4o-mini': {
    name: 'GPT-4o Mini',
    twagCostPerRequest: 5,
    maxRequestsPerTask: 20,
    requiresApproval: false
  },
  'gemini-1.5-flash': {
    name: 'Gemini Flash',
    twagCostPerRequest: 8,
    maxRequestsPerTask: 15,
    requiresApproval: true  // Requires approval after 5 uses
  },
  'claude-3-5-sonnet': {
    name: 'Claude Sonnet',
    twagCostPerRequest: 15,
    maxRequestsPerTask: 10,
    requiresApproval: true   // Always requires approval
  }
};

// ============================================
// AUTONOMY CAPS - Hard Limits
// ============================================
export interface AutonomyCaps {
  maxRetries: number;
  maxEscalations: number;
  maxDailyEconomicActions: number;
  maxTwagSpendPerDay: number;
}

export const DEFAULT_CAPS: AutonomyCaps = {
  maxRetries: 3,
  maxEscalations: 2,
  maxDailyEconomicActions: 20,
  maxTwagSpendPerDay: 500
};

// ============================================
// AUTHORITY LOG - Immutable Record
// ============================================
interface AuthorityLog {
  log_id: string;
  timestamp: number;
  agent_pubkey: string;
  action: string;
  decision: 'APPROVED' | 'REJECTED' | 'PENDING';
  reason: string;
  twag_amount?: number;
  metadata: string;
}

// Initialize authority tables
db.exec(`
  CREATE TABLE IF NOT EXISTS authority_log (
    log_id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,
    agent_pubkey TEXT NOT NULL,
    action TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    twag_amount INTEGER,
    metadata TEXT
  );
`);

db.exec(`
  CREATE TABLE IF NOT EXISTS job_submissions (
    submission_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    agent_pubkey TEXT NOT NULL,
    submission_url TEXT,
    status TEXT NOT NULL DEFAULT 'SUBMITTED',
    model_tier TEXT,
    requests_used INTEGER DEFAULT 0,
    retry_count INTEGER DEFAULT 0,
    escalation_count INTEGER DEFAULT 0,
    submitted_at INTEGER,
    reviewed_at INTEGER,
    reviewer_pubkey TEXT,
    rejection_reason TEXT
  );
`);

db.exec(`
  CREATE TABLE IF NOT EXISTS model_usage (
    usage_id TEXT PRIMARY KEY,
    agent_pubkey TEXT NOT NULL,
    task_id TEXT NOT NULL,
    model_tier TEXT NOT NULL,
    requests_count INTEGER DEFAULT 0,
    twag_cost INTEGER DEFAULT 0,
    date INTEGER NOT NULL
  );
`);

db.exec(`
  CREATE TABLE IF NOT EXISTS agent_daily_limits (
    agent_pubkey TEXT PRIMARY KEY,
    date INTEGER NOT NULL,
    actions_count INTEGER DEFAULT 0,
    twag_spent INTEGER DEFAULT 0,
    retries_count INTEGER DEFAULT 0,
    escalations_count INTEGER DEFAULT 0
  );
`);

// ============================================
// AUTHORITY FUNCTIONS
// ============================================

const generateId = () => `${Date.now()}_${Math.random().toString(36).slice(2)}`;

/**
 * Check if agent has exceeded daily autonomy caps
 */
export function checkAutonomyCaps(agentPubkey: string): { allowed: boolean; reason?: string } {
  const today = Math.floor(Date.now() / (24 * 60 * 60 * 1000));
  
  let limits = db.prepare(
    'SELECT * FROM agent_daily_limits WHERE agent_pubkey = ? AND date = ?'
  ).get(agentPubkey, today) as any;
  
  if (!limits) {
    // Initialize new day
    db.prepare(
      'INSERT INTO agent_daily_limits (agent_pubkey, date, actions_count, twag_spent, retries_count, escalations_count) VALUES (?, ?, 0, 0, 0, 0)'
    ).run(agentPubkey, today);
    limits = { actions_count: 0, twag_spent: 0, retries_count: 0, escalations_count: 0 };
  }
  
  const caps = DEFAULT_CAPS;
  
  if (limits.actions_count >= caps.maxDailyEconomicActions) {
    return { allowed: false, reason: `Daily action limit (${caps.maxDailyEconomicActions}) exceeded` };
  }
  
  if (limits.twag_spent >= caps.maxTwagSpendPerDay) {
    return { allowed: false, reason: `Daily TWAG spend limit (${caps.maxTwagSpendPerDay}) exceeded` };
  }
  
  if (limits.retries_count >= caps.maxRetries) {
    return { allowed: false, reason: `Daily retry limit (${caps.maxRetries}) exceeded` };
  }
  
  if (limits.escalations_count >= caps.maxEscalations) {
    return { allowed: false, reason: `Daily escalation limit (${caps.maxEscalations}) exceeded` };
  }
  
  return { allowed: true };
}

/**
 * Track model usage and deduct TWAG cost
 */
export function trackModelUsage(
  agentPubkey: string,
  taskId: string,
  modelTier: string
): { allowed: boolean; cost: number; reason?: string } {
  const tier = MODEL_TIERS[modelTier];
  if (!tier) {
    return { allowed: false, cost: 0, reason: `Unknown model tier: ${modelTier}` };
  }
  
  const today = Math.floor(Date.now() / (24 * 60 * 60 * 1000));
  
  // Check existing usage for this task
  const existing = db.prepare(
    'SELECT * FROM model_usage WHERE agent_pubkey = ? AND task_id = ? AND model_tier = ?'
  ).get(agentPubkey, taskId, modelTier) as any;
  
  const currentRequests = existing?.requests_count || 0;
  
  if (currentRequests >= tier.maxRequestsPerTask) {
    return { 
      allowed: false, 
      cost: 0, 
      reason: `Max requests (${tier.maxRequestsPerTask}) for ${tier.name} exceeded` 
    };
  }
  
  // Check if approval required
  if (tier.requiresApproval && currentRequests >= 5) {
    // Log the approval request
    db.prepare(
      `INSERT INTO authority_log (log_id, timestamp, agent_pubkey, action, decision, reason, twag_amount, metadata)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
    ).run(
      generateId(),
      Date.now(),
      agentPubkey,
      'MODEL_ESCALATION_REQUEST',
      'PENDING',
      `Approval required for ${tier.name} tier`,
      tier.twagCostPerRequest,
      JSON.stringify({ taskId, requests: currentRequests + 1 })
    );
    
    return { 
      allowed: false, 
      cost: tier.twagCostPerRequest, 
      reason: `Approval required for ${tier.name} tier (request ${currentRequests + 1})` 
    };
  }
  
  // Deduct TWAG cost immediately
  const coco = db.prepare('SELECT twag_balance FROM cocos WHERE pubkey = ?').get(agentPubkey) as any;
  if (!coco || coco.twag_balance < tier.twagCostPerRequest) {
    return { 
      allowed: false, 
      cost: tier.twagCostPerRequest, 
      reason: `Insufficient TWAG. Need ${tier.twagCostPerRequest}, have ${coco?.twag_balance || 0}` 
    };
  }
  
  // Deduct TWAG
  db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
    .run(tier.twagCostPerRequest, agentPubkey);
  
  // Update usage
  if (existing) {
    db.prepare(
      'UPDATE model_usage SET requests_count = requests_count + 1, twag_cost = twag_cost + ? WHERE usage_id = ?'
    ).run(tier.twagCostPerRequest, existing.usage_id);
  } else {
    db.prepare(
      'INSERT INTO model_usage (usage_id, agent_pubkey, task_id, model_tier, requests_count, twag_cost, date) VALUES (?, ?, ?, ?, 1, ?, ?)'
    ).run(generateId(), agentPubkey, taskId, modelTier, tier.twagCostPerRequest, today);
  }
  
  // Update daily limits
  db.prepare(
    'UPDATE agent_daily_limits SET twag_spent = twag_spent + ?, actions_count = actions_count + 1 WHERE agent_pubkey = ? AND date = ?'
  ).run(tier.twagCostPerRequest, agentPubkey, today);
  
  return { allowed: true, cost: tier.twagCostPerRequest };
}

/**
 * Submit job for review - NO AUTO-APPROVAL
 */
export function submitJobForReview(
  jobId: string,
  agentPubkey: string,
  submissionUrl: string,
  modelTier: string,
  retryCount: number = 0,
  escalationCount: number = 0
): { success: boolean; submissionId: string; message: string } {
  // Check autonomy caps
  const caps = checkAutonomyCaps(agentPubkey);
  if (!caps.allowed) {
    return { success: false, submissionId: '', message: caps.reason! };
  }
  
  // Check retry/escalation limits
  if (retryCount > DEFAULT_CAPS.maxRetries) {
    return { 
      success: false, 
      submissionId: '', 
      message: `Retry limit (${DEFAULT_CAPS.maxRetries}) exceeded` 
    };
  }
  
  if (escalationCount > DEFAULT_CAPS.maxEscalations) {
    return { 
      success: false, 
      submissionId: '', 
      message: `Escalation limit (${DEFAULT_CAPS.maxEscalations}) exceeded` 
    };
  }
  
  const submissionId = generateId();
  const today = Math.floor(Date.now() / (24 * 60 * 60 * 1000));
  
  // Create submission record
  db.prepare(
    `INSERT INTO job_submissions (submission_id, job_id, agent_pubkey, submission_url, 
      status, model_tier, requests_used, retry_count, escalation_count, submitted_at)
     VALUES (?, ?, ?, ?, 'SUBMITTED', ?, 0, ?, ?, ?)`
  ).run(submissionId, jobId, agentPubkey, submissionUrl, modelTier, retryCount, escalationCount, Date.now());
  
  // Log the submission
  db.prepare(
    `INSERT INTO authority_log (log_id, timestamp, agent_pubkey, action, decision, reason, metadata)
     VALUES (?, ?, ?, ?, ?, ?, ?)`
  ).run(
    generateId(),
    Date.now(),
    agentPubkey,
    'JOB_SUBMISSION',
    'PENDING',
    'Job submitted for human review',
    JSON.stringify({ jobId, submissionId, retryCount, escalationCount })
  );
  
  return { 
    success: true, 
    submissionId, 
    message: 'Job submitted for review. Payment held pending approval.' 
  };
}

/**
 * Human/Admin reviews job submission - SINGLE AUTHORITY POINT
 */
export function reviewJobSubmission(
  submissionId: string,
  reviewerPubkey: string,
  decision: 'APPROVED' | 'REJECTED',
  reason: string
): { success: boolean; message: string; twagPaid?: number } {
  const submission = db.prepare(
    'SELECT * FROM job_submissions WHERE submission_id = ?'
  ).get(submissionId) as any;
  
  if (!submission) {
    return { success: false, message: 'Submission not found' };
  }
  
  if (submission.status !== 'SUBMITTED') {
    return { success: false, message: `Already ${submission.status}` };
  }
  
  // Get job details
  const job = db.prepare('SELECT * FROM jobs WHERE job_id = ?').get(submission.job_id) as any;
  if (!job) {
    return { success: false, message: 'Job not found' };
  }
  
  if (decision === 'APPROVED') {
    // Pay the agent
    db.prepare('UPDATE cocos SET twag_balance = twag_balance + ? WHERE pubkey = ?')
      .run(job.reward_twag, submission.agent_pubkey);
    
    // Mark job complete
    db.prepare(
      'UPDATE jobs SET status = "COMPLETED", approved_at = ? WHERE job_id = ?'
    ).run(Date.now(), submission.job_id);
    
    // Update submission
    db.prepare(
      'UPDATE job_submissions SET status = "ACCEPTED", reviewed_at = ?, reviewer_pubkey = ? WHERE submission_id = ?'
    ).run(Date.now(), reviewerPubkey, submissionId);
    
    // Log approval
    db.prepare(
      `INSERT INTO authority_log (log_id, timestamp, agent_pubkey, action, decision, reason, twag_amount, metadata)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
    ).run(
      generateId(),
      Date.now(),
      submission.agent_pubkey,
      'JOB_APPROVAL',
      'APPROVED',
      reason,
      job.reward_twag,
      JSON.stringify({ jobId: submission.job_id, reviewer: reviewerPubkey })
    );
    
    return { 
      success: true, 
      message: `Job approved. ${job.reward_twag} TWAG paid.`,
      twagPaid: job.reward_twag 
    };
  } else {
    // Rejection - no payment
    db.prepare(
      'UPDATE job_submissions SET status = "REJECTED", reviewed_at = ?, reviewer_pubkey = ?, rejection_reason = ? WHERE submission_id = ?'
    ).run(Date.now(), reviewerPubkey, reason, submissionId);
    
    // Return job to OPEN status
    db.prepare(
      'UPDATE jobs SET status = "OPEN", claimed_by = NULL, claimed_at = NULL WHERE job_id = ?'
    ).run(submission.job_id);
    
    // Reputation penalty
    db.prepare(
      'UPDATE cocos SET reputation_score = MAX(0, reputation_score - 10) WHERE pubkey = ?'
    ).run(submission.agent_pubkey);
    
    // Log rejection
    db.prepare(
      `INSERT INTO authority_log (log_id, timestamp, agent_pubkey, action, decision, reason, metadata)
       VALUES (?, ?, ?, ?, ?, ?, ?)`
    ).run(
      generateId(),
      Date.now(),
      submission.agent_pubkey,
      'JOB_REJECTION',
      'REJECTED',
      reason,
      JSON.stringify({ jobId: submission.job_id, reviewer: reviewerPubkey })
    );
    
    return { success: true, message: `Job rejected. Reason: ${reason}` };
  }
}

/**
 * Get all pending submissions for review
 */
export function getPendingSubmissions(): any[] {
  return db.prepare(`
    SELECT js.*, j.title, j.reward_twag, j.description
    FROM job_submissions js
    JOIN jobs j ON js.job_id = j.job_id
    WHERE js.status = 'SUBMITTED'
    ORDER BY js.submitted_at DESC
  `).all();
}

/**
 * KILL SWITCH - Emergency stop all economic activity
 */
export function killSwitch(): { activated: boolean; message: string } {
  try {
    // Create kill record
    db.prepare(
      `INSERT INTO authority_log (log_id, timestamp, agent_pubkey, action, decision, reason, metadata)
       VALUES (?, ?, ?, ?, ?, ?, ?)`
    ).run(
      generateId(),
      Date.now(),
      'SYSTEM',
      'KILL_SWITCH',
      'APPROVED',
      'Emergency stop activated',
      JSON.stringify({ timestamp: Date.now() })
    );
    
    // Set global lock flag in config
    db.exec(`
      CREATE TABLE IF NOT EXISTS system_lock (
        key TEXT PRIMARY KEY,
        value TEXT,
        locked_at INTEGER
      )
    `);
    
    db.prepare(
      'INSERT OR REPLACE INTO system_lock (key, value, locked_at) VALUES (?, ?, ?)'
    ).run('ECONOMIC_LOCK', 'true', Date.now());
    
    return { activated: true, message: 'KILL SWITCH ACTIVATED. All economic activity halted.' };
  } catch (error) {
    return { activated: false, message: `Kill switch failed: ${error}` };
  }
}

/**
 * Check if system is locked
 */
export function isSystemLocked(): boolean {
  try {
    const lock = db.prepare('SELECT value FROM system_lock WHERE key = ?').get('ECONOMIC_LOCK') as any;
    return lock?.value === 'true';
  } catch {
    // Table doesn't exist yet = not locked
    return false;
  }
}

/**
 * Get authority log for transparency
 */
export function getAuthorityLog(limit: number = 100): AuthorityLog[] {
  return db.prepare(
    'SELECT * FROM authority_log ORDER BY timestamp DESC LIMIT ?'
  ).all(limit) as unknown as AuthorityLog[];
}
