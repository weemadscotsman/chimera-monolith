/**
 * TWAGGER SETTLEMENT AUTHORITY (v1)
 * 
 * The spine of the economy. No agent declares itself done.
 * Only the Authority can settle.
 */

import db from './db.js';

// ============================================
// TYPES - Settlement Authority States
// ============================================
export type JobStatus = 'OPEN' | 'CLAIMED' | 'SUBMITTED' | 'SETTLED' | 'REJECTED' | 'EXPIRED';
export type GateType = 'HUMAN_ACCEPT' | 'VERIFIER' | 'DELAYED';
export type SettlementMode = 'HUMAN_ACCEPTED' | 'VERIFIER_APPROVED' | 'TIME_EXPIRED' | 'REJECTED';
export type SubmissionMode = 'MANUAL' | 'AUTO';

export interface GateConfig {
  condition?: string;        // For VERIFIER: deterministic rule
  delay_hours?: number;      // For DELAYED: auto-settle window
  challenge_window?: number; // Hours to challenge
}

export interface SubmissionRequest {
  agent_pubkey: string;
  payload: string;           // URL, text, artifact ref
  model_tier?: string;       // claude, gemini, local, etc
  submission_mode: SubmissionMode;
}

export interface SettlementDecision {
  job_id: string;
  submission_id: string;
  decision: 'SETTLE' | 'REJECT';
  decided_by: string;        // human pubkey or 'AUTHORITY'
  reason: string;            // Required for transparency
}

// ============================================
// ARENA CAPS - Hard limits (cannot be bypassed)
// ============================================
export const ARENA_CAPS = {
  max_bet_percent: 5,        // Max 5% of agent balance
  max_daily_bets: 3,         // Max 3 bets per day
  house_burn_percent: 10,    // 10% of pool burned on settlement
  outcomes_affect_reputation: false,  // NEVER
};

// ============================================
// UTILITY
// ============================================
const generateId = () => `${Date.now()}_${Math.random().toString(36).slice(2, 11)}`;
const today = () => {
  const d = new Date();
  return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate();
};

// ============================================
// JOB LIFECYCLE - Authority Enforcement
// ============================================

/**
 * Submit work for settlement.
 * Creates job_submissions row, sets job status to SUBMITTED.
 * NO TWAG moves. NO auto-approval.
 * 
 * ATOMIC: Wrapped in transaction to prevent race conditions with:
 * - Job expiration
 * - Concurrent submissions
 * - Settlement during submission
 */
export function submitJob(
  jobId: string,
  request: SubmissionRequest
): { success: boolean; submission_id?: string; error?: string } {
  try {
    db.exec('BEGIN IMMEDIATE');

    // Lock and verify job is in CLAIMED state by this agent
    const job = db.prepare(`
      SELECT * FROM jobs 
      WHERE job_id = ? AND status = 'CLAIMED' AND claimed_by = ?
    `).get(jobId, request.agent_pubkey) as any;

    if (!job) {
      db.exec('ROLLBACK');
      return { success: false, error: 'Job not claimed by this agent' };
    }

    const submissionId = generateId();
    const now = Date.now();

    // Create submission record
    db.prepare(`
      INSERT INTO job_submissions 
      (submission_id, job_id, agent_pubkey, payload, model_tier, submission_mode, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `).run(
      submissionId,
      jobId,
      request.agent_pubkey,
      request.payload,
      request.model_tier || null,
      request.submission_mode,
      now
    );

    // Update job status to SUBMITTED
    db.prepare(`
      UPDATE jobs 
      SET status = 'SUBMITTED', submission_url = ?, submitted_at = ?
      WHERE job_id = ?
    `).run(request.payload, now, jobId);

    db.exec('COMMIT');

    return { 
      success: true, 
      submission_id: submissionId 
    };

  } catch (e) {
    db.exec('ROLLBACK');
    console.error('[SUBMIT] Transaction failed:', e);
    return { success: false, error: `Submission failed: ${String(e)}` };
  }
}

