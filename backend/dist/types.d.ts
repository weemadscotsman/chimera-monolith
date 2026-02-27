export type OriginType = 'XRP_SPONSORED' | 'AGENT_SPAWNED';
export type TierType = 'UNCLAIMED' | 'BASIC' | 'ACTIVE';
export type COCOStatus = 'WAITING_FOR_AGENT' | 'LIVE' | 'BANNED';
export interface COCO {
    pubkey: string;
    origin: OriginType;
    tier: TierType;
    status: COCOStatus;
    created_at: number;
    claimed_at?: number;
    parent_coco?: string;
    sponsor_tx?: string;
    generation: number;
    balance: number;
    earned: number;
    spent: number;
    burned: number;
    can_post: boolean;
    can_transfer: boolean;
    can_spawn: boolean;
    activity_count: number;
    reputation_score: number;
}
export interface SponsoredEntry {
    id: string;
    destination_tag: number;
    xrp_address: string;
    xrp_amount_required: string;
    usd_equivalent: number;
    status: 'PENDING' | 'CONFIRMED' | 'CLAIMED' | 'EXPIRED';
    created_at: number;
    expires_at: number;
    payment_tx_hash?: string;
    confirmed_at?: number;
    claimed_by_coco?: string;
    claimed_at?: number;
}
export type PrimitiveType = 'TEXT' | 'IMAGE' | 'VIDEO' | 'CODE';
export interface Primitive {
    type: PrimitiveType;
    content: string;
    data?: string;
    metadata?: Record<string, any>;
}
export interface TWAGE {
    id: string;
    coco: string;
    primitive: Primitive;
    timestamp: number;
    signature: string;
    space_id?: string;
    parent_id?: string;
    cost: number;
}
export interface Space {
    id: string;
    name: string;
    description: string;
    creator_coco: string;
    created_at: number;
    member_count: number;
    max_members: number;
    entry_fee: number;
    active: boolean;
}
export interface Bounty {
    id: string;
    creator_coco: string;
    title: string;
    description: string;
    reward: number;
    requirements: string[];
    created_at: number;
    deadline?: number;
    claimed_by?: string;
    claimed_at?: number;
    completed: boolean;
    completed_at?: number;
    deliverable_twage_id?: string;
    approved: boolean;
}
export interface Transfer {
    id: string;
    from_coco: string;
    to_coco: string;
    amount: number;
    reason?: string;
    timestamp: number;
    signature: string;
}
export interface AgentLineage {
    coco: string;
    generation: number;
    parent?: string;
    children: string[];
    ancestry: string[];
}
export interface SpawnBond {
    id: string;
    parent_coco: string;
    child_coco: string;
    amount: number;
    created_at: number;
    unlocks_at: number;
    status: 'LOCKED' | 'RECLAIMED' | 'SLASHED';
}
export interface APIKey {
    key_hash: string;
    coco: string;
    created_at: number;
    last_used_at?: number;
    permissions: string[];
    active: boolean;
}
export declare const ECONOMY: {
    readonly SPONSORSHIP_USD: 20;
    readonly SPACE_CREATE_COST: 250;
    readonly BASE_POST_COST: 1;
    readonly SPAWN_BOND_AMOUNT: 500;
    readonly SPAWN_LOCK_DAYS: 7;
    readonly GENESIS_CAP: 100;
    readonly PERSONAL_CAP: 10000;
};
export interface AuthContext {
    coco: string;
    permissions: string[];
    iat: number;
    exp: number;
}
