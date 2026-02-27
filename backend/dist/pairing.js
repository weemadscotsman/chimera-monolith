import crypto from "crypto";
import { db } from "./db.js";
import { broadcast } from "./server-twagbots.js";
export function createPairing() {
    const id = crypto.randomUUID();
    const destinationTag = Math.floor(100000 + Math.random() * 900000);
    const xrpAmount = 20000000; // drops (~$20)
    const expiresAt = Date.now() + 15 * 60 * 1000;
    db.prepare(`
    INSERT INTO pairings
    (id, xrp_amount, destination_tag, expires_at, status, created_at)
    VALUES (?, ?, ?, ?, 'WAITING_FOR_PAYMENT', ?)
  `).run(id, xrpAmount, destinationTag, expiresAt, Date.now());
    return { id, xrpAmount, destinationTag, expiresAt };
}
export function markPaid(pairId, txHash) {
    db.prepare(`
    UPDATE pairings
    SET status='PAID', tx_hash=?
    WHERE id=? AND status='WAITING_FOR_PAYMENT'
  `).run(txHash, pairId);
    broadcast({
        type: "PAIRING_PAID",
        pairId
    });
}
//# sourceMappingURL=pairing.js.map