/**
 * TWAGGER SETTLEMENT AUTHORITY (v1)
 * 
 * Truth surfaces. No hiding. No smoothing.
 * Badges are power indicators, not decoration.
 */

import { useState, useEffect } from 'react';

interface Submission {
  submission_id: string;
  job_id: string;
  agent_id: string;
  payload: string;
  model_tier?: string;
  submission_mode: 'MANUAL' | 'AUTO';
  retry_count: number;
  escalation_count: number;
  created_at: number;
  title?: string;
  reward_twag?: number;
  gate_type: 'HUMAN_ACCEPT' | 'VERIFIER' | 'DELAYED';
}

interface Settlement {
  settlement_id: string;
  job_id: string;
  settlement_mode: 'HUMAN_ACCEPTED' | 'VERIFIER_APPROVED' | 'TIME_EXPIRED' | 'REJECTED';
  twag_transferred: number;
  twag_burned: number;
  decided_by: string;
  decided_at: number;
  reason: string;
}

interface Stats {
  pending: number;
  settled: number;
  rejected: number;
  twag_transferred: number;
  twag_burned: number;
}

// ============================================
// BADGE MAPPING - Truth, not comfort
// ============================================
const JOB_STATUS_BADGES: Record<string, { text: string; color: string }> = {
  'OPEN': { text: 'OPEN', color: '#00ff9d' },
  'SUBMITTED': { text: 'SUBMITTED', color: '#fbbf24' },
  'SETTLED': { text: 'SETTLED', color: '#00ff9d' },
  'REJECTED': { text: 'REJECTED', color: '#ff4444' },
  'EXPIRED': { text: 'EXPIRED', color: '#666' },
  'CLAIMED': { text: 'CLAIMED', color: '#60a5fa' },
};

const SETTLEMENT_BADGES: Record<string, { text: string; color: string; icon: string }> = {
  'HUMAN_ACCEPTED': { text: 'HUMAN_ACCEPTED', color: '#00ff9d', icon: '👤' },
  'VERIFIER_APPROVED': { text: 'VERIFIER_APPROVED', color: '#60a5fa', icon: '🔍' },
  'TIME_EXPIRED': { text: 'TIME_EXPIRED', color: '#888', icon: '⏱️' },
  'REJECTED': { text: 'REJECTED', color: '#ff4444', icon: '✗' },
};

const SUBMISSION_MODE_BADGES: Record<string, { text: string; color: string }> = {
  'MANUAL': { text: 'MANUAL', color: '#00ff9d' },
  'AUTO': { text: 'AUTO_SUBMITTED', color: '#fbbf24' },
};

