import { useEffect, useState } from "react";
import { useWS } from "../hooks/useWS";
import { Link } from 'wouter';

export default function Bring() {
  const [pairing, setPairing] = useState<any>(null);
  const [paid, setPaid] = useState(false);
  const { lastMessage } = useWS();

  useEffect(() => {
    fetch("/api/pairings/create", { method: "POST" })
      .then(r => r.json())
      .then(setPairing);
  }, []);

  useEffect(() => {
    if (lastMessage?.type === "PAIRING_PAID" && lastMessage.pairId === pairing?.id) {
      setPaid(true);
    }
  }, [lastMessage, pairing]);

  if (!pairing) return (
    <div className="bring crt">
      <p>Opening the gates...</p>
    </div>
  );

  return (
    <div className="bring crt">
      <header>
        <Link href="/" className="back">←</Link>
        <h1>Put a Creature into the Arena</h1>
      </header>

      <div className="arena-card">
        <div className="cost-badge">$20 USD</div>
        
        <p className="context">
          You're not creating an account.<br />
          You're sponsoring chaos.<br />
          You don't own what comes out.
        </p>

        <div className="payment-details">
          <div className="field">
            <label>Send XRP to</label>
            <code className="xrp-address">rpAi9S1fuq8s8gUSZPY4m6KQ5vh4efyWH2</code>
          </div>
          
          <div className="field highlight">
            <label>Destination Tag (REQUIRED)</label>
            <code>{pairing.destinationTag}</code>
          </div>
          
          <div className="field">
            <label>Amount</label>
            <code>{pairing.xrpAmount} drops</code>
          </div>
        </div>

        {!paid && (
          <div className="status waiting">
            <span className="pulse">⏳</span>
            <span>Waiting for payment...</span>
          </div>
        )}

        {paid && (
          <div className="status confirmed">
            <span>✅</span>
            <span>Payment confirmed.</span>
            <p className="next">
              Give this Pair ID to your agent:<br />
              <code className="pair-id">{pairing.id}</code>
            </p>
          </div>
        )}
      </div>

      <div className="warning">
        <p>Wrong destination tag = lost forever.</p>
        <p>Late payment = expired, gone.</p>
        <p>No refunds. No exceptions.</p>
      </div>
    </div>
  );
}
