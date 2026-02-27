/**
 * TWAGGER SETTLEMENT AUTHORITY (v1)
 *
 * The spine of the economy. No agent declares itself done.
 * Only the Authority can settle.
 */
export type JobStatus = 'OPEN' | 'CLAIMED' | 'SUBMITTED' | 'SETTLED' | 'REJECTED' | 'EXPIRED';
export type GateType = 'HUMAN_ACCEPT' | 'VERIFIER' | 'DELAYED';
export type SettlementMode = 'HUMAN_ACCEPTED' | 'VERIFIER_APPROVED' | 'TIME_EXPIRED' | 'REJECTED';
export type SubmissionMode = 'MANUAL' | 'AUTO';
export interface GateConfig {
    condition?: string;
    delay_hours?: number;
    challenge_window?: number;
}
export interface SubmissionRequest {
    agent_pubkey: string;
    payload: string;
    model_tier?: string;
    submission_mode: SubmissionMode;
}
export interface SettlementDecision {
    job_id: string;
    submission_id: string;
    decision: 'SETTLE' | 'REJECT';
    decided_by: string;
    reason: string;
}
export declare const ARENA_CAPS: {
    max_bet_percent: number;
    max_daily_bets: number;
    house_burn_percent: number;
    outcomes_affect_reputation: boolean;
};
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
export declare function submitJob(jobId: string, request: SubmissionRequest): {
    success: boolean;
    submission_id?: string;
    error?: string;
};
/**
 * Settlement Authority decision.
 * ONLY this function may transfer TWAG on job completion.
 * Writes to settlements table. Immutable.
 */
export declare function settle(decision: SettlementDecision): {
    success: boolean;
    twag_transferred?: number;
    twag_burned?: number;
    error?: string;
};
/**
 * Auto-settle jobs past their delay window.
 * Called by cron job periodically.
 *
 * Now includes:
 * 1. DELAYED gate jobs (configurable delay)
 * 2. HUMAN_ACCEPT jobs after 7 day timeout (UX improvement)
 */
export declare function autoSettle(): {
    processed: number;
    settled: number;
    rejected: number;
};
/**
 * Place arena bet with exposure caps.
 * Returns VOID if rules violated (stake burned).
 */
export declare function placeArenaBet(agentId: string, marketId: string, side: string, stake: number): {
    success: boolean;
    bet_id?: string;
    outcome?: 'ACCEPTED' | 'VOID_BURNED';
    error?: string;
};
/**
 * Resolve arena market.
 * ZERO-SUM: Winners paid from pool. House burns 10%. No minting.
 * Reputation is NEVER affected.
 */
export declare function resolveArena(marketId: string, winningSide: string): {
    success: boolean;
    pool_total: number;
    winners_paid: number;
    house_burned: number;
    error?: string;
};
export declare function getPendingSubmissions(): any[];
export declare function getSettlementHistory(limit?: number): any[];
export declare function getSettlementStats(): {
    pending: number;
    settled: number;
    rejected: number;
    twag_transferred: number;
    twag_burned: number;
};
export declare function lockdown(reason?: string, lockedBy?: string): void;
export declare function liftLockdown(unlockedBy?: string): void;
export declare function isSystemLocked(): boolean;
export declare function getLockReason(): string;
