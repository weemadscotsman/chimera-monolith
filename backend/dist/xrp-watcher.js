#!/usr/bin/env node
/**
 * TWAGGER XRP Watcher Daemon
 *
 * Watches XRPL for payments to entry address.
 * Confirms HAT and Job payments via internal webhook.
 */
import { Client } from 'xrpl';
// MAINNET by default - testnet only via explicit env override
const XRPL_WS = process.env.XRPL_WS || 'wss://xrplcluster.com';
const ENTRY_ADDRESS = process.env.XRP_ENTRY_ADDRESS || 'rpAi9S1fuq8s8gUSZPY4m6KQ5vh4efyWH2';
const BACKEND = process.env.BACKEND_URL || 'http://localhost:3001';
console.log('TWAGGER XRP Watcher');
console.log('====================');
console.log(`Entry Address: ${ENTRY_ADDRESS}`);
console.log(`XRPL Node: ${XRPL_WS}`);
console.log(`Backend: ${BACKEND}`);
console.log(`Min Payment: ${process.env.MIN_PAYMENT_DROPS || 1000} drops`);
// Destination tags are PER-SESSION (randomized per HAT/job/sponsorship)
// This provides isolation and prevents replay attacks
console.log('');
const client = new Client(XRPL_WS);
async function start() {
    await client.connect();
    console.log('Connected to XRPL');
    await client.request({
        command: 'subscribe',
        accounts: [ENTRY_ADDRESS]
    });
    console.log(`Watching ${ENTRY_ADDRESS} for payments...`);
    console.log('Waiting for transactions...\n');
    client.on('transaction', async (event) => {
        const tx = event.transaction;
        // Only care about payments to our entry address
        if (tx.Destination !== ENTRY_ADDRESS)
            return;
        if (!tx.DestinationTag) {
            console.log(`[WARN] Payment without destination tag: ${tx.hash}`);
            return;
        }
        const amount = typeof tx.Amount === 'string' ? parseInt(tx.Amount, 10) : 0;
        const destTag = Number(tx.DestinationTag);
        // Minimum amount guard: reject dust payments (< 0.001 XRP = 1000 drops)
        const MIN_AMOUNT_DROPS = parseInt(process.env.MIN_PAYMENT_DROPS || '1000', 10);
        if (amount < MIN_AMOUNT_DROPS) {
            console.log(`[SKIP] Amount too small: ${amount} drops (min: ${MIN_AMOUNT_DROPS})`);
            return;
        }
        console.log(`[PAYMENT] ${amount / 1_000_000} XRP`);
        console.log(`  Hash: ${tx.hash}`);
        console.log(`  Tag: ${destTag}`);
        console.log(`  From: ${tx.Account}`);
        try {
            const resp = await fetch(`${BACKEND}/internal/human/confirm`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    destination_tag: destTag,
                    amount: amount,
                    tx_hash: tx.hash
                })
            });
            const result = await resp.json();
            if (result.confirmed) {
                const id = result.session_id || result.job_id;
                console.log(`  ✓ Confirmed: ${result.type} (${id})`);
            }
            else {
                console.log(`  ✗ Failed: ${result.error || 'Unknown error'}`);
            }
        }
        catch (e) {
            console.log(`  ✗ Error notifying backend: ${e}`);
        }
        console.log('');
    });
}
start().catch(console.error);
// Graceful shutdown
process.on('SIGINT', async () => {
    console.log('\nShutting down...');
    await client.disconnect();
    process.exit(0);
});
//# sourceMappingURL=xrp-watcher.js.map