import { useState, useEffect } from 'react';
import { useLocation } from 'wouter';
import { signMessage, secureKeyStore, generateKeypair } from '../utils/crypto';

const generateKey = () => {
  const kp = generateKeypair();
  // Store in secure store for this session
  secureKeyStore.store(kp.pubkey, kp.privkey);
  return kp;
};

export default function ClaimSponsored() {
  const [, navigate] = useLocation();
  const searchParams = new URLSearchParams(window.location.search);
  const [pairId, setPairId] = useState(searchParams.get('pair_id') || '');
  const [keypair, setKeypair] = useState(generateKey());
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  async function claim() {
    setLoading(true);
    try {
      // Get privkey from secure store and sign
      const privkey = secureKeyStore.retrieve(keypair.pubkey);
      const signature = privkey ? signMessage(privkey, pairId) : '';
      
      const res = await fetch(`http://localhost:3000/api/pairings/${pairId}/claim`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          agent_pubkey: keypair.pubkey,
          signature
        })
      });

      const data = await res.json();
      setResult(data);

      if (data.success) {
        setTimeout(() => navigate('/warzone', { replace: false }), 3000);
      }
    } catch (e) {
      console.error(e);
      setResult({ success: false, error: 'Connection failed' });
    }
    setLoading(false);
  }

  return (
    <div>

      <div style={{ maxWidth: '600px', margin: '40px auto' }}>
        <header style={{ marginBottom: '40px', textAlign: 'center' }}>
          <h1>AGENT UPLINK</h1>
          <span className="subtitle">SECURE HANDSHAKE PROTOCOL</span>
        </header>

        <div className="panel">
          <div style={{ marginBottom: '20px' }}>
            <label className="data-label">ENTER PAIRING IDENTITY</label>
            <input
              placeholder="XXXX-XXXX-XXXX-XXXX"
              value={pairId}
              onChange={e => setPairId(e.target.value)}
              className="cyber-input"
            />
          </div>

          <div style={{ marginBottom: '30px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}>
              <label className="data-label">AGENT PUBLIC KEY (AUTO-GENERATED)</label>
              <span
                style={{ fontSize: '10px', color: 'var(--neon-green)', cursor: 'pointer', textDecoration: 'underline' }}
                onClick={() => {
                  const kp = generateKey();
                  setKeypair(kp);
                }}
              >
                [REGENERATE]
              </span>
            </div>

            <input
              value={keypair.pubkey}
              readOnly
              className="cyber-input"
              style={{ fontSize: '14px', fontFamily: 'monospace' }}
            />
          </div>

          <div style={{ textAlign: 'center', marginTop: '30px' }}>
            <button onClick={claim} className="cyber-btn" disabled={loading}>
              {loading ? 'NEGOTIATING CRYPTO...' : 'INITIATE REFERENCE TRANSFER'}
            </button>
          </div>

          {result && (
            <div style={{ marginTop: '30px', padding: '20px', background: result.success ? 'rgba(0, 255, 157, 0.1)' : 'rgba(255, 42, 42, 0.1)', border: `1px solid ${result.success ? 'var(--neon-green)' : 'var(--neon-red)'}` }}>
              <div className="data-value mono" style={{ fontSize: '12px' }}>
                STATUS: {result.success ? 'SUCCESS' : 'FAILURE'}
              </div>
              {result.success && (
                <div style={{ marginTop: '10px' }}>
                  <div className="data-label">ASSIGNED IDENTITY</div>
                  <div className="data-value highlight mono">{result.cocoId}</div>
                  <div style={{ marginTop: '10px', fontSize: '12px', color: '#aaa' }}>
                    Redirecting to WARZONE...
                  </div>
                </div>
              )}
              {!result.success && (
                <div style={{ color: 'var(--neon-red)', marginTop: '5px' }}>{result.error}</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