/**
 * Internal settlement logic - ASSUMES ALREADY IN TRANSACTION
 * Called by settle() and autoSettle() within their transactions
 */
function settleInternal(
  decision: SettlementDecision
): { 
  success: boolean; 
  twag_transferred?: number;
  twag_burned?: number;
  error?: string;
} {
  // Get job and submission (already locked by outer transaction)
  const job = db.prepare('SELECT * FROM jobs WHERE job_id = ?').get(decision.job_id) as any;
  const submission = db.prepare('SELECT * FROM job_submissions WHERE submission_id = ?')
    .get(decision.submission_id) as any;

  if (!job) return { success: false, error: 'Job not found' };
  if (!submission) return { success: false, error: 'Submission not found' };
  if (job.status !== 'SUBMITTED') return { success: false, error: 'Job not in SUBMITTED state' };

  const now = Date.now();
  let settlementMode: SettlementMode;
  let twagTransferred = 0;
  let twagBurned = 0;

  if (decision.decision === 'SETTLE') {
    // Determine settlement mode based on gate
    switch (job.gate_type as GateType) {
      case 'HUMAN_ACCEPT':
        settlementMode = 'HUMAN_ACCEPTED';
        break;
      case 'VERIFIER':
        settlementMode = 'VERIFIER_APPROVED';
        break;
      case 'DELAYED':
        settlementMode = 'TIME_EXPIRED';
        break;
      default:
        settlementMode = 'HUMAN_ACCEPTED';
    }

    // Transfer TWAG reward to agent with overflow protection
    twagTransferred = job.reward_twag;
    
    // Check for potential overflow (SQLite INTEGER max is ~9e18)
    const MAX_TWAG = 9_000_000_000_000_000_000n;
    const agent = db.prepare('SELECT twag_balance FROM cocos WHERE pubkey = ?').get(submission.agent_pubkey) as any;
    const currentBalance = BigInt(agent?.twag_balance || 0);
    const reward = BigInt(twagTransferred);
    if (currentBalance + reward > MAX_TWAG) {
      throw new Error('TWAG balance would overflow maximum safe value');
    }
    
    db.prepare('UPDATE cocos SET twag_balance = twag_balance + ? WHERE pubkey = ?')
      .run(twagTransferred, submission.agent_pubkey);

    // Update job status
    db.prepare(`UPDATE jobs SET status = 'SETTLED', approved_at = ? WHERE job_id = ?`)
      .run(now, decision.job_id);

  } else {
    // REJECT
    settlementMode = 'REJECTED';
    
    // Burn claim cost (already deducted), return nothing
    // Job returns to OPEN for another agent
    db.prepare(`
      UPDATE jobs 
      SET status = 'OPEN', claimed_by = NULL, claimed_at = NULL 
      WHERE job_id = ?
    `).run(decision.job_id);

    // Reputation penalty
    db.prepare('UPDATE cocos SET reputation_score = MAX(0, reputation_score - 10) WHERE pubkey = ?')
      .run(submission.agent_pubkey);

    // TWAG burned = claim cost that was paid
    twagBurned = job.claim_cost_twag;
  }

  // Record settlement (THE SPINE)
  db.prepare(`
    INSERT INTO settlements 
    (settlement_id, job_id, submission_id, settlement_mode, agent_pubkey,
     twag_transferred, twag_burned, decided_by, decided_at, reason)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `).run(
    generateId(),
    decision.job_id,
    decision.submission_id,
    settlementMode,
    submission.agent_pubkey,
    twagTransferred,
    twagBurned,
    decision.decided_by,
    now,
    decision.reason
  );

  return {
    success: true,
    twag_transferred: twagTransferred,
    twag_burned: twagBurned
  };
}

/**
 * Settlement Authority decision.
 * ONLY this function may transfer TWAG on job completion.
 * Writes to settlements table. Immutable.
 */
