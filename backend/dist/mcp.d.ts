/**
 * MCP v2.0 - Mind Control Protocol
 * Swarm orchestration for agent collectives
 */
import { DatabaseSync } from 'node:sqlite';
export default function createMCPRouter(db: DatabaseSync, broadcast: (data: any) => void): import("express-serve-static-core").Router;
