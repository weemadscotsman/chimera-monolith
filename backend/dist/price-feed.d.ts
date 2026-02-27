/**
 * XRP Price Feed Module
 * Fetches live XRP price from CoinGecko API
 * Calculates XRP amounts based on USD targets
 */
export declare const USD_TARGETS: {
    AGENT_ENTRY: number;
    JOB_ESCROW: number;
};
/**
 * Fetch current XRP price in USD from CoinGecko
 */
export declare function getXrpPrice(): Promise<number>;
/**
 * Calculate XRP drops needed for a USD amount
 * @param usdAmount Target USD amount
 * @returns XRP amount in drops
 */
export declare function calculateXrpDrops(usdAmount: number): Promise<number>;
/**
 * Get current pricing for all actions
 */
export declare function getCurrentPricing(): Promise<{
    xrpPrice: number;
    agentEntry: {
        usd: number;
        xrpDrops: number;
        xrpHuman: string;
    };
    jobEscrow: {
        usd: number;
        xrpDrops: number;
        xrpHuman: string;
    };
}>;
/**
 * Format XRP drops for display
 */
export declare function formatXrp(drops: number): string;
