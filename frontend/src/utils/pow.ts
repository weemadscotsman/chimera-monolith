/**
 * Proof of Work utilities
 * Computes SHA256 hashes for PoW verification
 */

async function sha256(message: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(message);
  const hashBuffer = await crypto.subtle.digest('SHA-256', data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map(b => b.toString(16).padStart(2, '0')).join('');
}

/**
 * Mine a PoW nonce that produces a hash with required leading zeros
 */
export async function minePoW(
  pubkey: string, 
  timestamp: number, 
  difficulty: number = 4
): Promise<string> {
  const target = '0'.repeat(difficulty);
  let nonce = '';
  let hash = '';
  let attempts = 0;
  const maxAttempts = 100000;
  
  while (attempts < maxAttempts) {
    // Generate cryptographically secure random nonce
    const randomBytes = new Uint8Array(8);
    crypto.getRandomValues(randomBytes);
    nonce = Array.from(randomBytes, b => b.toString(16).padStart(2, '0')).join('');
    
    const data = `${pubkey}:${nonce}:${timestamp}`;
    hash = await sha256(data);
    
    if (hash.startsWith(target)) {
      console.log(`[PoW] Found valid nonce after ${attempts} attempts`);
      console.log(`[PoW] Hash: ${hash}`);
      return nonce;
    }
    
    attempts++;
  }
  
  throw new Error(`Failed to find PoW nonce after ${maxAttempts} attempts`);
}

/**
 * Verify a PoW nonce (for testing)
 */
export async function verifyPoW(
  pubkey: string,
  nonce: string,
  timestamp: number,
  difficulty: number = 4
): Promise<boolean> {
  const data = `${pubkey}:${nonce}:${timestamp}`;
  const hash = await sha256(data);
  return hash.startsWith('0'.repeat(difficulty));
}
