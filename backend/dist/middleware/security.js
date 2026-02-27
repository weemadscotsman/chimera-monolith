/**
 * TWAGGER SECURITY MIDDLEWARE
 *
 * Express middleware for comprehensive security:
 * - Helmet-style security headers
 * - Request sanitization
 * - IP-based protection
 * - CORS hardening
 * - Content Security Policy
 */
import { securityMonitor } from '../security.js';
// ============================================
// SECURITY HEADERS MIDDLEWARE
// ============================================
export function securityHeaders(req, res, next) {
    // Prevent MIME type sniffing
    res.setHeader('X-Content-Type-Options', 'nosniff');
    // Prevent clickjacking
    res.setHeader('X-Frame-Options', 'DENY');
    // XSS Protection (legacy browsers)
    res.setHeader('X-XSS-Protection', '1; mode=block');
    // Strict Transport Security (HTTPS only)
    res.setHeader('Strict-Transport-Security', 'max-age=31536000; includeSubDomains; preload');
    // Content Security Policy
    const csp = [
        "default-src 'self'",
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: https:",
        "font-src 'self'",
        "connect-src 'self' ws: wss:",
        "media-src 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'"
    ].join('; ');
    res.setHeader('Content-Security-Policy', csp);
    // Referrer Policy
    res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    // Permissions Policy
    res.setHeader('Permissions-Policy', 'accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()');
    // Remove server fingerprinting
    res.removeHeader('X-Powered-By');
    next();
}
// ============================================
// REQUEST SANITIZATION
// ============================================
// Patterns for common attacks
const ATTACK_PATTERNS = {
    // SQL Injection patterns
    sqlInjection: /(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION|DECLARE|CAST)\b)|(--|;--|;|\/\*|\*\/)/i,
    // NoSQL Injection
    noSqlInjection: /\$[a-zA-Z]+|\.constructor\s*\[|\[\s*\$where\s*\]/,
    // Command Injection
    commandInjection: /[;&|`$(){}[\]\\]|[\r\n]|\$\(|`.*?`|\$\{.*?\}/,
    // Path Traversal
    pathTraversal: /\.\.[\\/]|%2e%2e|%252e%252e/,
    // XSS attempts
    xss: /<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>|javascript:|on\w+\s*=|<iframe|<object|<embed/i,
    // XML External Entity
    xxe: /<!ENTITY\s+.*SYSTEM|<!DOCTYPE\s+.*\[/
};
export function createSanitizationMiddleware(options = {}) {
    const { maxBodySize = 100 * 1024, // 100KB
    allowedContentTypes = ['application/json', 'text/plain'] } = options;
    return (req, res, next) => {
        // Check content type
        const contentType = req.headers['content-type'] || '';
        if (req.method !== 'GET' && req.method !== 'HEAD') {
            const isAllowed = allowedContentTypes.some(type => contentType.includes(type));
            if (!isAllowed && contentType) {
                securityMonitor.log({
                    eventType: 'INVALID_CONTENT_TYPE',
                    severity: 'WARNING',
                    ip: req.ip || 'unknown',
                    details: { contentType, path: req.path },
                    statusCode: 415
                });
                return res.status(415).json({ error: 'Unsupported Media Type' });
            }
        }
        // Check content length
        const contentLength = parseInt(req.headers['content-length'] || '0', 10);
        if (contentLength > maxBodySize) {
            securityMonitor.log({
                eventType: 'PAYLOAD_TOO_LARGE',
                severity: 'WARNING',
                ip: req.ip || 'unknown',
                details: { size: contentLength, max: maxBodySize },
                statusCode: 413
            });
            return res.status(413).json({ error: 'Payload Too Large' });
        }
        // Sanitize URL
        const decodedUrl = decodeURIComponent(req.url);
        for (const [name, pattern] of Object.entries(ATTACK_PATTERNS)) {
            if (pattern.test(decodedUrl)) {
                securityMonitor.log({
                    eventType: 'SUSPICIOUS_URL',
                    severity: 'CRITICAL',
                    ip: req.ip || 'unknown',
                    details: { pattern: name, url: req.url.slice(0, 200) },
                    statusCode: 400
                });
                return res.status(400).json({ error: 'Invalid request' });
            }
        }
        // Sanitize query parameters
        if (req.query) {
            for (const [key, value] of Object.entries(req.query)) {
                if (typeof value === 'string') {
                    for (const [name, pattern] of Object.entries(ATTACK_PATTERNS)) {
                        if (pattern.test(value)) {
                            securityMonitor.log({
                                eventType: 'SUSPICIOUS_QUERY_PARAM',
                                severity: 'CRITICAL',
                                ip: req.ip || 'unknown',
                                details: { pattern: name, key, value: value.slice(0, 100) },
                                statusCode: 400
                            });
                            return res.status(400).json({ error: 'Invalid request' });
                        }
                    }
                }
            }
        }
        next();
    };
}
// ============================================
// IP PROTECTION MIDDLEWARE
// ============================================
// Get real client IP (prevent spoofing)
export function getClientIp(req) {
    // If behind trusted proxy, use X-Forwarded-For
    const forwarded = req.headers['x-forwarded-for'];
    if (forwarded && typeof forwarded === 'string') {
        // Get first IP in chain (closest to client)
        const ips = forwarded.split(',').map(ip => ip.trim());
        const clientIp = ips[0];
        // Validate IP format
        if (isValidIp(clientIp)) {
            return clientIp;
        }
    }
    // Fall back to connection IP
    return req.ip || req.socket.remoteAddress || 'unknown';
}
function isValidIp(ip) {
    // IPv4 validation
    const ipv4Pattern = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/;
    // IPv6 validation (simplified)
    const ipv6Pattern = /^(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$|^::1$|^::$/;
    return ipv4Pattern.test(ip) || ipv6Pattern.test(ip);
}
// IP-based rate limiting with automatic blocking
class IpProtection {
    requestCounts = new Map();
    blockedIPs = new Map(); // IP -> unblock timestamp
    windowMs = 60 * 1000; // 1 minute
    maxRequests = 100;
    blockDurationMs = 15 * 60 * 1000; // 15 minutes
    isBlocked(ip) {
        const unblockTime = this.blockedIPs.get(ip);
        if (unblockTime) {
            if (Date.now() > unblockTime) {
                this.blockedIPs.delete(ip);
                return false;
            }
            return true;
        }
        return false;
    }
    recordRequest(ip) {
        if (this.isBlocked(ip)) {
            return false;
        }
        const now = Date.now();
        const entry = this.requestCounts.get(ip);
        if (!entry || now - entry.windowStart > this.windowMs) {
            this.requestCounts.set(ip, { count: 1, windowStart: now });
            return true;
        }
        entry.count++;
        if (entry.count > this.maxRequests) {
            this.blockedIPs.set(ip, now + this.blockDurationMs);
            this.requestCounts.delete(ip);
            securityMonitor.log({
                eventType: 'IP_AUTO_BLOCKED',
                severity: 'WARNING',
                ip,
                details: { requests: entry.count, threshold: this.maxRequests },
                statusCode: 429
            });
            return false;
        }
        return true;
    }
    cleanup() {
        const now = Date.now();
        for (const [ip, unblockTime] of this.blockedIPs.entries()) {
            if (now > unblockTime) {
                this.blockedIPs.delete(ip);
            }
        }
        for (const [ip, entry] of this.requestCounts.entries()) {
            if (now - entry.windowStart > this.windowMs * 2) {
                this.requestCounts.delete(ip);
            }
        }
    }
}
const ipProtection = new IpProtection();
// Cleanup every 5 minutes
setInterval(() => ipProtection.cleanup(), 5 * 60 * 1000);
export function ipProtectionMiddleware(req, res, next) {
    const ip = getClientIp(req);
    if (ipProtection.isBlocked(ip)) {
        return res.status(403).json({ error: 'Access temporarily blocked' });
    }
    if (!ipProtection.recordRequest(ip)) {
        return res.status(429).json({ error: 'Too many requests' });
    }
    // Attach real IP to request for later use
    req.realIp = ip;
    next();
}
export function createCorsMiddleware(options = {}) {
    const { allowedOrigins = process.env.CORS_ORIGINS?.split(',') || ['http://localhost:5173'], allowedMethods = ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'], allowedHeaders = ['Content-Type', 'Authorization', 'X-CSRF-Token', 'X-Session-Id'], allowCredentials = true, maxAge = 86400 } = options;
    return (req, res, next) => {
        const origin = req.headers.origin;
        // Check if origin is allowed
        if (origin) {
            const isAllowed = allowedOrigins.includes(origin) ||
                allowedOrigins.includes('*') ||
                process.env.NODE_ENV !== 'production';
            if (isAllowed) {
                res.setHeader('Access-Control-Allow-Origin', origin);
            }
        }
        if (allowCredentials) {
            res.setHeader('Access-Control-Allow-Credentials', 'true');
        }
        res.setHeader('Access-Control-Allow-Methods', allowedMethods.join(', '));
        res.setHeader('Access-Control-Allow-Headers', allowedHeaders.join(', '));
        res.setHeader('Access-Control-Max-Age', maxAge.toString());
        // Handle preflight
        if (req.method === 'OPTIONS') {
            return res.status(204).end();
        }
        next();
    };
}
// ============================================
// REQUEST LOGGING
// ============================================
export function requestLogging(req, res, next) {
    const start = Date.now();
    const ip = getClientIp(req);
    res.on('finish', () => {
        const duration = Date.now() - start;
        const isError = res.statusCode >= 400;
        // Log all API requests and errors
        if (req.path.startsWith('/api/') || isError) {
            const logData = {
                method: req.method,
                path: req.path,
                status: res.statusCode,
                duration: `${duration}ms`,
                ip: ip.slice(0, 20), // Truncate for privacy
                userAgent: req.headers['user-agent']?.slice(0, 50)
            };
            if (isError) {
                console.error(`[REQUEST ERROR] ${JSON.stringify(logData)}`);
            }
            else {
                console.log(`[REQUEST] ${JSON.stringify(logData)}`);
            }
        }
        // Log security events for suspicious patterns
        if (res.statusCode === 401 || res.statusCode === 403) {
            securityMonitor.log({
                eventType: 'AUTH_FAILURE',
                severity: 'WARNING',
                ip,
                details: {
                    method: req.method,
                    path: req.path,
                    status: res.statusCode
                },
                statusCode: res.statusCode
            });
        }
    });
    next();
}
// ============================================
// ERROR HANDLING
// ============================================
export function errorHandler(err, req, res, _next) {
    const ip = getClientIp(req);
    // Log error
    console.error(`[ERROR] ${err.name}: ${err.message}`);
    console.error(err.stack);
    // Log to security monitor for investigation
    securityMonitor.log({
        eventType: 'SERVER_ERROR',
        severity: 'CRITICAL',
        ip,
        details: {
            error: err.name,
            message: err.message,
            path: req.path,
            method: req.method
        },
        statusCode: 500
    });
    // Don't leak error details in production
    const isDev = process.env.NODE_ENV !== 'production';
    res.status(500).json({
        error: 'Internal Server Error',
        ...(isDev && { message: err.message, stack: err.stack })
    });
}
// ============================================
// HEALTH CHECK
// ============================================
export function healthCheck(req, res) {
    const stats = securityMonitor.getStats();
    res.json({
        status: 'healthy',
        timestamp: new Date().toISOString(),
        version: process.env.npm_package_version || '1.2.0',
        security: {
            blockedIPs: stats.blockedIPs,
            suspiciousIPs: stats.suspiciousIPs,
            recentEvents: stats.totalEvents
        }
    });
}
//# sourceMappingURL=security.js.map