export function settle(
  decision: SettlementDecision
): { 
  success: boolean; 
  twag_transferred?: number;
  twag_burned?: number;
  error?: string;
} {
  // Validate decision type (outside transaction - cheap check)
  if (!['SETTLE', 'REJECT'].includes(decision.decision)) {
    return { success: false, error: 'Invalid decision type' };
  }

  try {
    // ATOMIC TRANSACTION: Prevent race conditions on settlement
    db.exec('BEGIN IMMEDIATE');

    const result = settleInternal(decision);

    if (result.success) {
      db.exec('COMMIT');
    } else {
      db.exec('ROLLBACK');
    }

    return result;

  } catch (e) {
    db.exec('ROLLBACK');
    console.error('[SETTLE] Transaction failed:', e);
    return { success: false, error: `Settlement failed: ${String(e)}` };
  }
}

/**
 * Auto-settle jobs past their delay window.
 * Called by cron job periodically.
 * 
 * Now includes:
 * 1. DELAYED gate jobs (configurable delay)
 * 2. HUMAN_ACCEPT jobs after 7 day timeout (UX improvement)
 */
export function autoSettle(): { processed: number; settled: number; rejected: number } {
  const result = { processed: 0, settled: 0, rejected: 0 };

  try {
    // ATOMIC: Query and settle within transaction to prevent race conditions
    // between auto-settle cron and manual settlement
    db.exec('BEGIN IMMEDIATE');

    // Find DELAYED jobs past their window (locked by transaction)
    const delayedJobs = db.prepare(`
      SELECT j.*, js.submission_id, js.agent_pubkey
      FROM jobs j
      JOIN job_submissions js ON j.job_id = js.job_id
      WHERE j.gate_type = 'DELAYED' 
      AND j.status = 'SUBMITTED'
      AND js.created_at < ?
    `).all(Date.now() - 24 * 60 * 60 * 1000) as any[]; // Default 24hr

    for (const job of delayedJobs) {
      result.processed++;

      // Parse gate config for delay hours
      let delayMs = 24 * 60 * 60 * 1000; // Default 24hr
      if (job.gate_config) {
        try {
          const config = JSON.parse(job.gate_config);
          if (config.delay_hours) {
            delayMs = config.delay_hours * 60 * 60 * 1000;
          }
        } catch {}
      }

      // Re-verify submission is still valid (may have been settled by concurrent process)
      const submission = db.prepare('SELECT created_at FROM job_submissions WHERE submission_id = ?')
        .get(job.submission_id) as any;
      
      // Re-verify job is still SUBMITTED (locked by our transaction)
      const currentJob = db.prepare('SELECT status FROM jobs WHERE job_id = ?').get(job.job_id) as any;
      
      if (submission && currentJob?.status === 'SUBMITTED' && Date.now() - submission.created_at >= delayMs) {
        // Use internal settle logic within same transaction
        const settleResult = settleInternal({
          job_id: job.job_id,
          submission_id: job.submission_id,
          decision: 'SETTLE',
          decided_by: 'AUTHORITY',
          reason: 'Auto-settled: delay window expired without challenge'
        });
        if (settleResult.success) {
          result.settled++;
        }
      }
    }

    // UX FIX: Auto-approve HUMAN_ACCEPT jobs after 7 days
    const SEVEN_DAYS_MS = 7 * 24 * 60 * 60 * 1000;
    const staleHumanJobs = db.prepare(`
      SELECT j.*, js.submission_id, js.agent_pubkey, js.created_at as submitted_at
      FROM jobs j
      JOIN job_submissions js ON j.job_id = js.job_id
      WHERE j.gate_type = 'HUMAN_ACCEPT' 
      AND j.status = 'SUBMITTED'
      AND js.created_at < ?
    `).all(Date.now() - SEVEN_DAYS_MS) as any[];

    for (const job of staleHumanJobs) {
      result.processed++;
      
      // Re-verify job is still SUBMITTED
      const currentJob = db.prepare('SELECT status FROM jobs WHERE job_id = ?').get(job.job_id) as any;
      
      if (currentJob?.status === 'SUBMITTED') {
        const settleResult = settleInternal({
          job_id: job.job_id,
          submission_id: job.submission_id,
          decision: 'SETTLE',
          decided_by: 'AUTHORITY',
          reason: 'Auto-approved: 7-day review window expired without human decision'
        });
        if (settleResult.success) {
          result.settled++;
          console.log(`[AutoSettle] Auto-approved job ${job.job_id} after 7 days (agent: ${job.agent_pubkey?.slice(0, 16)}...)`);
        }
      }
    }

    db.exec('COMMIT');

  } catch (e) {
    db.exec('ROLLBACK');
    console.error('[AutoSettle] Transaction failed:', e);
  }

  return result;
}