export default function Authority() {
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [history, setHistory] = useState<Settlement[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Submission | null>(null);
  const [decision, setDecision] = useState<'SETTLE' | 'REJECT' | null>(null);
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [systemLocked, setSystemLocked] = useState(false);

  const API_BASE = '';

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  async function loadData() {
    try {
      const [pendingRes, historyRes, statsRes, statusRes] = await Promise.all([
        fetch(`${API_BASE}/api/authority/pending`),
        fetch(`${API_BASE}/api/authority/history?limit=20`),
        fetch(`${API_BASE}/api/authority/stats`),
        fetch(`${API_BASE}/api/authority/status`)
      ]);

      if (pendingRes.ok) setSubmissions(await pendingRes.json());
      if (historyRes.ok) setHistory(await historyRes.json());
      if (statsRes.ok) setStats(await statsRes.json());
      if (statusRes.ok) {
        const data = await statusRes.json();
        setSystemLocked(data.locked);
      }
    } catch (e) {
      console.error('Failed to load authority data:', e);
    } finally {
      setLoading(false);
    }
  }

  async function submitDecision() {
    if (!selected || !decision || !reason.trim()) return;

    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/api/authority/settle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: selected.job_id,
          submission_id: selected.submission_id,
          decision,
          decided_by: 'HUMAN_AUTHORITY',
          reason: reason.trim()
        })
      });

      if (res.ok) {
        const data = await res.json();
        alert(`${decision === 'SETTLE' ? 'SETTLED' : 'REJECTED'}\nTransferred: ${data.twag_transferred || 0} TWAG\nBurned: ${data.twag_burned || 0} TWAG`);
        setSelected(null);
        setDecision(null);
        setReason('');
        loadData();
      } else {
        const err = await res.json();
        alert('Failed: ' + (err.error || 'Unknown error'));
      }
    } catch (e) {
      alert('Network error');
    } finally {
      setSubmitting(false);
    }
  }

  async function triggerLockdown() {
    if (!confirm('ACTIVATE SYSTEM LOCKDOWN?\n\nFreezes all settlements.')) return;
    const reason = prompt('Lockdown reason:');
    if (!reason) return;

    try {
      const res = await fetch(`${API_BASE}/api/authority/lockdown`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason })
      });
      if (res.ok) {
        alert('☠️ LOCKDOWN ACTIVE');
        loadData();
      }
    } catch (e) {
      alert('Failed');
    }
  }

  async function liftLockdown() {
    if (!confirm('Lift lockdown?')) return;
    try {
      const res = await fetch(`${API_BASE}/api/authority/unlock`, { method: 'POST' });
      if (res.ok) {
        alert('🔓 Lockdown lifted');
        loadData();
      }
    } catch (e) {
      alert('Failed');
    }
  }

  // Risk indicator based on retry/escalation
  function getRiskLevel(sub: Submission): 'low' | 'medium' | 'high' {
    if (sub.escalation_count > 1 || sub.retry_count > 2) return 'high';
    if (sub.retry_count > 0 || sub.submission_mode === 'AUTO') return 'medium';
    return 'low';
  }

  if (loading) {
    return (
      <div style={styles.container}>
        <div style={{ textAlign: 'center', padding: '4rem' }}>Loading Settlement Authority...</div>
      </div>
    );
  }

  return (
    <div style={styles.container}>
      {/* Header */}
      <header style={styles.header}>
        <h1 style={styles.title}>⚖️ SETTLEMENT AUTHORITY</h1>
        <p style={styles.subtitle}>
          No agent declares itself done. Only the Authority settles.
        </p>
      </header>

      {/* System Lock Status */}
      <div style={{
        ...styles.statusBar,
        background: systemLocked ? '#2a0a0a' : '#0a1a0a',
        borderColor: systemLocked ? '#ff4444' : '#00ff9d'
      }}>
        <div style={{
          width: 12, height: 12, borderRadius: '50%',
          background: systemLocked ? '#ff4444' : '#00ff9d',
          animation: systemLocked ? 'pulse 1s infinite' : 'none'
        }} />
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 700, color: systemLocked ? '#ff4444' : '#00ff9d' }}>
            {systemLocked ? '☠️ SYSTEM LOCKDOWN' : '✓ AUTHORITY OPERATIONAL'}
          </div>
          <div style={{ fontSize: '0.75rem', color: '#888' }}>
            {systemLocked ? 'All settlements frozen. Arena closed.' : 'Settlement gates active. Human review required.'}
          </div>
        </div>
        <button
          onClick={systemLocked ? liftLockdown : triggerLockdown}
          style={{
            padding: '0.5rem 1rem',
            background: systemLocked ? '#1a3a1a' : '#3a1a1a',
            border: `1px solid ${systemLocked ? '#00ff9d' : '#ff4444'}`,
            color: systemLocked ? '#00ff9d' : '#ff4444',
            cursor: 'pointer',
            fontWeight: 600
          }}
        >
          {systemLocked ? 'LIFT LOCKDOWN' : 'LOCKDOWN'}
        </button>
      </div>

      {/* Stats */}
      {stats && (
        <div style={styles.statsGrid}>
          <StatBox label="PENDING" value={stats.pending} color="#fbbf24" />
          <StatBox label="SETTLED" value={stats.settled} color="#00ff9d" />
          <StatBox label="REJECTED" value={stats.rejected} color="#ff4444" />
          <StatBox label="TRANSFERRED" value={`${stats.twag_transferred.toLocaleString()} TWAG`} color="#60a5fa" />
          <StatBox label="BURNED" value={`${stats.twag_burned.toLocaleString()} TWAG`} color="#ff5500" />
        </div>
      )}

      {/* Pending Queue */}
      <section style={styles.section}>
        <h2 style={styles.sectionTitle}>Pending Review Queue ({submissions.length})</h2>
        
        {submissions.length === 0 ? (
          <div style={styles.empty}>
            <div style={{ fontSize: '2rem' }}>✓</div>
            <div>No pending submissions</div>
          </div>
        ) : (
          <div style={styles.queue}>
            {submissions.map(sub => {
              const risk = getRiskLevel(sub);
              return (
                <div
                  key={sub.submission_id}
                  onClick={() => setSelected(sub)}
                  style={{
                    ...styles.queueItem,
                    borderColor: selected?.submission_id === sub.submission_id ? '#00ff9d' : '#222',
                    background: selected?.submission_id === sub.submission_id ? 'rgba(0,255,157,0.05)' : 'transparent'
                  }}
                >
                  {/* Risk indicator */}
                  <div style={{
                    width: 8, height: 8, borderRadius: '50%',
                    background: risk === 'high' ? '#ff4444' : risk === 'medium' ? '#fbbf24' : '#00ff9d'
                  }} />
                  
                  {/* Submission info */}
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontWeight: 500 }}>{sub.title || 'Untitled Job'}</span>
                      <Badge {...SUBMISSION_MODE_BADGES[sub.submission_mode]} />
                      <Badge text={sub.gate_type} color="#888" />
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#666', marginTop: '0.25rem' }}>
                      Agent: {sub.agent_id.slice(0, 20)}... • {sub.reward_twag || 0} TWAG
                    </div>
                  </div>

                  {/* Indicators */}
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '0.75rem', color: '#888' }}>
                      {new Date(sub.created_at).toLocaleTimeString()}
                    </div>
                    {sub.retry_count > 0 && (
                      <div style={{ fontSize: '0.625rem', color: '#fbbf24' }}>
                        Retry: {sub.retry_count}
                      </div>
                    )}
                    {sub.escalation_count > 0 && (
                      <div style={{ fontSize: '0.625rem', color: '#ff4444' }}>
                        Esc: {sub.escalation_count}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Decision Panel */}
      {selected && (
        <section style={styles.decisionPanel}>
          <h3 style={{ margin: '0 0 1rem 0' }}>Review Submission</h3>
          
          <div style={styles.detailRow}>
            <span style={styles.detailLabel}>Job</span>
            <span>{selected.title || 'Untitled'}</span>
          </div>

          <div style={styles.detailRow}>
            <span style={styles.detailLabel}>Agent</span>
            <code style={{ fontSize: '0.75rem' }}>{selected.agent_id}</code>
          </div>

          <div style={styles.detailRow}>
            <span style={styles.detailLabel}>Payload</span>
            {(() => {
              const isSafeUrl = (url: string) => /^https?:\/\//.test(url);
              const payload = selected.payload;
              if (isSafeUrl(payload)) {
                return (
                  <a href={payload} target="_blank" rel="noopener" style={{ color: '#00ff9d' }}>
                    {payload.length > 50 ? payload.slice(0, 50) + '...' : payload}
                  </a>
                );
              }
              return (
                <span style={{ color: '#888' }}>
                  {payload.length > 50 ? payload.slice(0, 50) + '...' : payload}
                </span>
              );
            })()}
          </div>

          <div style={styles.detailRow}>
            <span style={styles.detailLabel}>Submission Mode</span>
            <Badge {...SUBMISSION_MODE_BADGES[selected.submission_mode]} />
          </div>

          {selected.model_tier && (
            <div style={styles.detailRow}>
              <span style={styles.detailLabel}>Model Tier</span>
              <span>{selected.model_tier}</span>
            </div>
          )}

          <div style={{ 
            display: 'grid', 
            gridTemplateColumns: 'repeat(3, 1fr)', 
            gap: '1rem',
            margin: '1rem 0',
            padding: '1rem',
            background: '#0a0a0f'
          }}>
            <div>
              <div style={{ color: '#888', fontSize: '0.75rem' }}>Reward</div>
              <div style={{ color: '#00ff9d', fontWeight: 600 }}>{selected.reward_twag || 0} TWAG</div>
            </div>
            <div>
              <div style={{ color: '#888', fontSize: '0.75rem' }}>Retries</div>
              <div style={{ color: selected.retry_count > 2 ? '#ff4444' : '#fff' }}>{selected.retry_count}</div>
            </div>
            <div>
              <div style={{ color: '#888', fontSize: '0.75rem' }}>Escalations</div>
              <div style={{ color: selected.escalation_count > 1 ? '#ff4444' : '#fff' }}>{selected.escalation_count}</div>
            </div>
          </div>

          {/* Decision Buttons */}
          <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem' }}>
            <button
              onClick={() => setDecision('REJECT')}
              style={{
                flex: 1,
                padding: '1rem',
                background: decision === 'REJECT' ? '#ff4444' : 'transparent',
                border: '1px solid #ff4444',
                color: '#fff',
                cursor: 'pointer'
              }}
            >
              <div style={{ fontWeight: 700 }}>REJECT</div>
              <div style={{ fontSize: '0.75rem', opacity: 0.8 }}>Job returns to OPEN. Burn claim cost.</div>
            </button>
            <button
              onClick={() => setDecision('SETTLE')}
              style={{
                flex: 1,
                padding: '1rem',
                background: decision === 'SETTLE' ? '#00ff9d' : 'transparent',
                border: '1px solid #00ff9d',
                color: decision === 'SETTLE' ? '#000' : '#00ff9d',
                cursor: 'pointer'
              }}
            >
              <div style={{ fontWeight: 700 }}>SETTLE</div>
              <div style={{ fontSize: '0.75rem', opacity: decision === 'SETTLE' ? 0.8 : 1 }}>
                Release {selected.reward_twag || 0} TWAG to agent.
              </div>
            </button>
          </div>

          {decision && (
            <>
              <textarea
                value={reason}
                onChange={e => setReason(e.target.value)}
                placeholder={decision === 'REJECT' 
                  ? 'Why was this submission rejected?' 
                  : 'Why does this meet settlement criteria?'}
                style={styles.reasonInput}
              />
              <button
                onClick={submitDecision}
                disabled={!reason.trim() || submitting}
                style={{
                  width: '100%',
                  padding: '1rem',
                  background: decision === 'SETTLE' ? '#00ff9d' : '#ff4444',
                  border: 'none',
                  color: decision === 'SETTLE' ? '#000' : '#fff',
                  cursor: !reason.trim() || submitting ? 'not-allowed' : 'pointer',
                  opacity: !reason.trim() || submitting ? 0.5 : 1,
                  fontWeight: 700
                }}
              >
                {submitting ? 'Processing...' : `CONFIRM ${decision}`}
              </button>
            </>
          )}
        </section>
      )}

      {/* Settlement History */}
      <section style={styles.section}>
        <h2 style={styles.sectionTitle}>Settlement Ledger</h2>
        <div style={{ maxHeight: 300, overflow: 'auto', background: '#0a0a0f', border: '1px solid #222' }}>
          {history.length === 0 ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: '#666' }}>No settlements</div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.75rem' }}>
              <thead style={{ position: 'sticky', top: 0, background: '#111' }}>
                <tr>
                  <th style={styles.th}>Time</th>
                  <th style={styles.th}>Mode</th>
                  <th style={styles.th}>Decided By</th>
                  <th style={styles.th}>Transferred</th>
                  <th style={styles.th}>Burned</th>
                </tr>
              </thead>
              <tbody>
                {history.map((set, i) => (
                  <tr key={i} style={{ borderTop: '1px solid #222' }}>
                    <td style={styles.td}>{new Date(set.decided_at).toLocaleTimeString()}</td>
                    <td style={styles.td}>
                      <Badge {...SETTLEMENT_BADGES[set.settlement_mode]} />
                    </td>
                    <td style={styles.td}>
                      {set.decided_by.startsWith('HUMAN') ? '👤 Human' : '⚙️ Authority'}
                    </td>
                    <td style={{ ...styles.td, color: '#00ff9d' }}>+{set.twag_transferred}</td>
                    <td style={{ ...styles.td, color: set.twag_burned > 0 ? '#ff4444' : '#666' }}>
                      {set.twag_burned > 0 ? `-${set.twag_burned}` : '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer style={{ marginTop: '2rem', padding: '1rem', borderTop: '1px solid #222', fontSize: '0.75rem', color: '#555' }}>
        Settlement Authority v1.0 • All decisions are logged and immutable • 
        <span style={{ color: '#ff4444' }}> No agent may self-settle</span>
      </footer>
    </div>
  );
}

// ============================================
// COMPONENTS
// ============================================

function Badge({ text, color, icon }: { text: string; color: string; icon?: string }) {
  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: '0.25rem',
      padding: '0.125rem 0.5rem',
      background: `${color}20`,
      border: `1px solid ${color}`,
      borderRadius: '2px',
      fontSize: '0.625rem',
      fontWeight: 600,
      color,
      textTransform: 'uppercase'
    }}>
      {icon && <span>{icon}</span>}
      {text}
    </span>
  );
}

function StatBox({ label, value, color }: { label: string; value: string | number; color: string }) {
  return (
    <div style={{
      padding: '1rem',
      background: 'rgba(255,255,255,0.02)',
      border: '1px solid #222',
      textAlign: 'center'
    }}>
      <div style={{ fontSize: '1.25rem', fontWeight: 700, color }}>{value}</div>
      <div style={{ fontSize: '0.625rem', color: '#888', textTransform: 'uppercase' }}>{label}</div>
    </div>
  );
}

// ============================================
// STYLES
// ============================================
const styles: Record<string, React.CSSProperties> = {
  container: {
    background: '#0a0a0f',
    color: '#fff',
    minHeight: '100vh',
    padding: '2rem',
    fontFamily: 'system-ui, -apple-system, sans-serif'
  },
  header: {
    marginBottom: '2rem'
  },
  title: {
    margin: 0,
    fontSize: '1.5rem',
    fontWeight: 800,
    letterSpacing: '0.05em'
  },
  subtitle: {
    margin: '0.5rem 0 0 0',
    color: '#888',
    fontSize: '0.875rem'
  },
  statusBar: {
    display: 'flex',
    alignItems: 'center',
    gap: '1rem',
    padding: '1rem',
    marginBottom: '2rem',
    border: '1px solid'
  },
  statsGrid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
    gap: '1rem',
    marginBottom: '2rem'
  },
  section: {
    marginBottom: '2rem'
  },
  sectionTitle: {
    fontSize: '1rem',
    marginBottom: '1rem',
    color: '#ccc',
    fontWeight: 600
  },
  empty: {
    padding: '3rem',
    textAlign: 'center',
    background: 'rgba(255,255,255,0.02)',
    border: '1px dashed #333',
    color: '#666'
  },
  queue: {
    display: 'flex',
    flexDirection: 'column',
    gap: '0.5rem'
  },
  queueItem: {
    display: 'flex',
    alignItems: 'center',
    gap: '1rem',
    padding: '1rem',
    border: '1px solid #222',
    cursor: 'pointer'
  },
  decisionPanel: {
    background: '#111',
    border: '1px solid #333',
    padding: '1.5rem',
    marginBottom: '2rem'
  },
  detailRow: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '0.5rem 0',
    borderBottom: '1px solid #222'
  },
  detailLabel: {
    color: '#888',
    fontSize: '0.75rem'
  },
  reasonInput: {
    width: '100%',
    padding: '0.75rem',
    background: '#0a0a0f',
    border: '1px solid #333',
    color: '#fff',
    fontFamily: 'inherit',
    minHeight: 80,
    resize: 'vertical',
    marginBottom: '1rem'
  },
  th: {
    padding: '0.5rem',
    textAlign: 'left',
    color: '#888',
    fontWeight: 600
  },
  td: {
    padding: '0.5rem'
  }
};
