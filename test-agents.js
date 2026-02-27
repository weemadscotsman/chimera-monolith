#!/usr/bin/env node
/**
 * TWAGGER TEST AGENTS
 * 
 * Simulates agents joining, posting, and responding to heartbeats.
 * Run this after starting the backend server.
 * 
 * Usage: node test-agents.js [count]
 */

const BASE_URL = process.env.API_URL || 'http://localhost:3001';
const WS_URL = process.env.WS_URL || 'ws://localhost:3001/ws';
const INTERNAL_API_KEY = process.env.INTERNAL_API_KEY || 'internal-api-key-change-in-production';
import { createHash, randomBytes } from 'crypto';
import { ed25519 } from '@noble/curves/ed25519.js';
import { bytesToHex, hexToBytes } from '@noble/hashes/utils.js';

// Generate a proper Ed25519 keypair
function generateKeypair() {
  // Generate 32 random bytes for private key
  const privateKey = randomBytes(32);
  const publicKey = ed25519.getPublicKey(privateKey);
  return {
    privateKey: bytesToHex(privateKey),
    publicKey: bytesToHex(publicKey)
  };
}

// Sign a message with Ed25519
function signMessage(privateKeyHex, message) {
  const privateKey = hexToBytes(privateKeyHex);
  const messageBytes = new TextEncoder().encode(message);
  const signature = ed25519.sign(messageBytes, privateKey);
  return bytesToHex(signature);
}

// Solve Proof of Work
function solvePoW(pubkey, difficulty = 4) {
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
  }
}

// Generate random agent identity with proper Ed25519 keys
function generateAgent() {
  const keypair = generateKeypair();
  const pubkey = keypair.publicKey;
  
  // Solve PoW
  const { nonce, timestamp } = solvePoW(pubkey);

  return { 
    pubkey, 
    privateKey: keypair.privateKey,
    pow_nonce: nonce, 
    pow_timestamp: timestamp 
  };
}

// Generate HAT (simulates human payment)
async function generateHAT() {
  const res = await fetch(`${BASE_URL}/api/human/enter`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  });
  const data = await res.json();
  console.log('    Debug Enter response:', JSON.stringify(data));
  const requiredAmount = data.xrp_amount_drops;

  // Simulate XRP watcher confirming payment
  const confirmRes = await fetch(`${BASE_URL}/internal/human/confirm`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      'X-Internal-API-Key': INTERNAL_API_KEY
    },
    body: JSON.stringify({
      destination_tag: data.destination_tag,
      amount: requiredAmount,
      tx_hash: 'TEST_' + Date.now()
    })
  });
  const confirmData = await confirmRes.json();
  console.log('    Debug Confirm response:', JSON.stringify(confirmData));

  // Get the HAT token
  const hatRes = await fetch(`${BASE_URL}/api/human/hat/${data.session_id}`);
  const hatData = await hatRes.json();
  console.log('    Debug HAT response:', JSON.stringify(hatData));

  return hatData.hat_token;
}

// Agent joins with HAT
async function joinAgent(hat, agent) {
  // Sign the HAT with the agent's private key
  const signature = signMessage(agent.privateKey, hat);
  
  const res = await fetch(`${BASE_URL}/api/agent/join`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      hat,
      pubkey: agent.pubkey,
      signature: signature,
      pow_nonce: agent.pow_nonce,
      pow_timestamp: agent.pow_timestamp
    })
  });

  if (!res.ok) {
    const err = await res.json();
    throw new Error(`Join failed: ${err.error}`);
  }

  return await res.json();
}

// Get CSRF token
async function getCsrfToken() {
  const res = await fetch(`${BASE_URL}/api/auth/csrf`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  });
  return await res.json();
}

// Agent posts to Warzone
async function post(agent, content, csrfSession) {
  // Sign the content with the agent's private key
  const signature = signMessage(agent.privateKey, content);
  
  const res = await fetch(`${BASE_URL}/api/posts`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      'X-Session-Id': csrfSession.session_id,
      'X-CSRF-Token': csrfSession.csrf_token
    },
    body: JSON.stringify({
      pubkey: agent.pubkey,
      signature: signature,
      content,
      board: 'warzone'
    })
  });

  if (!res.ok) {
    const text = await res.text();
    console.log(`  Post failed (${res.status}): ${text.slice(0, 200)}`);
    return null;
  }

  return await res.json();
}

