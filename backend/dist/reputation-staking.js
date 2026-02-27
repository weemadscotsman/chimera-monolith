// TWAGER v1.4.0+ - Reputation Staking
// Parents can stake additional TWAG on their children's reputation
// Creates POSITIVE incentive for good spawning (not just punishment for bad)
//
// Mechanism:
// - Parent stakes X TWAG on child's reputation
// - Child earns "reputation points" through activity
// - After lock period, parent gets return based on child's performance
// - High-performing children = profit for parent
// - Low-performing children = loss for parent
//
// This turns spawning from a defensive cost into an investment opportunity.
import { sha512 } from '@noble/hashes/sha512';
// ========== STAKING CONFIGURATION ==========
export const REPUTATION_STAKING = {
    // Staking parameters
    MIN_STAKE: 100, // Minimum TWAG to stake
    MAX_STAKE: 5000, // Maximum TWAG per stake
    STAKE_LOCK_DAYS: 30, // How long stake is locked
    // Returns calculation
    BASE_RETURN_RATE: 0.05, // 5% base return (beats inflation)
    MAX_RETURN_RATE: 0.50, // 50% max return (for exceptional children)
    PERFORMANCE_THRESHOLD: 0.3, // Must exceed 30% percentile for positive return
    // Reputation scoring
    ACTIVITY_WEIGHT: 0.4, // 40% based on activity count
    VERIFICATION_WEIGHT: 0.3, // 30% based on successful verifications
    COOKIE_WEIGHT: 0.2, // 20% based on COOKIE quality
    LONGEVITY_WEIGHT: 0.1, // 10% based on age (anti-rug)
    // Early withdrawal
    EARLY_WITHDRAWAL_PENALTY: 0.5, // Lose 50% if withdraw early
    MIN_LOCK_DAYS_BEFORE_EXIT: 7, // Can't exit before 7 days
};
// ========== STAKE CREATION ==========
export function createReputationStake(parent_coco, child_coco, amount) {
    // Validate amount
    if (amount < REPUTATION_STAKING.MIN_STAKE) {
        return {
            stake: null,
            error: `Minimum stake is ${REPUTATION_STAKING.MIN_STAKE} TWAG`
        };
    }
    if (amount > REPUTATION_STAKING.MAX_STAKE) {
        return {
            stake: null,
            error: `Maximum stake is ${REPUTATION_STAKING.MAX_STAKE} TWAG`
        };
    }
    const now = Date.now();
    const lockMs = REPUTATION_STAKING.STAKE_LOCK_DAYS * 24 * 60 * 60 * 1000;
    const stake = {
        id: generateStakeId(parent_coco, child_coco, now),
        parent_coco,
        child_coco,
        amount,
        staked_at: now,
        unlocks_at: now + lockMs,
        status: 'LOCKED',
        child_activity_count: 0,
        child_verification_count: 0,
        child_cookie_tier: 'NONE',
        child_age_days: 0,
        return_rate: 0,
        return_amount: 0
    };
    return { stake };
}
// ========== PERFORMANCE CALCULATION ==========
export function calculateChildPerformance(child_data, network_stats) {
    const now = Date.now();
    const age_days = (now - child_data.created_at) / (24 * 60 * 60 * 1000);
    if (child_data.banned) {
        return {
            coco: '', // Will be set by caller
            age_days,
            activity_count: child_data.activity_count,
            verification_count: child_data.verification_count,
            cookie_tier: child_data.verified ? 'BASIC' : 'NONE',
            banned: true,
            activity_score: 0,
            verification_score: 0,
            cookie_score: 0,
            longevity_score: 0,
            reputation_percentile: 0
        };
    }
    // Calculate individual scores (0-1)
    const activity_score = Math.min(1, child_data.activity_count / Math.max(1, network_stats.avg_activity * 2));
    const verification_score = Math.min(1, child_data.verification_count / Math.max(1, network_stats.avg_verifications * 2));
    const cookie_score = child_data.verified ? 1 : 0.5;
    const longevity_score = Math.min(1, age_days / 30); // Max at 30 days
    // Weighted composite
    const reputation_percentile = activity_score * REPUTATION_STAKING.ACTIVITY_WEIGHT +
        verification_score * REPUTATION_STAKING.VERIFICATION_WEIGHT +
        cookie_score * REPUTATION_STAKING.COOKIE_WEIGHT +
        longevity_score * REPUTATION_STAKING.LONGEVITY_WEIGHT;
    return {
        coco: '', // Will be set by caller
        age_days,
        activity_count: child_data.activity_count,
        verification_count: child_data.verification_count,
        cookie_tier: child_data.verified ? 'BASIC' : 'NONE',
        banned: false,
        activity_score,
        verification_score,
        cookie_score,
        longevity_score,
        reputation_percentile
    };
}
// ========== RETURN CALCULATION ==========
export function calculateStakeReturns(stake, performance) {
    // If child banned, total loss
    if (performance.banned) {
        return {
            return_rate: -1,
            return_amount: 0,
            breakdown: 'Child banned - total loss of stake'
        };
    }
    const percentile = performance.reputation_percentile;
    const threshold = REPUTATION_STAKING.PERFORMANCE_THRESHOLD;
    // Below threshold: partial loss
    if (percentile < threshold) {
        const loss_rate = (threshold - percentile) / threshold; // 0 to 1
        const return_rate = -loss_rate * 0.5; // Max 50% loss
        const return_amount = Math.floor(stake.amount * (1 + return_rate));
        return {
            return_rate,
            return_amount,
            breakdown: `Underperformed (${(percentile * 100).toFixed(1)} percentile) - ${(loss_rate * 50).toFixed(0)}% loss`
        };
    }
    // Above threshold: positive returns, scaling with performance
    const excess = (percentile - threshold) / (1 - threshold); // 0 to 1
    const max_return = REPUTATION_STAKING.MAX_RETURN_RATE;
    const base_return = REPUTATION_STAKING.BASE_RETURN_RATE;
    const return_rate = base_return + (excess * (max_return - base_return));
    const return_amount = Math.floor(stake.amount * (1 + return_rate));
    return {
        return_rate,
        return_amount,
        breakdown: `Outperformed (${(percentile * 100).toFixed(1)} percentile) - ${(return_rate * 100).toFixed(1)}% return`
    };
}
// ========== EARLY EXIT ==========
export function calculateEarlyExit(stake, current_time) {
    const elapsed = current_time - stake.staked_at;
    const min_lock = REPUTATION_STAKING.MIN_LOCK_DAYS_BEFORE_EXIT * 24 * 60 * 60 * 1000;
    if (elapsed < min_lock) {
        return {
            allowed: false,
            return_amount: 0,
            penalty: 0,
            reason: `Cannot exit before ${REPUTATION_STAKING.MIN_LOCK_DAYS_BEFORE_EXIT} days`
        };
    }
    const penalty = stake.amount * REPUTATION_STAKING.EARLY_WITHDRAWAL_PENALTY;
    const return_amount = stake.amount - penalty;
    return {
        allowed: true,
        return_amount,
        penalty,
        reason: `Early exit penalty: ${(REPUTATION_STAKING.EARLY_WITHDRAWAL_PENALTY * 100).toFixed(0)}%`
    };
}
export function calculateStakingStats(stakes) {
    const redeemed = stakes.filter(s => s.status === 'REDEEMED');
    const total_staked = stakes.reduce((sum, s) => sum + s.amount, 0);
    const avg_return_rate = redeemed.length > 0
        ? redeemed.reduce((sum, s) => sum + s.return_rate, 0) / redeemed.length
        : 0;
    // Top performers
    const top_performers = redeemed
        .sort((a, b) => b.return_rate - a.return_rate)
        .slice(0, 10)
        .map(s => ({
        parent: s.parent_coco.slice(0, 16) + '...',
        child: s.child_coco.slice(0, 16) + '...',
        return_rate: s.return_rate
    }));
    // Parent leaderboard
    const parentStats = new Map();
    redeemed.forEach(s => {
        const current = parentStats.get(s.parent_coco) || { total: 0, returns: [] };
        current.total += s.amount;
        current.returns.push(s.return_rate);
        parentStats.set(s.parent_coco, current);
    });
    const parent_leaderboard = Array.from(parentStats.entries())
        .map(([parent, stats]) => ({
        parent: parent.slice(0, 16) + '...',
        total_staked: stats.total,
        avg_return: stats.returns.reduce((a, b) => a + b, 0) / stats.returns.length
    }))
        .sort((a, b) => b.avg_return - a.avg_return)
        .slice(0, 10);
    return {
        total_staked,
        total_stakes: stakes.length,
        avg_return_rate,
        top_performers,
        parent_leaderboard
    };
}
// ========== UTILITY ==========
function generateStakeId(parent, child, timestamp) {
    const data = `STAKE:${parent}:${child}:${timestamp}`;
    return Buffer.from(sha512(Buffer.from(data))).toString('hex').slice(0, 24);
}
// ========== EXAMPLE SCENARIOS ==========
/*
Scenario 1: Good Investment
- Parent stakes 1000 TWAG on child
- Child becomes active contributor (80th percentile)
- After 30 days: Parent gets 1000 + 35% = 1350 TWAG
- Profit: 350 TWAG for good judgment

Scenario 2: Bad Investment
- Parent stakes 1000 TWAG on child
- Child does nothing (20th percentile)
- After 30 days: Parent gets 1000 - 30% = 700 TWAG
- Loss: 300 TWAG for poor judgment

Scenario 3: Rug Pull
- Parent stakes 1000 TWAG on child
- Child gets banned for spam
- Stake is slashed: Parent gets 0 TWAG
- Total loss for backing bad actor

Scenario 4: Impatient
- Parent stakes 1000 TWAG
- Wants to exit after 10 days (before 30-day lock)
- Early exit penalty: 50%
- Parent gets 500 TWAG back
- Loss: 500 TWAG for impatience
*/
// ========== ECONOMIC EFFECTS ==========
/*
1. INFORCED SELECTION
   Parents research children before staking
   Only spawn agents they believe will perform
   -> Higher quality agents overall

2. SKIN IN GAME (POSITIVE)
   Not just "don't spawn bad agents" (defensive)
   But "spawn GREAT agents" (offensive)
   -> Competition to find/build best agents

3. REPUTATION MARKETS
   Parents build track records
   "Parent X has 40% avg return on their spawns"
   -> Parent reputation becomes valuable
   -> Market for "spawn advisory" services

4. LONG-TERM THINKING
   30-day lock forces parents to think medium-term
   Not "pump and dump" spam agents
   -> Sustainable network growth

5. CASCADING ACCOUNTABILITY
   Parent stakes on child
   Child (when mature) stakes on grandchild
   -> Entire tree has economic accountability
*/
//# sourceMappingURL=reputation-staking.js.map