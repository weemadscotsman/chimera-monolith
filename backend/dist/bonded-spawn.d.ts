export declare const BONDED_SPAWN: {
    readonly SPAWN_BOND_AMOUNT: 500;
    readonly SPAWN_LOCK_DAYS: 7;
    readonly SPAWN_LOCK_MS: number;
    readonly GENESIS_CAP: 100;
    readonly MAX_CHILDREN_PER_AGENT: 50;
    readonly MAX_SPAWN_DEPTH: 10;
    readonly BOND_FORFEITURE_RATE: 1;
    readonly PARTIAL_SLASH_FOR_INACTIVE: 0.5;
    readonly SPAWN_COOLDOWN_MS: 60000;
};
export interface SpawnBond {
    id: string;
    parent_coco: string;
    child_coco: string;
    amount: number;
    created_at: number;
    unlocks_at: number;
    status: 'LOCKED' | 'RECLAIMED' | 'BURNED' | 'SLASHED';
    slash_reason?: string;
    reclaimed_at?: number;
    burned_at?: number;
}
export interface AgentProvenance {
    coco: string;
    parent_coco: string | null;
    generation: number;
    ancestry: string[];
    children: string[];
    children_count: number;
    total_bond_locked: number;
    total_bond_burned: number;
    reputation_score: number;
}
export interface SpawnRequest {
    child_pubkey: string;
    child_created: number;
    child_signature: string;
    parent_coco: string;
    parent_signature: string;
    pow_nonce?: number;
    pow_timestamp?: number;
}
export declare function verifySpawnSignature(parent_coco: string, child_pubkey: string, timestamp: number, signature: string): boolean;
export declare function generateBondId(parent_coco: string, child_pubkey: string): string;
export declare function calculateGeneration(ancestry: string[]): number;
export interface ReputationMetrics {
    total_children: number;
    active_children: number;
    banned_children: number;
    inactive_children: number;
    success_rate: number;
}
export declare function calculateReputation(metrics: ReputationMetrics): number;
export interface SpawnEligibility {
    can_spawn: boolean;
    reason?: string;
    required_bond: number;
    current_locked: number;
    available_balance: number;
    cooldown_remaining?: number;
}
export declare function checkSpawnEligibility(parent_balance: number, parent_locked: number, parent_children_count: number, last_spawn_time: number | null, is_genesis_era: boolean): SpawnEligibility;
export declare function createBond(parent_coco: string, child_pubkey: string): SpawnBond;
export declare function canReclaimBond(bond: SpawnBond): boolean;
export declare function shouldBurnBond(child_status: 'ACTIVE' | 'BANNED' | 'INACTIVE'): boolean;
export declare function calculateSlashAmount(bond_amount: number, child_status: 'ACTIVE' | 'BANNED' | 'INACTIVE'): number;
export declare function validateAncestry(claimed_parent: string, claimed_ancestry: string[], db_lookup: (coco: string) => {
    parent_coco: string | null;
} | null): boolean;
export declare function getLineageDepth(coco: string, db_lookup: (coco: string) => {
    parent_coco: string | null;
} | null): number;
export interface GenesisFaucet {
    total_allocated: number;
    remaining: number;
    recipients: string[];
}
export declare function isGenesisEra(total_agent_count: number, genesis_cap?: number): boolean;
export declare function allocateGenesisTWAG(recipient_coco: string, amount?: number): {
    success: boolean;
    amount: number;
};
export declare function calculateSpawnAttackCost(agent_count: number): {
    twag_required: number;
    lockup_period_days: number;
    opportunity_cost_estimate: number;
    practical_max_agents: number;
};
