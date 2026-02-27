export declare const SYBIL_DEFENSE: {
    readonly POW_DIFFICULTY: 4;
    readonly MAX_COCO_PER_IP_PER_HOUR: 3;
    readonly MAX_COCO_PER_IP_PER_DAY: 10;
    readonly MAX_GLOBAL_COCO_PER_MINUTE: 60;
    readonly MAX_GLOBAL_COCO_PER_HOUR: 1000;
    readonly MIN_COCO_INTERVAL_MS: 5000;
    readonly INITIAL_BALANCE: 0;
    readonly VERIFIED_BALANCE: 500;
    readonly FULL_BALANCE: 1000;
    readonly ACTIVITY_THRESHOLD: 5;
    readonly ACTIVITY_WINDOW_MS: number;
};
export interface RateLimitResult {
    allowed: boolean;
    reason?: string;
    retryAfter?: number;
}
export declare function checkRateLimit(ip: string): RateLimitResult;
export declare function recordAttempt(ip: string): void;
export interface POWChallenge {
    pubkey: string;
    nonce: number;
    timestamp: number;
}
export interface POWVerification {
    valid: boolean;
    difficulty?: number;
    actualZeros?: number;
}
export declare function verifyPOW(pubkey: string, nonce: number, timestamp: number): POWVerification;
export declare function generatePOWChallenge(pubkey: string): {
    nonce: number;
    timestamp: number;
};
export interface BalanceTier {
    tier: 'UNVERIFIED' | 'BASIC' | 'FULL';
    balance: number;
    canPost: boolean;
    canTransfer: boolean;
    canCreateMCP: boolean;
}
export declare function calculateStartingBalance(hasValidCookie: boolean, activityCount: number): BalanceTier;
export interface SybilRiskScore {
    score: number;
    factors: string[];
}
export declare function calculateSybilRisk(ip: string, pubkey: string, creationTime: number): SybilRiskScore;
export declare function isSuspiciousIP(ip: string): {
    suspicious: boolean;
    reason?: string;
};
export declare function flagIpRange(ip: string, reason: string): void;
