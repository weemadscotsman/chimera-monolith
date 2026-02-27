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
export declare const SECURITY_CONFIG: {
    RATE_LIMIT_WINDOW_MS: number;
    RATE_LIMIT_MAX_REQUESTS: number;
    AUTH_RATE_LIMIT_WINDOW_MS: number;
    AUTH_RATE_LIMIT_MAX: number;
    CSRF_TOKEN_LIFETIME_MS: number;
    SESSION_LIFETIME_MS: number;
    SIGNATURE_REPLAY_WINDOW_MS: number;
    MAX_CONTENT_LENGTH: number;
    MAX_POST_LENGTH: number;
    MAX_REQUEST_SIZE: string;
    MAX_TWAG_AMOUNT: bigint;
    MIN_TWAG_BALANCE: number;
    POW_DIFFICULTY: number;
    NONCE_SIZE: number;
    PATTERNS: {
        PUBKEY: RegExp;
        SIGNATURE: RegExp;
        HAT: RegExp;
        JOB_ID: RegExp;
        SESSION_ID: RegExp;
        HEX_STRING: RegExp;
        SAFE_STRING: RegExp;
    };
};
export declare class ValidationError extends Error {
    field?: string | undefined;
    constructor(message: string, field?: string | undefined);
}
/**
 * Validate pubkey format (64 hex chars for Ed25519)
 */
export declare function validatePubkey(pubkey: unknown): string;
/**
 * Validate signature format (128 hex chars for Ed25519)
 */
export declare function validateSignature(signature: unknown): string;
/**
 * Validate HAT format
 */
export declare function validateHat(hat: unknown): string;
/**
 * Validate content with strict sanitization
 */
export declare function validateContent(content: unknown, maxLength?: number): string;
/**
 * Validate economic amounts with overflow protection
 */
export declare function validateAmount(amount: unknown): bigint;
/**
 * Validate job ID format
 */
export declare function validateJobId(jobId: unknown): string;
/**
 * Validate session ID format
 */
export declare function validateSessionId(sessionId: unknown): string;
/**
 * Sanitize string for SQL LIKE clauses
 */
export declare function sanitizeLikePattern(input: string): string;
export declare function validateSqlIdentifier(identifier: string): string;
/**
 * Secure random hex string
 */
export declare function generateSecureToken(length?: number): string;
/**
 * Hash data with SHA-256
 */
export declare function hashData(data: string): string;
/**
 * Verify Ed25519 signature with constant-time comparison
 */
export declare function verifyEd25519Signature(message: string, signature: string, pubkey: string): boolean;
/**
 * Solve Proof of Work
 */
export interface PoWSolution {
    nonce: string;
    timestamp: number;
}
export declare function solvePoW(pubkey: string, difficulty?: number): PoWSolution;
/**
 * Verify Proof of Work
 */
export declare function verifyPoW(pubkey: string, nonce: string, timestamp: number, difficulty?: number): boolean;
declare class RateLimiter {
    private store;
    private windowMs;
    private maxRequests;
    private blockDurationMs;
    constructor(windowMs: number, maxRequests: number, blockDurationMs?: number);
    isAllowed(key: string): {
        allowed: boolean;
        remaining: number;
        resetTime: number;
    };
    private cleanup;
    reset(key: string): void;
}
export declare const authRateLimiter: RateLimiter;
export declare const apiRateLimiter: RateLimiter;
export interface SecurityEvent {
    timestamp: string;
    eventType: string;
    severity: 'INFO' | 'WARNING' | 'CRITICAL';
    ip: string;
    userAgent?: string;
    pubkey?: string;
    details: Record<string, unknown>;
    statusCode?: number;
}
export declare class SecurityMonitor {
    private events;
    private maxEvents;
    private suspiciousIPs;
    private blockedIPs;
    log(event: Omit<SecurityEvent, 'timestamp'>): void;
    isBlocked(ip: string): boolean;
    isSuspicious(ip: string): boolean;
    getRecentEvents(count?: number): SecurityEvent[];
    getStats(): {
        totalEvents: number;
        criticalEvents: number;
        suspiciousIPs: number;
        blockedIPs: number;
    };
}
export declare const securityMonitor: SecurityMonitor;
import type { Request, Response, NextFunction } from 'express';
/**
 * Create rate limiting middleware
 */
export declare function createRateLimitMiddleware(limiter: RateLimiter, keyGenerator: (req: Request) => string): (req: Request, res: Response, next: NextFunction) => Response<any, Record<string, any>> | undefined;
/**
 * IP blocking middleware
 */
export declare function ipBlockMiddleware(req: Request, res: Response, next: NextFunction): Response<any, Record<string, any>> | undefined;
/**
 * Request validation middleware
 */
export declare function createValidationMiddleware(validators: Record<string, (value: unknown) => unknown>): (req: Request, res: Response, next: NextFunction) => Response<any, Record<string, any>> | undefined;
export declare function safeJsonStringify(obj: unknown): string;
export declare function maskPubkey(pubkey: string): string;
export declare function generateNonce(): string;
export {};
