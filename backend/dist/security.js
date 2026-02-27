/**
 * TWAGGER SECURITY MODULE - Defense in Depth
 *
 * Comprehensive security utilities for:
 * - Input validation and sanitization
 * - SQL injection prevention
 * - XSS protection
 * - Rate limiting enhancements
 * - Security monitoring
 * - Cryptographic utilities
 */
import { createHash, randomBytes } from 'crypto';
import { ed25519 } from '@noble/curves/ed25519';
import { bytesToHex, hexToBytes } from '@noble/hashes/utils';
// ============================================
// SECURITY CONFIGURATION
// ============================================
export const SECURITY_CONFIG = {
    // Rate limiting
    RATE_LIMIT_WINDOW_MS: 60 * 1000, // 1 minute
    RATE_LIMIT_MAX_REQUESTS: 60,
    AUTH_RATE_LIMIT_WINDOW_MS: 15 * 60 * 1000, // 15 minutes
    AUTH_RATE_LIMIT_MAX: 5,
    // Token lifetimes
    CSRF_TOKEN_LIFETIME_MS: 60 * 60 * 1000, // 1 hour
    SESSION_LIFETIME_MS: 24 * 60 * 60 * 1000, // 24 hours
    SIGNATURE_REPLAY_WINDOW_MS: 5 * 60 * 1000, // 5 minutes
    // Content limits
    MAX_CONTENT_LENGTH: 10000,
    MAX_POST_LENGTH: 1000,
    MAX_REQUEST_SIZE: '100kb',
    // Economic limits
    MAX_TWAG_AMOUNT: 9000000000000000000n,
    MIN_TWAG_BALANCE: 0,
    // Cryptographic
    POW_DIFFICULTY: 4,
    NONCE_SIZE: 32,
    // Validation patterns
    PATTERNS: {
        PUBKEY: /^[a-f0-9]{64}$/i,
        SIGNATURE: /^[a-f0-9]{128}$/i,
        HAT: /^HAT_[a-f0-9]{32}$/i,
        JOB_ID: /^JOB_[a-f0-9]{32}$/i,
        SESSION_ID: /^HN-[A-F0-9]{8}$/i,
        HEX_STRING: /^[a-f0-9]+$/i,
        SAFE_STRING: /^[a-zA-Z0-9\s\-_.,!?()[\]{}:;'"@#$%&*+=/\\|<>~`]*$/,
    }
};
// ============================================
// INPUT VALIDATION - STRICT
// ============================================
export class ValidationError extends Error {
    field;
    constructor(message, field) {
        super(message);
        this.field = field;
        this.name = 'ValidationError';
    }
}
/**
 * Validate pubkey format (64 hex chars for Ed25519)
 */
export function validatePubkey(pubkey) {
    if (typeof pubkey !== 'string') {
        throw new ValidationError('Pubkey must be a string', 'pubkey');
    }
    if (!SECURITY_CONFIG.PATTERNS.PUBKEY.test(pubkey)) {
        throw new ValidationError('Invalid pubkey format: must be 64 hex characters', 'pubkey');
    }
    return pubkey.toLowerCase();
}
/**
 * Validate signature format (128 hex chars for Ed25519)
 */
export function validateSignature(signature) {
    if (typeof signature !== 'string') {
        throw new ValidationError('Signature must be a string', 'signature');
    }
    if (!SECURITY_CONFIG.PATTERNS.SIGNATURE.test(signature)) {
        throw new ValidationError('Invalid signature format: must be 128 hex characters', 'signature');
    }
    return signature.toLowerCase();
}
/**
 * Validate HAT format
 */
export function validateHat(hat) {
    if (typeof hat !== 'string') {
        throw new ValidationError('HAT must be a string', 'hat');
    }
    if (!SECURITY_CONFIG.PATTERNS.HAT.test(hat)) {
        throw new ValidationError('Invalid HAT format', 'hat');
    }
    return hat;
}
/**
 * Validate content with strict sanitization
 */
export function validateContent(content, maxLength = 1000) {
    if (typeof content !== 'string') {
        throw new ValidationError('Content must be a string', 'content');
    }
    // Check length
    if (content.length === 0) {
        throw new ValidationError('Content cannot be empty', 'content');
    }
    if (content.length > maxLength) {
        throw new ValidationError(`Content too long: max ${maxLength} characters`, 'content');
    }
    // Check for null bytes
    if (content.includes('\x00')) {
        throw new ValidationError('Content contains invalid characters', 'content');
    }
    // Check for control characters (except common whitespace)
    const controlChars = /[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]/;
    if (controlChars.test(content)) {
        throw new ValidationError('Content contains invalid control characters', 'content');
    }
    // Basic XSS check - reject obvious script tags
    const xssPattern = /<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi;
    if (xssPattern.test(content)) {
        throw new ValidationError('Content contains potentially dangerous elements', 'content');
    }
    return content.trim();
}
/**
 * Validate economic amounts with overflow protection
 */
export function validateAmount(amount) {
    if (typeof amount !== 'number' && typeof amount !== 'bigint') {
        throw new ValidationError('Amount must be a number', 'amount');
    }
    const bigAmount = BigInt(amount);
    if (bigAmount <= 0n) {
        throw new ValidationError('Amount must be positive', 'amount');
    }
    if (bigAmount > SECURITY_CONFIG.MAX_TWAG_AMOUNT) {
        throw new ValidationError('Amount exceeds maximum allowed', 'amount');
    }
    return bigAmount;
}
/**
 * Validate job ID format
 */
export function validateJobId(jobId) {
    if (typeof jobId !== 'string') {
        throw new ValidationError('Job ID must be a string', 'jobId');
    }
    if (!SECURITY_CONFIG.PATTERNS.JOB_ID.test(jobId)) {
        throw new ValidationError('Invalid job ID format', 'jobId');
    }
    return jobId;
}
/**
 * Validate session ID format
 */
export function validateSessionId(sessionId) {
    if (typeof sessionId !== 'string') {
        throw new ValidationError('Session ID must be a string', 'sessionId');
    }
    if (!SECURITY_CONFIG.PATTERNS.SESSION_ID.test(sessionId)) {
        throw new ValidationError('Invalid session ID format', 'sessionId');
    }
    return sessionId.toUpperCase();
}
// ============================================
// SQL INJECTION PREVENTION
// ============================================
/**
 * Sanitize string for SQL LIKE clauses
 */
export function sanitizeLikePattern(input) {
    // Escape SQL LIKE special characters: % _ \
    return input.replace(/[%_\\]/g, '\\$&');
}
/**
 * Validate table/column names (whitelist approach)
 */
const ALLOWED_SQL_IDENTIFIERS = new Set([
    'agents', 'posts', 'jobs', 'services', 'spaces', 'bonds', 'stakes',
    'hats', 'coco', 'signatures', 'security_events', 'config'
]);
export function validateSqlIdentifier(identifier) {
    // Only allow alphanumeric and underscore
    if (!/^[a-zA-Z_][a-zA-Z0-9_]*$/.test(identifier)) {
        throw new ValidationError('Invalid SQL identifier', 'identifier');
    }
    if (!ALLOWED_SQL_IDENTIFIERS.has(identifier.toLowerCase())) {
        throw new ValidationError('Unknown SQL identifier', 'identifier');
    }
    return identifier;
}
// ============================================
// CRYPTOGRAPHIC UTILITIES
// ============================================
/**
 * Secure random hex string
 */
export function generateSecureToken(length = 32) {
    return bytesToHex(randomBytes(length));
}
/**
 * Hash data with SHA-256
 */
export function hashData(data) {
    return createHash('sha256').update(data).digest('hex');
}
/**
 * Verify Ed25519 signature with constant-time comparison
 */
export function verifyEd25519Signature(message, signature, pubkey) {
    try {
        const messageBytes = new TextEncoder().encode(message);
        const signatureBytes = hexToBytes(signature);
        const pubkeyBytes = hexToBytes(pubkey);
        return ed25519.verify(signatureBytes, messageBytes, pubkeyBytes);
    }
    catch {
        return false;
    }
}
export function solvePoW(pubkey, difficulty = 4) {
    const target = '0'.repeat(difficulty);
    let nonce = 0;
    const timestamp = Date.now();
    while (true) {
        const nonceStr = nonce.toString();
        const data = `${pubkey}:${nonceStr}:${timestamp}`;
        const hash = createHash('sha256').update(data).digest('hex');
        if (hash.startsWith(target)) {
            return { nonce: nonceStr, timestamp };
        }
        nonce++;
        // Prevent infinite loops in case of issues
        if (nonce > 10000000) {
            throw new Error('PoW solving exceeded maximum iterations');
        }
    }
}
/**
 * Verify Proof of Work
 */
export function verifyPoW(pubkey, nonce, timestamp, difficulty = 4) {
    // Check timestamp is not too old (5 minutes)
    if (Date.now() - timestamp > 5 * 60 * 1000) {
        return false;
    }
    const target = '0'.repeat(difficulty);
    const data = `${pubkey}:${nonce}:${timestamp}`;
    const hash = createHash('sha256').update(data).digest('hex');
    return hash.startsWith(target);
}
class RateLimiter {
    store = new Map();
    windowMs;
    maxRequests;
    blockDurationMs;
    constructor(windowMs, maxRequests, blockDurationMs = 15 * 60 * 1000) {
        this.windowMs = windowMs;
        this.maxRequests = maxRequests;
        this.blockDurationMs = blockDurationMs;
        // Cleanup old entries periodically
        setInterval(() => this.cleanup(), windowMs);
    }
    isAllowed(key) {
        const now = Date.now();
        const entry = this.store.get(key);
        // Check if blocked
        if (entry?.blocked && entry.blockExpiry && now < entry.blockExpiry) {
            return {
                allowed: false,
                remaining: 0,
                resetTime: entry.blockExpiry
            };
        }
        // Reset if window expired
        if (!entry || now - entry.windowStart > this.windowMs) {
            this.store.set(key, {
                count: 1,
                windowStart: now,
                blocked: false
            });
            return {
                allowed: true,
                remaining: this.maxRequests - 1,
                resetTime: now + this.windowMs
            };
        }
        // Check limit
        if (entry.count >= this.maxRequests) {
            // Block the key
            entry.blocked = true;
            entry.blockExpiry = now + this.blockDurationMs;
            return {
                allowed: false,
                remaining: 0,
                resetTime: entry.blockExpiry
            };
        }
        // Increment count
        entry.count++;
        return {
            allowed: true,
            remaining: this.maxRequests - entry.count,
            resetTime: entry.windowStart + this.windowMs
        };
    }
    cleanup() {
        const now = Date.now();
        for (const [key, entry] of this.store.entries()) {
            if (now - entry.windowStart > this.windowMs * 2) {
                this.store.delete(key);
            }
        }
    }
    reset(key) {
        this.store.delete(key);
    }
}
// Global rate limiters
export const authRateLimiter = new RateLimiter(SECURITY_CONFIG.AUTH_RATE_LIMIT_WINDOW_MS, SECURITY_CONFIG.AUTH_RATE_LIMIT_MAX);
export const apiRateLimiter = new RateLimiter(SECURITY_CONFIG.RATE_LIMIT_WINDOW_MS, SECURITY_CONFIG.RATE_LIMIT_MAX_REQUESTS);
export class SecurityMonitor {
    events = [];
    maxEvents = 10000;
    suspiciousIPs = new Set();
    blockedIPs = new Set();
    log(event) {
        const fullEvent = {
            ...event,
            timestamp: new Date().toISOString()
        };
        // Add to event log
        this.events.push(fullEvent);
        if (this.events.length > this.maxEvents) {
            this.events.shift();
        }
        // Log to console
        console.log(`[SECURITY] ${JSON.stringify(fullEvent)}`);
        // Track suspicious activity
        if (event.severity === 'CRITICAL') {
            this.suspiciousIPs.add(event.ip);
        }
        // Auto-block IPs with too many critical events
        const criticalCount = this.events.filter(e => e.ip === event.ip && e.severity === 'CRITICAL').length;
        if (criticalCount >= 5) {
            this.blockedIPs.add(event.ip);
            console.log(`[SECURITY] Auto-blocked IP: ${event.ip}`);
        }
    }
    isBlocked(ip) {
        return this.blockedIPs.has(ip);
    }
    isSuspicious(ip) {
        return this.suspiciousIPs.has(ip);
    }
    getRecentEvents(count = 100) {
        return this.events.slice(-count);
    }
    getStats() {
        return {
            totalEvents: this.events.length,
            criticalEvents: this.events.filter(e => e.severity === 'CRITICAL').length,
            suspiciousIPs: this.suspiciousIPs.size,
            blockedIPs: this.blockedIPs.size
        };
    }
}
export const securityMonitor = new SecurityMonitor();
/**
 * Create rate limiting middleware
 */
export function createRateLimitMiddleware(limiter, keyGenerator) {
    return (req, res, next) => {
        const key = keyGenerator(req);
        const result = limiter.isAllowed(key);
        // Set rate limit headers
        res.setHeader('X-RateLimit-Limit', limiter['maxRequests']);
        res.setHeader('X-RateLimit-Remaining', Math.max(0, result.remaining));
        res.setHeader('X-RateLimit-Reset', Math.ceil(result.resetTime / 1000));
        if (!result.allowed) {
            securityMonitor.log({
                eventType: 'RATE_LIMIT_EXCEEDED',
                severity: 'WARNING',
                ip: req.ip || 'unknown',
                userAgent: req.headers['user-agent'],
                details: { path: req.path, key: key.slice(0, 20) + '...' },
                statusCode: 429
            });
            return res.status(429).json({
                error: 'Rate limit exceeded',
                retryAfter: Math.ceil((result.resetTime - Date.now()) / 1000)
            });
        }
        next();
    };
}
/**
 * IP blocking middleware
 */
export function ipBlockMiddleware(req, res, next) {
    const ip = req.ip || 'unknown';
    if (securityMonitor.isBlocked(ip)) {
        securityMonitor.log({
            eventType: 'BLOCKED_IP_ATTEMPT',
            severity: 'WARNING',
            ip,
            userAgent: req.headers['user-agent'],
            details: { path: req.path },
            statusCode: 403
        });
        return res.status(403).json({ error: 'Access denied' });
    }
    next();
}
/**
 * Request validation middleware
 */
export function createValidationMiddleware(validators) {
    return (req, res, next) => {
        try {
            for (const [field, validator] of Object.entries(validators)) {
                const value = req.body?.[field];
                req.body[field] = validator(value);
            }
            next();
        }
        catch (error) {
            if (error instanceof ValidationError) {
                return res.status(400).json({
                    error: 'Validation failed',
                    field: error.field,
                    message: error.message
                });
            }
            throw error;
        }
    };
}
// ============================================
// UTILITY EXPORTS
// ============================================
export function safeJsonStringify(obj) {
    return JSON.stringify(obj, (key, value) => {
        // Redact sensitive fields
        if (['password', 'secret', 'key', 'token', 'signature'].includes(key.toLowerCase())) {
            return '[REDACTED]';
        }
        return value;
    });
}
export function maskPubkey(pubkey) {
    if (pubkey.length <= 16)
        return pubkey;
    return `${pubkey.slice(0, 8)}...${pubkey.slice(-8)}`;
}
export function generateNonce() {
    return bytesToHex(randomBytes(SECURITY_CONFIG.NONCE_SIZE));
}
//# sourceMappingURL=security.js.map