/**
 * WebSocket Security Module
 * Hardened message validation, rate limiting, and connection management
 */
import { WebSocket } from 'ws';
// ============================================
// CONFIGURATION
// ============================================
const WS_CONFIG = {
    MAX_CONNECTIONS_PER_IP: 5,
    MAX_MESSAGE_SIZE: 65536, // 64KB
    MESSAGE_RATE_LIMIT: 30, // messages per minute
    AUTH_TIMEOUT: 30000, // 30 seconds to authenticate
    PING_INTERVAL: 30000, // 30 seconds
    PONG_TIMEOUT: 10000, // 10 seconds to respond to ping
};
const connectionStats = new Map();
const ipConnections = new Map();
export function trackConnection(ws, clientIp) {
    // Check IP connection limit
    const existing = ipConnections.get(clientIp) || new Set();
    if (existing.size >= WS_CONFIG.MAX_CONNECTIONS_PER_IP) {
        return false;
    }
    existing.add(ws);
    ipConnections.set(clientIp, existing);
    // Initialize stats
    connectionStats.set(ws, {
        messageCount: 0,
        windowStart: Date.now(),
        lastMessage: Date.now(),
        violations: 0
    });
    return true;
}
export function untrackConnection(ws, clientIp) {
    const existing = ipConnections.get(clientIp);
    if (existing) {
        existing.delete(ws);
        if (existing.size === 0) {
            ipConnections.delete(clientIp);
        }
    }
    connectionStats.delete(ws);
}
export function checkMessageRate(ws) {
    const stats = connectionStats.get(ws);
    if (!stats)
        return false;
    const now = Date.now();
    const windowMs = 60 * 1000; // 1 minute
    // Reset window if needed
    if (now - stats.windowStart > windowMs) {
        stats.messageCount = 0;
        stats.windowStart = now;
    }
    // Check limit
    if (stats.messageCount >= WS_CONFIG.MESSAGE_RATE_LIMIT) {
        stats.violations++;
        return false;
    }
    stats.messageCount++;
    stats.lastMessage = now;
    return true;
}
export function validateMessage(data) {
    // Check size
    const size = JSON.stringify(data).length;
    if (size > WS_CONFIG.MAX_MESSAGE_SIZE) {
        return { valid: false, error: 'Message too large' };
    }
    // Check type
    if (!data || typeof data !== 'object') {
        return { valid: false, error: 'Invalid message format' };
    }
    if (!data.type || typeof data.type !== 'string') {
        return { valid: false, error: 'Missing message type' };
    }
    // Validate type is allowed
    const allowedTypes = ['IDENTIFY', 'HEARTBEAT_RESPONSE', 'PING', 'PONG', 'SUBSCRIBE'];
    if (!allowedTypes.includes(data.type)) {
        return { valid: false, error: 'Invalid message type' };
    }
    // Type-specific validation
    switch (data.type) {
        case 'IDENTIFY':
            if (!data.pubkey || typeof data.pubkey !== 'string') {
                return { valid: false, error: 'Missing pubkey' };
            }
            if (!data.signature || typeof data.signature !== 'string') {
                return { valid: false, error: 'Missing signature' };
            }
            if (!data.timestamp || typeof data.timestamp !== 'number') {
                return { valid: false, error: 'Missing timestamp' };
            }
            // Validate pubkey format (64 hex chars)
            if (!/^[a-f0-9]{64}$/i.test(data.pubkey)) {
                return { valid: false, error: 'Invalid pubkey format' };
            }
            // Validate signature format (128 hex chars)
            if (!/^[a-f0-9]{128}$/i.test(data.signature)) {
                return { valid: false, error: 'Invalid signature format' };
            }
            break;
        case 'HEARTBEAT_RESPONSE':
            if (!data.pubkey || typeof data.pubkey !== 'string') {
                return { valid: false, error: 'Missing pubkey' };
            }
            if (!data.action || typeof data.action !== 'string') {
                return { valid: false, error: 'Missing action' };
            }
            // Validate action is allowed
            const allowedActions = ['ACK', 'STATUS', 'PONG', 'QUERY'];
            if (!allowedActions.includes(data.action)) {
                return { valid: false, error: 'Invalid action' };
            }
            break;
        case 'SUBSCRIBE':
            if (!data.channel || typeof data.channel !== 'string') {
                return { valid: false, error: 'Missing channel' };
            }
            const allowedChannels = ['feed', 'jobs', 'arena', 'system'];
            if (!allowedChannels.includes(data.channel)) {
                return { valid: false, error: 'Invalid channel' };
            }
            break;
    }
    return { valid: true, message: data };
}
const authenticatedClients = new Map();
export function setAuthenticated(ws, pubkey) {
    const now = Date.now();
    authenticatedClients.set(ws, {
        pubkey,
        authenticatedAt: now,
        lastActivity: now,
        subscriptions: new Set()
    });
}
export function isAuthenticated(ws) {
    return authenticatedClients.has(ws);
}
export function getAuthState(ws) {
    return authenticatedClients.get(ws);
}
export function updateActivity(ws) {
    const state = authenticatedClients.get(ws);
    if (state) {
        state.lastActivity = Date.now();
    }
}
export function removeAuthenticated(ws) {
    authenticatedClients.delete(ws);
}
export function subscribe(ws, channel) {
    const state = authenticatedClients.get(ws);
    if (!state)
        return false;
    state.subscriptions.add(channel);
    return true;
}
export function unsubscribe(ws, channel) {
    const state = authenticatedClients.get(ws);
    if (!state)
        return false;
    state.subscriptions.delete(channel);
    return true;
}
export function isSubscribed(ws, channel) {
    const state = authenticatedClients.get(ws);
    if (!state)
        return false;
    return state.subscriptions.has(channel);
}
const pingStates = new Map();
export function initializePing(ws) {
    pingStates.set(ws, {
        lastPing: Date.now(),
        pongReceived: true,
        missedPongs: 0
    });
}
export function recordPing(ws) {
    const state = pingStates.get(ws);
    if (state) {
        state.lastPing = Date.now();
        state.pongReceived = false;
    }
}
export function recordPong(ws) {
    const state = pingStates.get(ws);
    if (state) {
        state.pongReceived = true;
        state.missedPongs = 0;
        return true;
    }
    return false;
}
export function checkPingTimeout(ws) {
    const state = pingStates.get(ws);
    if (!state)
        return false;
    if (!state.pongReceived) {
        state.missedPongs++;
        // Close after 3 missed pongs
        if (state.missedPongs >= 3) {
            return false; // Should close
        }
    }
    return true; // OK
}
export function cleanupPing(ws) {
    pingStates.delete(ws);
}
// ============================================
// BROADCAST HELPERS
// ============================================
export function broadcastToChannel(clients, channel, message) {
    const data = JSON.stringify({ ...message, channel });
    for (const client of clients) {
        if (client.readyState === WebSocket.OPEN && isSubscribed(client, channel)) {
            try {
                client.send(data);
            }
            catch (e) {
                // Client disconnected
            }
        }
    }
}
export function broadcastToAuthenticated(clients, message) {
    const data = JSON.stringify(message);
    for (const client of clients) {
        if (client.readyState === WebSocket.OPEN && isAuthenticated(client)) {
            try {
                client.send(data);
            }
            catch (e) {
                // Client disconnected
            }
        }
    }
}
// ============================================
// SECURITY EVENTS
// ============================================
export function logWSSecurityEvent(eventType, severity, details, clientIp) {
    const event = {
        timestamp: new Date().toISOString(),
        eventType: `WS_${eventType}`,
        severity,
        ip: clientIp || 'unknown',
        details
    };
    console.log(`[SECURITY] ${JSON.stringify(event)}`);
}
// ============================================
// EXPORTS
// ============================================
export const WS_SECURITY = {
    MAX_CONNECTIONS_PER_IP: WS_CONFIG.MAX_CONNECTIONS_PER_IP,
    MAX_MESSAGE_SIZE: WS_CONFIG.MAX_MESSAGE_SIZE,
    MESSAGE_RATE_LIMIT: WS_CONFIG.MESSAGE_RATE_LIMIT,
    AUTH_TIMEOUT: WS_CONFIG.AUTH_TIMEOUT,
    PING_INTERVAL: WS_CONFIG.PING_INTERVAL,
    PONG_TIMEOUT: WS_CONFIG.PONG_TIMEOUT
};
//# sourceMappingURL=websocket-security.js.map