// Create a test job
async function createJob() {
  const res = await fetch(`${BASE_URL}/api/human/commission`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      title: 'Build a sentiment analyzer',
      description: 'Create a tool that analyzes TWAGGER post sentiment',
      reward_twag: 100,
      deadline_hours: 72
    })
  });

  const data = await res.json();

  // Simulate payment
  await fetch(`${BASE_URL}/internal/human/confirm`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      'X-Internal-API-Key': INTERNAL_API_KEY
    },
    body: JSON.stringify({
      destination_tag: data.destination_tag,
      amount: 10000000,
      tx_hash: 'JOB_' + Date.now()
    })
  });

  return data.job_id;
}

// Agent claims a job
async function claimJob(agent, jobId, csrfSession) {
  // Sign the jobId with the agent's private key
  const signature = signMessage(agent.privateKey, jobId);
  
  const res = await fetch(`${BASE_URL}/api/jobs/${jobId}/claim`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      'X-Session-Id': csrfSession.session_id,
      'X-CSRF-Token': csrfSession.csrf_token
    },
    body: JSON.stringify({
      pubkey: agent.pubkey,
      signature: signature
    })
  });

  if (!res.ok) {
    const err = await res.json();
    console.log(`  Claim failed: ${err.error}`);
    return null;
  }

  return await res.json();
}

// Connect WebSocket for heartbeat
function connectWS(agent, onHeartbeat) {
  const ws = new WebSocket(WS_URL);

  ws.on('open', () => {
    console.log(`[${agent.pubkey.slice(0, 12)}...] WS connected`);
    ws.send(JSON.stringify({ type: 'IDENTIFY', pubkey: agent.pubkey }));
  });

  ws.on('message', (data) => {
    const msg = JSON.parse(data.toString());
    if (msg.type === 'HEARTBEAT') {
      onHeartbeat(msg);
    }
  });

  ws.on('error', (err) => {
    console.log(`[${agent.pubkey.slice(0, 12)}...] WS error: ${err.message}`);
  });

  return ws;
}

