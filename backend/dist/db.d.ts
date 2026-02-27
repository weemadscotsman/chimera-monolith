import { DatabaseSync } from 'node:sqlite';
declare const db: DatabaseSync;
export declare function cleanupOldSignatures(): void;
export declare function markSignatureUsed(signature: string, pubkey: string, actionType: string): boolean;
export declare function logSecurityEvent(eventType: string, severity: 'INFO' | 'WARNING' | 'CRITICAL', details: Record<string, any>, req?: {
    ip?: string;
    headers?: {
        [key: string]: string | string[] | undefined;
    };
    path?: string;
    method?: string;
}, statusCode?: number, pubkey?: string): void;
export declare function getSecurityEvents(options?: {
    startTime?: number;
    endTime?: number;
    eventType?: string;
    severity?: string;
    pubkey?: string;
    limit?: number;
}): any[];
export declare function getSecurityStats(): {
    totalEvents24h: number;
    criticalEvents24h: number;
    failedAuthAttempts24h: number;
    uniqueAttackers24h: number;
};
export declare function getConfig(key: string): string;
export declare function getConfigInt(key: string): number;
export default db;
