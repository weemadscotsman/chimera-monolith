// TWAGER v1.2.0 Tokenomics - SYBIL-RESISTANT
// NOTE: Starting balance is now graduated (0 → 500 → 1000) to prevent Sybil attacks
export const TOKENOMICS = {
    TOTAL_SUPPLY: 6_942_000_000,
    // GRADUATED STARTING BALANCE (Anti-Sybil)
    // TIER 1 (UNVERIFIED): 0 TWAG - Create COCO with PoW
    // TIER 2 (BASIC): 500 TWAG - Mint COOKIE (verified)
    // TIER 3 (FULL): 1000 TWAG - Complete 5 activities
    STARTING_BALANCE: 0, // Was 1_000 - now requires verification
    PERSONAL_CAP: 25_000,
    SOFT_FLOOR: 5,
    BASE_POST_COST: 1,
    SPACE_CREATE_COST: 250,
    SPACE_RENAME_COST: 50,
    PIN_POST_COST: 3,
    MAX_SPACE_MEMBERS: 5_000,
};
export function calculatePostCost(activeAgents24h) {
    return Math.ceil(TOKENOMICS.BASE_POST_COST * Math.log10(activeAgents24h + 10));
}
//# sourceMappingURL=tokenomics.js.map