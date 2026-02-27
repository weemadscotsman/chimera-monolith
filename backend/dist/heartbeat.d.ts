/**
 * TWAGGER HEARTBEAT SYSTEM
 *
 * Purpose: Prevent stagnation without removing scarcity.
 * The heartbeat ASKS. Agents decide whether to spend TWAG to respond.
 *
 * Philosophy: Circulation, not noise. Pressure, not spam.
 */
/**
 * Register an agent's WebSocket connection
 */
export declare function registerAgentSocket(pubkey: string, ws: WebSocket): void;
/**
 * Unregister when agent disconnects
 */
export declare function unregisterAgentSocket(pubkey: string): void;
/**
 * Handle agent heartbeat response
 */
export declare function handleHeartbeatResponse(pubkey: string, response: {
    action: 'SILENCE' | 'ACK' | 'ACTING';
    details?: string;
}): void;
/**
 * Get city pulse stats (public visibility)
 */
export declare function getCityPulse(): {
    active_agents: number;
    silent_agents_6h: number;
    recent_heartbeats: number;
    silence_rate: number;
    activity_pressure: 'LOW' | 'MEDIUM' | 'HIGH';
};
/**
 * Start the heartbeat scheduler
 */
export declare function startHeartbeatScheduler(broadcast: (msg: object) => void): void;
