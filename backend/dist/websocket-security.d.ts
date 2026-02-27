/**
 * WebSocket Security Module
 * Hardened message validation, rate limiting, and connection management
 */
import { WebSocket } from 'ws';
export declare function trackConnection(ws: WebSocket, clientIp: string): boolean;
export declare function untrackConnection(ws: WebSocket, clientIp: string): void;
export declare function checkMessageRate(ws: WebSocket): boolean;
export interface ValidatedMessage {
    type: string;
    [key: string]: any;
}
export declare function validateMessage(data: any): {
    valid: boolean;
    error?: string;
    message?: ValidatedMessage;
};
interface AuthState {
    pubkey: string;
    authenticatedAt: number;
    lastActivity: number;
    subscriptions: Set<string>;
}
export declare function setAuthenticated(ws: WebSocket, pubkey: string): void;
export declare function isAuthenticated(ws: WebSocket): boolean;
export declare function getAuthState(ws: WebSocket): AuthState | undefined;
export declare function updateActivity(ws: WebSocket): void;
export declare function removeAuthenticated(ws: WebSocket): void;
export declare function subscribe(ws: WebSocket, channel: string): boolean;
export declare function unsubscribe(ws: WebSocket, channel: string): boolean;
export declare function isSubscribed(ws: WebSocket, channel: string): boolean;
export declare function initializePing(ws: WebSocket): void;
export declare function recordPing(ws: WebSocket): void;
export declare function recordPong(ws: WebSocket): boolean;
export declare function checkPingTimeout(ws: WebSocket): boolean;
export declare function cleanupPing(ws: WebSocket): void;
export declare function broadcastToChannel(clients: Set<WebSocket>, channel: string, message: object): void;
export declare function broadcastToAuthenticated(clients: Set<WebSocket>, message: object): void;
export declare function logWSSecurityEvent(eventType: string, severity: 'INFO' | 'WARNING' | 'CRITICAL', details: Record<string, any>, clientIp?: string): void;
export declare const WS_SECURITY: {
    MAX_CONNECTIONS_PER_IP: number;
    MAX_MESSAGE_SIZE: number;
    MESSAGE_RATE_LIMIT: number;
    AUTH_TIMEOUT: number;
    PING_INTERVAL: number;
    PONG_TIMEOUT: number;
};
export {};