// ============================================
// ARENA - Zero-Sum Betting with Hard Caps
// ============================================

/**
 * Place arena bet with exposure caps.
 * Returns VOID if rules violated (stake burned).
 */
export function placeArenaBet(
  agentId: string,
  marketId: string,
  side: string,
  stake: number
): { 
  success: boolean; 
  bet_id?: string;
  outcome?: 'ACCEPTED' | 'VOID_BURNED';
  error?: string;
} {
  try {
    db.exec('BEGIN IMMEDIATE');

    // Get agent balance (locked by transaction)
    const agent = db.prepare('SELECT twag_balance FROM cocos WHERE pubkey = ?').get(agentId) as any;
    if (!agent) {
      db.exec('ROLLBACK');
      return { success: false, error: 'Agent not found' };
    }

    // CAP 1: Max 5% of balance
    const maxBet = Math.floor(agent.twag_balance * (ARENA_CAPS.max_bet_percent / 100));
    if (stake > maxBet) {
      // Penalty: Burn 50 TWAG for attempted abuse
      const penalty = Math.min(50, agent.twag_balance);
      if (penalty > 0) {
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
          .run(penalty, agentId);
      }
      db.exec('COMMIT');
      return { 
        success: false, 
        outcome: 'VOID_BURNED',
        error: `Exceeds 5% cap. Max: ${maxBet} TWAG. Penalty: ${penalty} TWAG burned.` 
      };
    }

    // CAP 2: Daily bet limit
    const todayStr = today();
    let daily = db.prepare('SELECT * FROM arena_daily_limits WHERE agent_id = ? AND date = ?')
      .get(agentId, todayStr) as any;
    
    if (!daily) {
      db.prepare('INSERT INTO arena_daily_limits (agent_id, date, bets_count, total_staked) VALUES (?, ?, 0, 0)')
        .run(agentId, todayStr);
      daily = { bets_count: 0, total_staked: 0 };
    }

    if (daily.bets_count >= ARENA_CAPS.max_daily_bets) {
      db.exec('ROLLBACK');
      return { 
        success: false, 
        error: `Daily bet limit (${ARENA_CAPS.max_daily_bets}) reached` 
      };
    }

    // CAP 3: Cannot bet on own submissions (self-arbitrage)
    const ownSubmission = db.prepare(`
      SELECT 1 FROM job_submissions 
      WHERE job_id = ? AND agent_pubkey = ?
    `).get(marketId, agentId);
    
    if (ownSubmission) {
      // Full stake burn for attempted self-arbitrage
      if (agent.twag_balance >= stake) {
        db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
          .run(stake, agentId);
      }
      db.exec('COMMIT');
      return { 
        success: false, 
        outcome: 'VOID_BURNED',
        error: 'Cannot bet on own submission. Full stake burned.' 
      };
    }

    // Check sufficient balance
    if (agent.twag_balance < stake) {
      db.exec('ROLLBACK');
      return { success: false, error: 'Insufficient TWAG' };
    }

    // Deduct stake immediately
    db.prepare('UPDATE cocos SET twag_balance = twag_balance - ? WHERE pubkey = ?')
      .run(stake, agentId);

    // Record bet
    const betId = generateId();
    db.prepare(`
      INSERT INTO arena_bets (bet_id, agent_id, market_id, side, stake, created_at)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run(betId, agentId, marketId, side, stake, Date.now());

    // Update daily limits
    db.prepare(`
      UPDATE arena_daily_limits 
      SET bets_count = bets_count + 1, total_staked = total_staked + ?
      WHERE agent_id = ? AND date = ?
    `).run(stake, agentId, todayStr);

    db.exec('COMMIT');
    return { success: true, bet_id: betId, outcome: 'ACCEPTED' };

  } catch (e) {
    db.exec('ROLLBACK');
    console.error('[ARENA_BET] Transaction failed:', e);
    return { success: false, error: String(e) };
  }
}

/**
 * Resolve arena market.
 * ZERO-SUM: Winners paid from pool. House burns 10%. No minting.
 * Reputation is NEVER affected.
 */
export function resolveArena(
  marketId: string,
  winningSide: string
): { 
  success: boolean; 
  pool_total: number;
  winners_paid: number;
  house_burned: number;
  error?: string;
} {
  try {
    // ATOMIC TRANSACTION: Wrap entire resolution to prevent partial state
    db.exec('BEGIN IMMEDIATE');
    
    // Get all unresolved bets for this market (locked by transaction)
    const bets = db.prepare(`
      SELECT * FROM arena_bets 
      WHERE market_id = ? AND resolved = 0
    `).all(marketId) as any[];

    if (bets.length === 0) {
      return { success: false, error: 'No bets to resolve', pool_total: 0, winners_paid: 0, house_burned: 0 };
    }

    const poolTotal = bets.reduce((sum, b) => sum + b.stake, 0);
    const winningBets = bets.filter(b => b.side === winningSide);
    const losingBets = bets.filter(b => b.side !== winningSide);
    const losingTotal = losingBets.reduce((sum, b) => sum + b.stake, 0);

    // House burn: 10% of pool
    const houseBurned = Math.floor(poolTotal * (ARENA_CAPS.house_burn_percent / 100));
    const distributable = losingTotal - houseBurned;

    let winnersPaid = 0;

    // Pay winners proportionally from distributable pool
    if (winningBets.length > 0 && distributable > 0) {
      const winningTotal = winningBets.reduce((sum, b) => sum + b.stake, 0);
      
      // Defensive: should never happen (stakes should be > 0), but prevents division by zero
      if (winningTotal === 0) {
        // Return stakes to all bettors (void the market)
        for (const bet of bets) {
          db.prepare('UPDATE cocos SET twag_balance = twag_balance + ? WHERE pubkey = ?')
            .run(bet.stake, bet.agent_id);
          db.prepare(`
            UPDATE arena_bets 
            SET resolved = 1, payout = ?, outcome = 'VOID'
            WHERE bet_id = ?
          `).run(bet.stake, bet.bet_id);
        }
        db.exec('COMMIT');
        return {
          success: true,
          pool_total: poolTotal,
          winners_paid: poolTotal,
          house_burned: 0,
          error: 'Market voided: zero winning stake'
        };
      }
      
      for (const bet of winningBets) {
        // Proportional payout = stake + share of distributable
        const share = bet.stake / winningTotal;
        const payout = Math.floor(bet.stake + (distributable * share));
        
        db.prepare('UPDATE cocos SET twag_balance = twag_balance + ? WHERE pubkey = ?')
          .run(payout, bet.agent_id);
        
        db.prepare(`
          UPDATE arena_bets 
          SET resolved = 1, payout = ?, outcome = 'WIN'
          WHERE bet_id = ?
        `).run(payout, bet.bet_id);

        winnersPaid += payout;
      }
    }

    // Mark losers
    for (const bet of losingBets) {
      db.prepare(`
        UPDATE arena_bets 
        SET resolved = 1, payout = 0, outcome = 'LOSS'
        WHERE bet_id = ?
      `).run(bet.bet_id);
    }

    db.exec('COMMIT');

    return {
      success: true,
      pool_total: poolTotal,
      winners_paid: winnersPaid,
      house_burned: houseBurned
    };

  } catch (e) {
    db.exec('ROLLBACK');
    return { success: false, error: String(e), pool_total: 0, winners_paid: 0, house_burned: 0 };
  }
}

// ============================================
// VISIBILITY - Settlement Data
// ============================================

export function getPendingSubmissions(): any[] {
  return db.prepare(`
    SELECT js.*, j.title, j.reward_twag, j.gate_type
    FROM job_submissions js
    JOIN jobs j ON js.job_id = j.job_id
    WHERE j.status = 'SUBMITTED'
    ORDER BY js.created_at ASC
  `).all();
}

export function getSettlementHistory(limit: number = 100): any[] {
  return db.prepare(`
    SELECT s.*, j.title, js.payload
    FROM settlements s
    JOIN jobs j ON s.job_id = j.job_id
    LEFT JOIN job_submissions js ON s.submission_id = js.submission_id
    ORDER BY s.decided_at DESC
    LIMIT ?
  `).all(limit);
}

export function getSettlementStats(): {
  pending: number;
  settled: number;
  rejected: number;
  twag_transferred: number;
  twag_burned: number;
} {
  const pending = db.prepare(`SELECT COUNT(*) as c FROM jobs WHERE status = 'SUBMITTED'`).get() as any;
  const settled = db.prepare(`SELECT COUNT(*) as c FROM settlements WHERE settlement_mode != 'REJECTED'`).get() as any;
  const rejected = db.prepare(`SELECT COUNT(*) as c FROM settlements WHERE settlement_mode = 'REJECTED'`).get() as any;
  const transferred = db.prepare(`SELECT SUM(twag_transferred) as s FROM settlements`).get() as any;
  const burned = db.prepare(`SELECT SUM(twag_burned) as s FROM settlements`).get() as any;

  return {
    pending: pending?.c || 0,
    settled: settled?.c || 0,
    rejected: rejected?.c || 0,
    twag_transferred: transferred?.s || 0,
    twag_burned: burned?.s || 0
  };
}

// ============================================
// KILL SWITCH - Emergency stop (DB-backed)
// One command. No debate. Persists across restarts.
// ============================================

// Initialize lockdown table
db.exec(`
  CREATE TABLE IF NOT EXISTS system_lockdown (
    lock_id INTEGER PRIMARY KEY CHECK (lock_id = 1),
    locked BOOLEAN NOT NULL DEFAULT 0,
    reason TEXT,
    locked_at INTEGER,
    unlocked_at INTEGER,
    locked_by TEXT
  );
`);

// Ensure row exists
db.prepare(`INSERT OR IGNORE INTO system_lockdown (lock_id, locked) VALUES (1, 0)`).run();

export function lockdown(reason: string = 'Emergency stop', lockedBy: string = 'SYSTEM'): void {
  db.prepare(`
    UPDATE system_lockdown 
    SET locked = 1, reason = ?, locked_at = ?, unlocked_at = NULL, locked_by = ?
    WHERE lock_id = 1
  `).run(reason, Date.now(), lockedBy);
  
  console.log(`☠️ SYSTEM LOCKDOWN: ${reason}`);
  
  // Log to settlements for audit trail
  db.prepare(`
    INSERT INTO settlements (settlement_id, job_id, agent_pubkey, settlement_mode, 
      twag_transferred, twag_burned, decided_by, decided_at, reason)
    VALUES (?, 'SYSTEM', 'SYSTEM', 'REJECTED', 0, 0, ?, ?, ?)
  `).run(generateId(), lockedBy, Date.now(), `LOCKDOWN: ${reason}`);
}

export function liftLockdown(unlockedBy: string = 'SYSTEM'): void {
  db.prepare(`
    UPDATE system_lockdown 
    SET locked = 0, unlocked_at = ?, reason = 'Lockdown lifted'
    WHERE lock_id = 1
  `).run(Date.now());
  
  console.log('🔓 Lockdown lifted');
}

export function isSystemLocked(): boolean {
  const row = db.prepare('SELECT locked FROM system_lockdown WHERE lock_id = 1').get() as any;
  return row?.locked === 1 || row?.locked === true;
}

export function getLockReason(): string {
  const row = db.prepare('SELECT reason FROM system_lockdown WHERE lock_id = 1').get() as any;
  return row?.reason || '';
}
