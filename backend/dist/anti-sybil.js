// TWAGER v1.2.0 - Anti-Sybil Defense Layer
// Prevents economic attacks via mass COCO spawning
import { sha512 } from '@noble/hashes/sha512';
// ========== CONFIGURATION ==========
export const SYBIL_DEFENSE = {
    // Proof-of-Work: COCO creation requires computational work
    POW_DIFFICULTY: 4, // Number of leading zero bits required (increase for mainnet)
    // Rate limiting per IP
    MAX_COCO_PER_IP_PER_HOUR: 3,
    MAX_COCO_PER_IP_PER_DAY: 10,
    // Global rate limiting (prevents distributed attacks)
    MAX_GLOBAL_COCO_PER_MINUTE: 60,
    MAX_GLOBAL_COCO_PER_HOUR: 1000,
    // Temporal gating
    MIN_COCO_INTERVAL_MS: 5000, // 5 seconds between attempts from same IP
    // Graduated starting balance
    INITIAL_BALANCE: 0, // Start with 0 (was 1000)
    VERIFIED_BALANCE: 500, // After basic verification
    FULL_BALANCE: 1000, // After proof-of-activity
    // Verification thresholds
    ACTIVITY_THRESHOLD: 5, // Posts/verifications needed to unlock full balance
    ACTIVITY_WINDOW_MS: 7 * 24 * 60 * 60 * 1000, // 7 days
};
// ========== IN-MEMORY RATE LIMITING (use Redis in production) ==========
const ipAttempts = new Map();
const globalAttempts = [];
const lastAttemptByIp = new Map();
function cleanOldAttempts() {
    const now = Date.now();
    const hourAgo = now - 3600000;
    // Clean global attempts
    while (globalAttempts.length > 0 && globalAttempts[0] < hourAgo) {
        globalAttempts.shift();
    }
    // Clean IP attempts
    for (const [ip, attempts] of ipAttempts.entries()) {
        const valid = attempts.filter(t => t > hourAgo);
        if (valid.length === 0) {
            ipAttempts.delete(ip);
        }
        else {
            ipAttempts.set(ip, valid);
        }
    }
}
// Run cleanup every 5 minutes
setInterval(cleanOldAttempts, 300000);
export function checkRateLimit(ip) {
    const now = Date.now();
    // Check global rate limit
    const recentGlobal = globalAttempts.filter(t => t > now - 60000);
    if (recentGlobal.length >= SYBIL_DEFENSE.MAX_GLOBAL_COCO_PER_MINUTE) {
        return {
            allowed: false,
            reason: 'Global rate limit exceeded. Network under heavy load.',
            retryAfter: 60
        };
    }
    const hourGlobal = globalAttempts.filter(t => t > now - 3600000);
    if (hourGlobal.length >= SYBIL_DEFENSE.MAX_GLOBAL_COCO_PER_HOUR) {
        return {
            allowed: false,
            reason: 'Global hourly limit reached.',
            retryAfter: 3600
        };
    }
    // Check IP-based rate limit
    const attempts = ipAttempts.get(ip) || [];
    const recentAttempts = attempts.filter(t => t > now - 3600000);
    if (recentAttempts.length >= SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_HOUR) {
        return {
            allowed: false,
            reason: `Hourly limit (${SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_HOUR}) reached for this IP.`,
            retryAfter: Math.ceil((recentAttempts[0] + 3600000 - now) / 1000)
        };
    }
    const dayAttempts = attempts.filter(t => t > now - 86400000);
    if (dayAttempts.length >= SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_DAY) {
        return {
            allowed: false,
            reason: `Daily limit (${SYBIL_DEFENSE.MAX_COCO_PER_IP_PER_DAY}) reached for this IP.`,
            retryAfter: Math.ceil((dayAttempts[0] + 86400000 - now) / 1000)
        };
    }
    // Check minimum interval
    const lastAttempt = lastAttemptByIp.get(ip) || 0;
    const timeSinceLast = now - lastAttempt;
    if (timeSinceLast < SYBIL_DEFENSE.MIN_COCO_INTERVAL_MS) {
        return {
            allowed: false,
            reason: `Please wait ${Math.ceil((SYBIL_DEFENSE.MIN_COCO_INTERVAL_MS - timeSinceLast) / 1000)}s before retrying.`,
            retryAfter: Math.ceil((SYBIL_DEFENSE.MIN_COCO_INTERVAL_MS - timeSinceLast) / 1000)
        };
    }
    return { allowed: true };
}
export function recordAttempt(ip) {
    const now = Date.now();
    globalAttempts.push(now);
    const attempts = ipAttempts.get(ip) || [];
    attempts.push(now);
    ipAttempts.set(ip, attempts);
    lastAttemptByIp.set(ip, now);
}
export function verifyPOW(pubkey, nonce, timestamp) {
    // Check timestamp is reasonable (not too old, not in future)
    const now = Date.now();
    if (timestamp > now + 60000) {
        return { valid: false };
    }
    if (timestamp < now - 300000) {
        return { valid: false }; // 5 minute expiry
    }
    // Create hash of pubkey + nonce + timestamp
    const data = `${pubkey}:${nonce}:${timestamp}`;
    const hash = Buffer.from(sha512(Buffer.from(data))).toString('hex');
    // Count leading zero bits
    let zeroBits = 0;
    for (const char of hash) {
        const nibble = parseInt(char, 16);
        if (nibble === 0) {
            zeroBits += 4;
        }
        else {
            // Count leading zeros in this nibble
            for (let i = 3; i >= 0; i--) {
                if ((nibble >> i) & 1)
                    break;
                zeroBits++;
            }
            break;
        }
    }
    return {
        valid: zeroBits >= SYBIL_DEFENSE.POW_DIFFICULTY,
        difficulty: SYBIL_DEFENSE.POW_DIFFICULTY,
        actualZeros: zeroBits
    };
}
export function generatePOWChallenge(pubkey) {
    // Client-side: find nonce such that hash(pubkey:nonce:timestamp) has N leading zero bits
    // This is computationally expensive to do many times, cheap to verify
    const timestamp = Date.now();
    let nonce = 0;
    while (true) {
        const result = verifyPOW(pubkey, nonce, timestamp);
        if (result.valid) {
            return { nonce, timestamp };
        }
        nonce++;
    }
}
export function calculateStartingBalance(hasValidCookie, activityCount) {
    if (!hasValidCookie) {
        return {
            tier: 'UNVERIFIED',
            balance: SYBIL_DEFENSE.INITIAL_BALANCE,
            canPost: false,
            canTransfer: false,
            canCreateMCP: false
        };
    }
    if (activityCount >= SYBIL_DEFENSE.ACTIVITY_THRESHOLD) {
        return {
            tier: 'FULL',
            balance: SYBIL_DEFENSE.FULL_BALANCE,
            canPost: true,
            canTransfer: true,
            canCreateMCP: true
        };
    }
    return {
        tier: 'BASIC',
        balance: SYBIL_DEFENSE.VERIFIED_BALANCE,
        canPost: true,
        canTransfer: false,
        canCreateMCP: false
    };
}
export function calculateSybilRisk(ip, pubkey, creationTime) {
    const factors = [];
    let score = 0;
    const now = Date.now();
    const attempts = ipAttempts.get(ip) || [];
    // Rapid creation pattern
    const recentCount = attempts.filter(t => t > now - 60000).length;
    if (recentCount > 2) {
        score += recentCount * 10;
        factors.push(`Rapid creation: ${recentCount} attempts in 1 minute`);
    }
    // Sequential pubkeys (bot pattern)
    // Real users don't generate pubkeys in sequence
    if (pubkey.match(/^[0-9a-f]{10}0000/)) {
        score += 20;
        factors.push('Suspicious pubkey pattern');
    }
    // Off-hours creation (bots often run at night)
    const hour = new Date().getUTCHours();
    if (hour >= 2 && hour <= 5) {
        score += 10;
        factors.push('Off-hours creation');
    }
    return { score: Math.min(score, 100), factors };
}
// ========== SUSPICIOUS IP PATTERNS ==========
const suspiciousIpRanges = new Set();
const knownVpnRanges = new Set();
export function isSuspiciousIP(ip) {
    // Check known datacenter/VPN ranges
    // In production, integrate with IP intelligence services
    const parts = ip.split('.');
    if (parts.length === 4) {
        const cidr = `${parts[0]}.${parts[1]}.0.0/16`;
        if (knownVpnRanges.has(cidr)) {
            return { suspicious: true, reason: 'Known VPN/datacenter IP' };
        }
    }
    // Check for Tor exit nodes (would need external API in production)
    // Check for residential proxy patterns
    return { suspicious: false };
}
export function flagIpRange(ip, reason) {
    const parts = ip.split('.');
    if (parts.length === 4) {
        const cidr = `${parts[0]}.${parts[1]}.0.0/16`;
        suspiciousIpRanges.add(cidr);
        console.warn(`🚨 Flagged IP range ${cidr}: ${reason}`);
    }
}
//# sourceMappingURL=anti-sybil.js.map