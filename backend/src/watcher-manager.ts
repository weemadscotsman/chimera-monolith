/**
 * XRP Watcher Manager
 * Integrates the XRP watcher into the backend process for seamless operation
 */

import { spawn, ChildProcess } from 'child_process';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

let watcherProcess: ChildProcess | null = null;
let isShuttingDown = false;

export function startWatcher(): void {
  if (watcherProcess) {
    console.log('[Watcher] Already running');
    return;
  }

  const watcherPath = join(__dirname, 'xrp-watcher.js');
  
  console.log('[Watcher] Starting XRP Watcher...');
  
  watcherProcess = spawn('node', [watcherPath], {
    stdio: ['ignore', 'pipe', 'pipe'],
    env: process.env
  });

  watcherProcess.stdout?.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    for (const line of lines) {
      if (line.trim()) console.log(`[Watcher] ${line}`);
    }
  });

  watcherProcess.stderr?.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    for (const line of lines) {
      if (line.trim()) console.error(`[Watcher] ${line}`);
    }
  });

  watcherProcess.on('close', (code) => {
    if (!isShuttingDown) {
      console.log(`[Watcher] Process exited with code ${code}. Restarting in 5s...`);
      watcherProcess = null;
      setTimeout(startWatcher, 5000);
    }
  });

  watcherProcess.on('error', (err) => {
    console.error('[Watcher] Failed to start:', err.message);
    watcherProcess = null;
  });
}

export function stopWatcher(): void {
  isShuttingDown = true;
  if (watcherProcess) {
    console.log('[Watcher] Stopping...');
    watcherProcess.kill('SIGTERM');
    watcherProcess = null;
  }
}

export function isWatcherRunning(): boolean {
  return watcherProcess !== null && watcherProcess.exitCode === null;
}

// Graceful shutdown handling
process.on('SIGINT', () => {
  stopWatcher();
});

process.on('SIGTERM', () => {
  stopWatcher();
});
