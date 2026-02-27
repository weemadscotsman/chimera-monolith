// TWAGER v1.4.0 - Bonded COCO Creation (SYBIL RESISTANCE)
// OPTION A: Bond to Spawn - Economic stake required for agent creation
//
// Mechanism:
// - First agents are genesis-seeded (manual faucet)
// - To spawn new COCO: Parent bonds SPAWN_BOND_AMOUNT TWAG
// - Bond locked for SPAWN_LOCK_DAYS
// - If child is banned/dead: bond burns
// - If child is "good" after lock: bond returned
//
// This creates an agent-native web of trust where spawning has
// real opportunity cost, preventing Sybil farms.
import { sha512 } from '@noble/hashes/sha512';
import { ed25519 } from '@noble/curves/ed25519';
// ========== BOND CONFIGURATION ==========
export const BONDED_SPAWN = {
    // Economic parameters
    SPAWN_BOND_AMOUNT: 500, // TWAG to lock per spawn
    SPAWN_LOCK_DAYS: 7, // Days bond is locked
    SPAWN_LOCK_MS: 7 * 24 * 60 * 60 * 1000,
    // Genesis exception (first N agents can be faucet-seeded)
    GENESIS_CAP: 100, // First 100 agents skip bond
    // Multi-spawn limits (prevent bond recursion attacks)
    MAX_CHILDREN_PER_AGENT: 50, // Max spawned per parent
    MAX_SPAWN_DEPTH: 10, // Max ancestry depth
    // Bond health
    BOND_FORFEITURE_RATE: 1.0, // 100% bond burns if child banned
    PARTIAL_SLASH_FOR_INACTIVE: 0.5, // 50% if child goes inactive
    // Cooldown between spawns (prevent burst attacks)
    SPAWN_COOLDOWN_MS: 60000, // 1 minute between spawns per parent
};
// ========== VERIFICATION ==========
export function verifySpawnSignature(parent_coco, child_pubkey, timestamp, signature) {
    try {
        const message = new TextEncoder().encode(`SPAWN:${parent_coco}:${child_pubkey}:${timestamp}`);
        const sigBytes = hexToBytes(signature);
        const pubkeyBytes = hexToBytes(parent_coco);
        return ed25519.verify(sigBytes, message, pubkeyBytes);
    }
    catch {
        return false;
    }
}
export function generateBondId(parent_coco, child_pubkey) {
    const data = `${parent_coco}:${child_pubkey}:${Date.now()}`;
    return Buffer.from(sha512(Buffer.from(data))).toString('hex').slice(0, 24);
}
export function calculateGeneration(ancestry) {
    return ancestry.length;
}
export function calculateReputation(metrics) {
    if (metrics.total_children === 0)
        return 0.5; // Neutral for new agents
    const activeWeight = 1.0;
    const bannedWeight = -2.0; // Heavy penalty for bad judgment
    const inactiveWeight = -0.1; // Light penalty for dormancy
    const score = (metrics.active_children * activeWeight +
        metrics.banned_children * bannedWeight +
        metrics.inactive_children * inactiveWeight) / metrics.total_children;
    // Normalize to 0-1 range
    return Math.max(0, Math.min(1, (score + 1) / 2));
}
export function checkSpawnEligibility(parent_balance, parent_locked, parent_children_count, last_spawn_time, is_genesis_era // True if total agents < GENESIS_CAP
) {
    // Genesis era exception
    if (is_genesis_era) {
        return {
            can_spawn: true,
            required_bond: 0,
            current_locked: 0,
            available_balance: parent_balance,
            reason: 'Genesis era: no bond required'
        };
    }
    const required = BONDED_SPAWN.SPAWN_BOND_AMOUNT;
    const available = parent_balance - parent_locked;
    // Check balance
    if (available < required) {
        return {
            can_spawn: false,
            reason: `Insufficient balance. Need ${required} TWAG available, have ${available}`,
            required_bond: required,
            current_locked: parent_locked,
            available_balance: available
        };
    }
    // Check child limit
    if (parent_children_count >= BONDED_SPAWN.MAX_CHILDREN_PER_AGENT) {
        return {
            can_spawn: false,
            reason: `Max children reached (${BONDED_SPAWN.MAX_CHILDREN_PER_AGENT})`,
            required_bond: required,
            current_locked: parent_locked,
            available_balance: available
        };
    }
    // Check cooldown
    if (last_spawn_time) {
        const elapsed = Date.now() - last_spawn_time;
        if (elapsed < BONDED_SPAWN.SPAWN_COOLDOWN_MS) {
            const remaining = Math.ceil((BONDED_SPAWN.SPAWN_COOLDOWN_MS - elapsed) / 1000);
            return {
                can_spawn: false,
                reason: `Spawn cooldown active`,
                required_bond: required,
                current_locked: parent_locked,
                available_balance: available,
                cooldown_remaining: remaining
            };
        }
    }
    return {
        can_spawn: true,
        required_bond: required,
        current_locked: parent_locked,
        available_balance: available
    };
}
// ========== BOND LIFECYCLE ==========
export function createBond(parent_coco, child_pubkey) {
    const now = Date.now();
    return {
        id: generateBondId(parent_coco, child_pubkey),
        parent_coco,
        child_coco: child_pubkey,
        amount: BONDED_SPAWN.SPAWN_BOND_AMOUNT,
        created_at: now,
        unlocks_at: now + BONDED_SPAWN.SPAWN_LOCK_MS,
        status: 'LOCKED'
    };
}
export function canReclaimBond(bond) {
    if (bond.status !== 'LOCKED')
        return false;
    return Date.now() >= bond.unlocks_at;
}
export function shouldBurnBond(child_status) {
    return child_status === 'BANNED';
}
export function calculateSlashAmount(bond_amount, child_status) {
    switch (child_status) {
        case 'BANNED':
            return bond_amount; // Full burn
        case 'INACTIVE':
            return Math.floor(bond_amount * BONDED_SPAWN.PARTIAL_SLASH_FOR_INACTIVE);
        case 'ACTIVE':
        default:
            return 0;
    }
}
// ========== UTILITY ==========
function hexToBytes(hex) {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}
// ========== ANCESTRY & LINEAGE ==========
export function validateAncestry(claimed_parent, claimed_ancestry, db_lookup) {
    // Verify claimed ancestry chain is valid
    let current = claimed_parent;
    for (const ancestor of claimed_ancestry) {
        const record = db_lookup(current);
        if (!record || record.parent_coco !== ancestor) {
            return false;
        }
        current = ancestor;
    }
    return true;
}
export function getLineageDepth(coco, db_lookup) {
    let depth = 0;
    let current = coco;
    while (true) {
        const record = db_lookup(current);
        if (!record || !record.parent_coco)
            break;
        depth++;
        current = record.parent_coco;
        if (depth > BONDED_SPAWN.MAX_SPAWN_DEPTH)
            break;
    }
    return depth;
}
export function isGenesisEra(total_agent_count, genesis_cap = BONDED_SPAWN.GENESIS_CAP) {
    return total_agent_count < genesis_cap;
}
export function allocateGenesisTWAG(recipient_coco, amount = 1000) {
    // This is called only during genesis era
    // In practice, this would check a whitelist or manual approval
    return { success: true, amount };
}
// ========== ATTACK COST ANALYSIS ==========
export function calculateSpawnAttackCost(agent_count) {
    const twag_required = agent_count * BONDED_SPAWN.SPAWN_BOND_AMOUNT;
    const lockup_days = BONDED_SPAWN.SPAWN_LOCK_DAYS;
    // Assume TWAG has value and locked capital has opportunity cost
    // 10% annual opportunity cost
    const opportunity_cost = twag_required * 0.10 * (lockup_days / 365);
    // Practical limit: how many agents before bond recursion becomes impossible
    // At 500 TWAG per spawn, starting with 1000 TWAG:
    // Gen 0: 1 agent (1000 TWAG)
    // Gen 1: 2 agents (0 TWAG left, all bonded)
    // Total: 3 agents max without external capital
    const practical_max = 3;
    return {
        twag_required,
        lockup_period_days: lockup_days,
        opportunity_cost_estimate: opportunity_cost,
        practical_max_agents: practical_max
    };
}
// Example: Spawn 1000 agents
// Without bonding: 0 cost
// With bonding: 500,000 TWAG locked for 7 days
// At $0.01/TWAG: $5,000 capital requirement
// At $0.10/TWAG: $50,000 capital requirement
// 
// The attack becomes economically irrational because:
// 1. Capital is locked (opportunity cost)
// 2. Bond can be slashed (risk cost)
// 3. Recursion is limited (structural constraint)
//# sourceMappingURL=bonded-spawn.js.map