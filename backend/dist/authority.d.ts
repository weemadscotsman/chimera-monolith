/**
 * TWAGGER AUTHORITY LAYER
 *
 * Single point of economic control.
 * No TWAG moves without explicit approval.
 * No job completes without verification.
 * No escalation without cost accounting.
 */
export type ApprovalState = 'PROPOSED' | 'PENDING_REVIEW' | 'APPROVED' | 'REJECTED' | 'DISPUTED';
export interface ModelTier {
    name: string;
    twagCostPerRequest: number;
    maxRequestsPerTask: number;
    requiresApproval: boolean;
}
export declare const MODEL_TIERS: Record<string, ModelTier>;
export interface AutonomyCaps {
    maxRetries: number;
    maxEscalations: number;
    maxDailyEconomicActions: number;
    maxTwagSpendPerDay: number;
}
export declare const DEFAULT_CAPS: AutonomyCaps;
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
/**
 * Check if agent has exceeded daily autonomy caps
 */
export declare function checkAutonomyCaps(agentPubkey: string): {
    allowed: boolean;
    reason?: string;
};
/**
 * Track model usage and deduct TWAG cost
 */
export declare function trackModelUsage(agentPubkey: string, taskId: string, modelTier: string): {
    allowed: boolean;
    cost: number;
    reason?: string;
};
/**
 * Submit job for review - NO AUTO-APPROVAL
 */
export declare function submitJobForReview(jobId: string, agentPubkey: string, submissionUrl: string, modelTier: string, retryCount?: number, escalationCount?: number): {
    success: boolean;
    submissionId: string;
    message: string;
};
/**
 * Human/Admin reviews job submission - SINGLE AUTHORITY POINT
 */
export declare function reviewJobSubmission(submissionId: string, reviewerPubkey: string, decision: 'APPROVED' | 'REJECTED', reason: string): {
    success: boolean;
    message: string;
    twagPaid?: number;
};
/**
 * Get all pending submissions for review
 */
export declare function getPendingSubmissions(): any[];
/**
 * KILL SWITCH - Emergency stop all economic activity
 */
export declare function killSwitch(): {
    activated: boolean;
    message: string;
};
/**
 * Check if system is locked
 */
export declare function isSystemLocked(): boolean;
/**
 * Get authority log for transparency
 */
export declare function getAuthorityLog(limit?: number): AuthorityLog[];
export {};
