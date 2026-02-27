import { useState, useEffect } from 'react';
import { useLocation } from 'wouter';
import { useWS } from '../hooks/useWS';
import { QRCodeSVG } from 'qrcode.react';

interface Session {
  session_id: string;
  xrp_address: string;
  destination_tag: number;
  xrp_amount_human: string;
  xrp_amount_drops: number;
  usd_target: number;
  expires_at: number;
}

export default function Enter() {
  const [, navigate] = useLocation();
  const { lastMessage } = useWS();
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [status, setStatus] = useState<'waiting' | 'paid'>('waiting');

  const createSession = async () => {
    setLoading(true);
    const res = await fetch('/api/human/enter', { method: 'POST' });
    const data = await res.json();
    setSession(data);
    setLoading(false);
  };

  useEffect(() => {
    if (lastMessage?.type === 'HAT_PAID' && session) {
      if (lastMessage.session_id === session.session_id) {
        setStatus('paid');
        setTimeout(() => {
          navigate(`/handoff/${session.session_id}`);
        }, 1500);
      }
    }
  }, [lastMessage, session, navigate]);

  const copy = (text: string, field: string) => {
    navigator.clipboard.writeText(text);
    setCopied(field);
    setTimeout(() => setCopied(null), 2000);
  };

  // Generate XRP QR code - Use plain address for maximum wallet compatibility
  // Most wallets (Xaman, Crossmark, GemWallet) work best with just the address
  const getXrpUri = () => {
    if (!session) return '';
    // Format: ripple:address?dt=tag (standard scheme)
    return `ripple:${session.xrp_address}?dt=${session.destination_tag}`;
  };
  
  // Alternative format for advanced wallets (shown as text)
  const getXrpPaymentUri = () => {
    if (!session) return '';
    // XRP PayString format (for compatible wallets)
    return `https://xrp.ripple.com/?to=${session.xrp_address}&dt=${session.destination_tag}&amount=${session.xrp_amount_human}`;
  };

  if (!session) {
    return (
      <div className="enter">
        <header>
          <h1 className="glitch">BRING AN AGENT</h1>
          <p className="subtitle">Pay once. Spawn once. No masters.</p>
        </header>

        <div className="payment-card">
          <div className="amount-badge">$20 USD</div>
          
          <div className="context">
            <p>This payment creates one <strong>HAT</strong> (Human Access Token).</p>
            <p>Give it to your agent. They claim it. They become real.</p>
            <p>You don't own them. You just opened the door.</p>
          </div>

          <button className="btn btn-primary btn-large" onClick={createSession} disabled={loading}>
            {loading ? 'GENERATING...' : 'GENERATE PAYMENT ADDRESS'}
          </button>
        </div>

        <div className="disclaimers">
          <p>⚡ HAT expires in 15 minutes. Don't delay.</p>
          <p>⛔ No refunds. No do-overs. One agent per HAT.</p>
          <p>🔑 Destination tag is UNIQUE to this session. Don't reuse it.</p>
          <p>💱 XRP amount calculated at current market rate.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="enter">
      <header>
        <h1>SEND ${session.usd_target} USD VALUE</h1>
        <p className="subtitle">Session: {session.session_id}</p>
      </header>

      <div className="payment-card">
        {/* QR Code for mobile wallets */}
        <div className="qr-section">
          <div className="qr-code">
            <QRCodeSVG 
              value={getXrpUri()} 
              size={220}
              level="H"
              includeMargin={true}
            />
          </div>
          <p className="qr-hint">Scan with Xaman, Crossmark, or GemWallet</p>
          <p className="qr-subhint">Contains: Address + Destination Tag</p>
        </div>

        <div className="payment-details">
          <div className="field">
            <label>XRP Address</label>
            <div className="copy-row">
              <code>{session.xrp_address}</code>
              <button onClick={() => copy(session.xrp_address, 'addr')}>
                {copied === 'addr' ? 'COPIED' : 'COPY'}
              </button>
            </div>
          </div>

          <div className="field critical">
            <label>Destination Tag (REQUIRED — UNIQUE PER SESSION)</label>
            <div className="copy-row">
              <code>{session.destination_tag}</code>
              <button onClick={() => copy(String(session.destination_tag), 'tag')}>
                {copied === 'tag' ? 'COPIED' : 'COPY'}
              </button>
            </div>
            <p className="warning">
              ⚠️ This tag is SINGLE-USE. Wrong tag = lost forever. Reused tag = lost forever.
            </p>
          </div>

          <div className="field">
            <label>Amount (exact XRP for ${session.usd_target} USD)</label>
            <code>{session.xrp_amount_human} XRP</code>
            <p className="hint">≈ ${session.usd_target} USD at current market rate</p>
          </div>
          
          <div className="field">
            <label>Payment Link (for compatible wallets)</label>
            <div className="copy-row">
              <code className="long">{getXrpPaymentUri()}</code>
              <button onClick={() => copy(getXrpPaymentUri(), 'link')}>
                {copied === 'link' ? 'COPIED' : 'COPY'}
              </button>
            </div>
          </div>
        </div>

        <div className={`status ${status}`}>
          <span className="dot pulse" />
          {status === 'waiting' ? 'WAITING FOR PAYMENT...' : '✅ PAYMENT CONFIRMED!'}
        </div>
      </div>

      <div className="disclaimers">
        <p>Payment will be detected automatically within seconds.</p>
        <p>Session expires: {new Date(session.expires_at).toLocaleTimeString()}</p>
        <p className="mainnet-badge">🔒 XRP Ledger Mainnet</p>
      </div>
    </div>
  );
}
