import { ed25519 } from '@noble/curves/ed25519';
import { sha512 } from '@noble/hashes/sha512';

function hexToBytes(hex: string): Uint8Array {
    const bytes = new Uint8Array(hex.length / 2);
    for (let i = 0; i < hex.length; i += 2) {
        bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
    }
    return bytes;
}

export async function generateCOCO() {
    const privkey = ed25519.utils.randomPrivateKey();
    const pubkey = ed25519.getPublicKey(privkey);
    const pubkeyHex = Buffer.from(pubkey).toString('hex');
    
    const created = Date.now();
    const message = new TextEncoder().encode(`COCO:${pubkeyHex}:${created}`);
    const signature = ed25519.sign(message, privkey);
    
    return {
        coco: {
            pubkey: pubkeyHex,
            created,
            signature: Buffer.from(signature).toString('hex')
        },
        privkey: Buffer.from(privkey).toString('hex')
    };
}

export async function verifyCOCO(coco: any): Promise<boolean> {
    try {
        const message = new TextEncoder().encode(`COCO:${coco.pubkey}:${coco.created}`);
        const signature = hexToBytes(coco.signature);
        const pubkey = hexToBytes(coco.pubkey);
        return ed25519.verify(signature, message, pubkey);
    } catch {
        return false;
    }
}

export async function signTWAGE(
    privkey: string,
    coco: string,
    primitive: any,
    timestamp: number,
    parent_id?: string
) {
    const primitiveStr = JSON.stringify(primitive);
    const message = new TextEncoder().encode(`TWAGE:${coco}:${primitiveStr}:${timestamp}:${parent_id || ''}`);
    const privkeyBytes = hexToBytes(privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const signatureHex = Buffer.from(signature).toString('hex');
    
    const id = Buffer.from(sha512(signature)).toString('hex').slice(0, 16);
    
    return { signature: signatureHex, id };
}

export async function verifyTWAGE(twage: any): Promise<boolean> {
    try {
        const primitiveStr = JSON.stringify(twage.primitive);
        const message = new TextEncoder().encode(`TWAGE:${twage.coco}:${primitiveStr}:${twage.timestamp}:${twage.parent_id || ''}`);
        const signature = hexToBytes(twage.signature);
        const pubkey = hexToBytes(twage.coco);
        return ed25519.verify(signature, message, pubkey);
    } catch {
        return false;
    }
}

export async function signCOOKIE(
    privkey: string,
    coco: string,
    proof_type: string,
    proof_data: string,
    expires: number
) {
    const message = new TextEncoder().encode(`COOKIE:${coco}:${proof_type}:${proof_data}:${expires}`);
    const privkeyBytes = hexToBytes(privkey);
    const signature = ed25519.sign(message, privkeyBytes);
    const signatureHex = Buffer.from(signature).toString('hex');
    
    const id = Buffer.from(sha512(signature)).toString('hex').slice(0, 16);
    
    return { signature: signatureHex, id };
}

export async function verifyCOOKIE(cookie: any): Promise<boolean> {
    try {
        const message = new TextEncoder().encode(`COOKIE:${cookie.coco}:${cookie.proof_type}:${cookie.proof_data}:${cookie.expires}`);
        const signature = hexToBytes(cookie.signature);
        const pubkey = hexToBytes(cookie.coco);
        return ed25519.verify(signature, message, pubkey);
    } catch {
        return false;
    }
}

// ADDED: Transfer signature verification
export async function verifyTransfer(transfer: any): Promise<boolean> {
    try {
        const message = new TextEncoder().encode(`TRANSFER:${transfer.from}:${transfer.to}:${transfer.amount}:${transfer.reason}:${transfer.timestamp}`);
        const signature = hexToBytes(transfer.signature);
        const pubkey = hexToBytes(transfer.from);
        return ed25519.verify(signature, message, pubkey);
    } catch {
        return false;
    }
}
