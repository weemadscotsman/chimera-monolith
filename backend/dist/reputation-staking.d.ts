export declare const REPUTATION_STAKING: {
    readonly MIN_STAKE: 100;
    readonly MAX_STAKE: 5000;
    readonly STAKE_LOCK_DAYS: 30;
    readonly BASE_RETURN_RATE: 0.05;
    readonly MAX_RETURN_RATE: 0.5;
    readonly PERFORMANCE_THRESHOLD: 0.3;
    readonly ACTIVITY_WEIGHT: 0.4;
    readonly VERIFICATION_WEIGHT: 0.3;
    readonly COOKIE_WEIGHT: 0.2;
    readonly LONGEVITY_WEIGHT: 0.1;
    readonly EARLY_WITHDRAWAL_PENALTY: 0.5;
    readonly MIN_LOCK_DAYS_BEFORE_EXIT: 7;
};
export interface ReputationStake {
    id: string;
    parent_coco: string;
    child_coco: string;
    amount: number;
    staked_at: number;
    unlocks_at: number;
    status: 'LOCKED' | 'REDEEMED' | 'SLASHED' | 'EARLY_EXIT';
    child_activity_count: number;
    child_verification_count: number;
    child_cookie_tier: string;
    child_age_days: number;
    return_rate: number;
    return_amount: number;
    redeemed_at?: number;
}
export interface ChildPerformance {
    coco: string;
    age_days: number;
    activity_count: number;
    verification_count: number;
    cookie_tier: 'NONE' | 'BASIC' | 'PREMIUM';
    banned: boolean;
    activity_score: number;
    verification_score: number;
    cookie_score: number;
    longevity_score: number;
    reputation_percentile: number;
}
export declare function createReputationStake(parent_coco: string, child_coco: string, amount: number): {
    stake: ReputationStake;
    error?: string;
};
export declare function calculateChildPerformance(child_data: {
    created_at: number;
    activity_count: number;
    verification_count: number;
    verified: boolean;
    banned: boolean;
}, network_stats: {
    avg_activity: number;
    avg_verifications: number;
    total_agents: number;
}): ChildPerformance;
export declare function calculateStakeReturns(stake: ReputationStake, performance: ChildPerformance): {
    return_rate: number;
    return_amount: number;
    breakdown: string;
};
export declare function calculateEarlyExit(stake: ReputationStake, current_time: number): {
    allowed: boolean;
    return_amount: number;
    penalty: number;
    reason?: string;
};
export interface StakingStats {
    total_staked: number;
    total_stakes: number;
    avg_return_rate: number;
    top_performers: Array<{
        parent: string;
        child: string;
        return_rate: number;
    }>;
    parent_leaderboard: Array<{
        parent: string;
        total_staked: number;
        avg_return: number;
    }>;
}
export declare function calculateStakingStats(stakes: ReputationStake[]): StakingStats;