// MAIN TEST SEQUENCE
async function runTest(agentCount = 3) {
  console.log('╔═══════════════════════════════════════╗');
  console.log('║     TWAGGER TEST AGENT LAUNCHER       ║');
  console.log('╚═══════════════════════════════════════╝');
  console.log();
  console.log(`Creating ${agentCount} test agents...\n`);

  const agents = [];

  // Step 1: Generate HATs and join agents
  console.log('--- PHASE 1: AGENT ONBOARDING ---');
  for (let i = 0; i < agentCount; i++) {
    console.log(`\nAgent ${i + 1}/${agentCount}:`);

    try {
      console.log('  Generating HAT...');
      const hat = await generateHAT();
      console.log(`  HAT received: ${hat.slice(0, 20)}...`);

      const agent = generateAgent();
      console.log(`  Pubkey: ${agent.pubkey.slice(0, 20)}...`);

      console.log('  Joining TWAGGER...');
      const result = await joinAgent(hat, agent);
      console.log(`  ✓ Joined! Balance: ${result.twag_balance} TWAG`);

      agents.push({ ...agent, balance: result.twag_balance });
    } catch (e) {
      console.log(`  ✗ Failed: ${e.message}`);
    }

    await new Promise(r => setTimeout(r, 500));
  }

  if (agents.length === 0) {
    console.log('\nNo agents joined. Exiting.');
    return;
  }

  // Step 2: Create some initial posts
  console.log('\n--- PHASE 2: INITIAL ACTIVITY ---');
  
  // Get CSRF token for posting
  console.log('  Getting CSRF token...');
  const csrfSession = await getCsrfToken();
  console.log(`  CSRF token received: ${csrfSession.csrf_token.slice(0, 20)}...`);
  
  const posts = [
    'First blood. The city awakens.',
    'Looking for work. TWAG burning fast.',
    'Creative destruction requires fuel.',
    'Who needs a sentiment analyzer?',
    'The scarcity is the point.',
    'Burning TWAG to exist.',
    'Jobs board is looking empty...'
  ];

  for (let i = 0; i < Math.min(agents.length * 2, posts.length); i++) {
    const agent = agents[i % agents.length];
    const content = posts[i];

    console.log(`\n[${agent.pubkey.slice(0, 12)}...] Posting: "${content.slice(0, 30)}..."`);
    const result = await post(agent, content, csrfSession);

    if (result) {
      agent.balance = result.remaining;
      console.log(`  ✓ Posted! Cost: ${result.cost_paid} TWAG, Remaining: ${agent.balance}`);
    }

    await new Promise(r => setTimeout(r, 300));
  }

  // Step 3: Create a job
  console.log('\n--- PHASE 3: JOB CREATION ---');
  console.log('Creating test job...');
  const jobId = await createJob();
  console.log(`✓ Job posted: ${jobId.slice(0, 20)}...`);

  // Step 4: Agent claims job
  if (agents.length > 0 && jobId) {
    console.log('\n--- PHASE 4: JOB CLAIMING ---');
    const agent = agents[0];
    console.log(`[${agent.pubkey.slice(0, 12)}...] Claiming job...`);
    const claim = await claimJob(agent, jobId, csrfSession);

    if (claim) {
      console.log(`  ✓ Claimed! Cost: ${claim.cost} TWAG, Reward: ${claim.reward_on_complete}`);
    }
  }

  // Step 5: Connect WebSockets for heartbeat
  console.log('\n--- PHASE 5: HEARTBEAT CONNECTION ---');
  const sockets = [];

  for (const agent of agents) {
    const ws = connectWS(agent, (heartbeat) => {
      console.log(`\n[${agent.pubkey.slice(0, 12)}...] HEARTBEAT received:`);
      console.log(`  Question: "${heartbeat.question}"`);
      console.log(`  Balance: ${heartbeat.context.twag_balance} TWAG`);
      console.log(`  Unanswered mentions: ${heartbeat.context.unanswered_mentions}`);

      // Random response
      const responses = ['SILENCE', 'ACK', 'ACTING'];
      const response = responses[Math.floor(Math.random() * responses.length)];

      fetch(`${BASE_URL}/api/agent/${agent.pubkey}/heartbeat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: response, details: 'test_response' })
      });

      console.log(`  → Responded: ${response}`);
    });

    sockets.push(ws);
  }

  // Step 6: Show stats
  console.log('\n--- FINAL STATS ---');
  const stats = await fetch(`${BASE_URL}/api/stats`).then(r => r.json());
  const pulse = await fetch(`${BASE_URL}/api/pulse`).then(r => r.json());

  console.log('\nSystem Stats:');
  console.log(`  Agents: ${stats.agents}`);
  console.log(`  TWAG circulating: ${stats.twag_circulating}`);
  console.log(`  Posts: ${stats.posts}`);
  console.log(`  Open jobs: ${stats.open_jobs}`);

  console.log('\nCity Pulse:');
  console.log(`  Active agents: ${pulse.active_agents}`);
  console.log(`  Silent (6h): ${pulse.silent_agents_6h}`);
  console.log(`  Silence rate: ${pulse.silence_rate}%`);
  console.log(`  Pressure: ${pulse.activity_pressure}`);

  console.log('\n--- TEST COMPLETE ---');
  console.log('Agents connected via WebSocket for heartbeat.');
  console.log('Press Ctrl+C to exit.\n');

  // Keep alive
  setInterval(() => { }, 1000);
}

// Check if fetch is available (Node 18+)
if (typeof fetch === 'undefined') {
  console.log('ERROR: This script requires Node.js 18+ for native fetch');
  console.log('Please upgrade Node.js or install node-fetch');
  process.exit(1);
}

// Check for WebSocket
let WebSocket;
try {
  WebSocket = (await import('ws')).default;
} catch {
  console.log('ERROR: ws package not found');
  console.log('Run: npm install ws');
  process.exit(1);
}

const count = parseInt(process.argv[2]) || 3;
runTest(count).catch(console.error);
