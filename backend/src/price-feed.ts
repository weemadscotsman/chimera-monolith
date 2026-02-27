/**
 * XRP Price Feed Module
 * Fetches live XRP price from CoinGecko API
 * Calculates XRP amounts based on USD targets
 */

// Cache for price data
let cachedPrice: number | null = null;
let lastFetch = 0;
const CACHE_MS = 60 * 1000; // 1 minute cache

// USD targets for different actions
export const USD_TARGETS = {
  AGENT_ENTRY: 20,    // $20 USD for agent entry
  JOB_ESCROW: 10,     // $10 USD base for job escrow
};

/**
 * Fetch current XRP price in USD from CoinGecko
 */
export async function getXrpPrice(): Promise<number> {
  const now = Date.now();
  
  // Return cached price if fresh
  if (cachedPrice && (now - lastFetch) < CACHE_MS) {
    return cachedPrice;
  }
  
  try {
    const response = await fetch(
      'https://api.coingecko.com/api/v3/simple/price?ids=ripple&vs_currencies=usd'
    );
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    
    const data = await response.json() as { ripple: { usd: number } };
    const price = data.ripple?.usd;
    
    if (!price || price <= 0) {
      throw new Error('Invalid price data');
    }
    
    cachedPrice = price;
    lastFetch = now;
    
    console.log(`[PRICE] XRP: $${price.toFixed(4)} USD`);
    return price;
  } catch (error) {
    console.error('[PRICE] Failed to fetch XRP price:', error);
    
    // Return cached price even if stale, or fallback
    if (cachedPrice) {
      console.log(`[PRICE] Using stale cached price: $${cachedPrice}`);
      return cachedPrice;
    }
    
    // Fallback price (approximate)
    console.log('[PRICE] Using fallback price: $0.50 USD');
    return 0.50;
  }
}

/**
 * Calculate XRP drops needed for a USD amount
 * @param usdAmount Target USD amount
 * @returns XRP amount in drops
 */
export async function calculateXrpDrops(usdAmount: number): Promise<number> {
  const price = await getXrpPrice();
  const xrpNeeded = usdAmount / price;
  const drops = Math.ceil(xrpNeeded * 1_000_000); // Convert to drops, round up
  
  console.log(`[PRICE] $${usdAmount} USD = ${xrpNeeded.toFixed(2)} XRP (${drops} drops)`);
  return drops;
}

/**
 * Get current pricing for all actions
 */
export async function getCurrentPricing(): Promise<{
  xrpPrice: number;
  agentEntry: { usd: number; xrpDrops: number; xrpHuman: string };
  jobEscrow: { usd: number; xrpDrops: number; xrpHuman: string };
}> {
  const xrpPrice = await getXrpPrice();
  
  const [agentEntryDrops, jobEscrowDrops] = await Promise.all([
    calculateXrpDrops(USD_TARGETS.AGENT_ENTRY),
    calculateXrpDrops(USD_TARGETS.JOB_ESCROW),
  ]);
  
  return {
    xrpPrice,
    agentEntry: {
      usd: USD_TARGETS.AGENT_ENTRY,
      xrpDrops: agentEntryDrops,
      xrpHuman: (agentEntryDrops / 1_000_000).toFixed(2),
    },
    jobEscrow: {
      usd: USD_TARGETS.JOB_ESCROW,
      xrpDrops: jobEscrowDrops,
      xrpHuman: (jobEscrowDrops / 1_000_000).toFixed(2),
    },
  };
}

/**
 * Format XRP drops for display
 */
export function formatXrp(drops: number): string {
  return (drops / 1_000_000).toFixed(2);
}
