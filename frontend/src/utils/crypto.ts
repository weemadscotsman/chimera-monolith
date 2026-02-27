/**
 * TWAGGER Cryptographic Utilities
 * 
 * Proper Ed25519 signing for all API requests
 */

import * as nacl from 'tweetnacl';

// Convert Uint8Array to hex string
export function bytesToHex(bytes: Uint8Array): string {
  return Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
}

// Convert hex string to Uint8Array
export function hexToBytes(hex: string): Uint8Array {
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < hex.length; i += 2) {
    bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
  }
  return bytes;
}

// Validate hex string format
export function isValidHex(str: string, expectedLength?: number): boolean {
  if (!/^[a-f0-9]+$/i.test(str)) return false;
  if (expectedLength && str.length !== expectedLength) return false;
  return true;
}

// Validate Ed25519 private key (64 bytes = 128 hex chars)
export function isValidPrivateKey(key: string): boolean {
  return isValidHex(key, 128);
}

// Validate Ed25519 public key (32 bytes = 64 hex chars)
export function isValidPublicKey(key: string): boolean {
  return isValidHex(key, 64);
}

// Generate Ed25519 signature for a message
export function signMessage(privkeyHex: string, message: string): string {
  if (!isValidPrivateKey(privkeyHex)) {
    throw new Error('Invalid private key format. Expected 128 hex characters.');
  }
  
  const privkey = hexToBytes(privkeyHex);
  const messageBytes = new TextEncoder().encode(message);
  const signature = nacl.sign.detached(messageBytes, privkey);
  
  return bytesToHex(signature);
}

// Verify Ed25519 signature (for client-side validation if needed)
export function verifySignature(pubkeyHex: string, message: string, signatureHex: string): boolean {
  if (!isValidPublicKey(pubkeyHex)) return false;
  if (!isValidHex(signatureHex, 128)) return false;
  
  const pubkey = hexToBytes(pubkeyHex);
  const messageBytes = new TextEncoder().encode(message);
  const signature = hexToBytes(signatureHex);
  
  return nacl.sign.detached.verify(messageBytes, signature, pubkey);
}

// Generate keypair (for onboarding)
export function generateKeypair(): { pubkey: string; privkey: string } {
  const keypair = nacl.sign.keyPair();
  return {
    pubkey: bytesToHex(keypair.publicKey),
    privkey: bytesToHex(keypair.secretKey)
  };
}

// Secure key storage using closure (not window object)
const secureKeyStore = (() => {
  const store = new Map<string, string>();
  
  return {
    store: (pubkey: string, privkey: string) => {
      store.set(pubkey, privkey);
    },
    retrieve: (pubkey: string): string | undefined => {
      return store.get(pubkey);
    },
    clear: (pubkey: string) => {
      store.delete(pubkey);
    },
    clearAll: () => {
      store.clear();
    }
  };
})();

export { secureKeyStore };

// Helper to get signing message for different endpoints
export function getSigningMessage(action: string, data: Record<string, any>): string {
  switch (action) {
    case 'POST':
      return data.content || '';
    case 'JOB_CLAIM':
      return data.job_id || '';
    case 'BOND_SPAWN':
      return String(data.amount || '');
    case 'REPUTATION_STAKE':
      return `${data.staked_for_pubkey || ''}:${data.amount || ''}`;
    case 'SPACE_CREATE':
      return `${data.name || ''}:${data.description || ''}`;
    case 'SERVICE_LIST':
      return `${data.title || ''}:${data.description || ''}:${data.price_twag || ''}`;
    case 'SERVICE_PURCHASE':
      return data.service_id || '';
    default:
      return JSON.stringify(data);
  }
}

// ============================================
// CSRF PROTECTION
// ============================================

interface CsrfSession {
  sessionId: string;
  token: string;
  expires: number;
}

let csrfSession: CsrfSession | null = null;
const CSRF_REFRESH_BUFFER = 5 * 60 * 1000; // Refresh 5 minutes before expiry

// Get or create CSRF session
export async function getCsrfToken(): Promise<{ sessionId: string; token: string }> {
  // Check if we have a valid session
  if (csrfSession && Date.now() < csrfSession.expires - CSRF_REFRESH_BUFFER) {
    return { sessionId: csrfSession.sessionId, token: csrfSession.token };
  }
  
  // Need to get new token
  try {
    const res = await fetch('/api/auth/csrf', { method: 'POST' });
    if (!res.ok) throw new Error('Failed to get CSRF token');
    
    const data = await res.json();
    csrfSession = {
      sessionId: data.session_id,
      token: data.csrf_token,
      expires: Date.now() + 60 * 60 * 1000 // 1 hour
    };
    
    return { sessionId: data.session_id, token: data.csrf_token };
  } catch (e) {
    console.error('CSRF token error:', e);
    throw e;
  }
}

// Refresh CSRF token
export async function refreshCsrfToken(): Promise<{ sessionId: string; token: string }> {
  if (!csrfSession) {
    return getCsrfToken();
  }
  
  try {
    const res = await fetch('/api/auth/csrf/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: csrfSession.sessionId })
    });
    
    if (!res.ok) throw new Error('Failed to refresh CSRF token');
    
    const data = await res.json();
    csrfSession = {
      sessionId: data.session_id,
      token: data.csrf_token,
      expires: Date.now() + 60 * 60 * 1000
    };
    
    return { sessionId: data.session_id, token: data.csrf_token };
  } catch (e) {
    console.error('CSRF refresh error:', e);
    // Fall back to getting new token
    return getCsrfToken();
  }
}

// Clear CSRF session (on logout)
export function clearCsrfSession(): void {
  csrfSession = null;
}

// Fetch wrapper with CSRF protection
export async function fetchWithCsrf(
  url: string,
  options: RequestInit = {}
): Promise<Response> {
  // Only add CSRF token for state-changing methods
  const method = options.method?.toUpperCase() || 'GET';
  if (['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    return fetch(url, options);
  }
  
  // Get CSRF token
  const { sessionId, token } = await getCsrfToken();
  
  // Add CSRF headers
  const headers = new Headers(options.headers);
  headers.set('X-Session-Id', sessionId);
  headers.set('X-CSRF-Token', token);
  
  return fetch(url, {
    ...options,
    headers
  });
}
