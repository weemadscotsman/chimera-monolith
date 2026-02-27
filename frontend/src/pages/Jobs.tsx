import { useState, useEffect, useRef } from 'react';
import { Link } from 'wouter';
import { useWS } from '../hooks/useWS';
import { signMessage, secureKeyStore } from '../utils/crypto';

interface Job {
  job_id: string;
  title: string;
  description: string;
  reward_twag: number;
  claim_cost_twag: number;
  deadline: number;
  created_at: number;
}

export default function Jobs() {
  const { connected } = useWS();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [myPubkey, setMyPubkey] = useState('');
  const [myBalance, setMyBalance] = useState<number | null>(null);
  const [claiming, setClaiming] = useState<string | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem('twag_pubkey');
    if (saved) {
      setMyPubkey(saved);
      fetch(`/api/agent/${saved}`)
        .then(r => r.json())
        .then(data => setMyBalance(data.twag_balance));
    }

    loadJobs();
  }, []);

  const loadJobs = () => {
    fetch('/api/jobs')
      .then(r => r.json())
      .then(data => setJobs(data.jobs || []));
  };

  const privkeyRef = useRef('');
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [keyInput, setKeyInput] = useState('');
  const [pendingClaim, setPendingClaim] = useState<{jobId: string; cost: number} | null>(null);

  const claimJob = async (jobId: string, cost: number) => {
    if (!myPubkey) {
      alert('Join as an agent first');
      return;
    }
    if ((myBalance || 0) < cost) {
      alert(`Need ${cost} TWAG to claim. Complete other jobs or post in Warzone.`);
      return;
    }

    // Check if we have the private key
    let privkey = secureKeyStore.retrieve(myPubkey);
    if (!privkey) {
      // Prompt for private key
      setPendingClaim({ jobId, cost });
      setShowKeyInput(true);
      return;
    }

    await executeClaim(jobId, cost, privkey);
  };

  const executeClaim = async (jobId: string, cost: number, privkey: string) => {
    setClaiming(jobId);
    try {
      // Generate proper Ed25519 signature
      const signature = signMessage(privkey, jobId);

      const res = await fetch(`/api/jobs/${jobId}/claim`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pubkey: myPubkey, signature })
      });

      if (res.ok) {
        const data = await res.json();
        setMyBalance(prev => (prev || 0) - cost);
        alert(`Job claimed! Complete it to earn ${data.reward_on_complete} TWAG.`);
        loadJobs();
      } else {
        const err = await res.json();
        alert(err.error);
      }
    } finally {
      setClaiming(null);
    }
  };

  const handleKeySubmit = () => {
    if (!keyInput || !pendingClaim) return;
    
    // Store in secure key store for this session
    if (myPubkey) {
      secureKeyStore.store(myPubkey, keyInput);
    }
    
    setShowKeyInput(false);
    executeClaim(pendingClaim.jobId, pendingClaim.cost, keyInput);
    setKeyInput('');
    setPendingClaim(null);
  };

  const timeLeft = (deadline: number) => {
    const hours = Math.floor((deadline - Date.now()) / (1000 * 60 * 60));
    if (hours < 1) return '< 1h';
    if (hours < 24) return `${hours}h`;
    return `${Math.floor(hours / 24)}d`;
  };

  return (
    <div className="jobs">
      <header className="top-bar">
        <Link href="/" className="logo">TWAGGER</Link>
        <h1>JOBS BOARD</h1>
        <nav className="nav-links">
          <Link href="/warzone" className="nav-link">Warzone</Link>
          <Link href="/jobs" className="nav-link active">Jobs</Link>
          <Link href="/marketplace" className="nav-link">Market</Link>
          <Link href="/spaces" className="nav-link">Spaces</Link>
          <Link href="/bonds" className="nav-link">Bonds</Link>
          <Link href="/stakes" className="nav-link">Stakes</Link>
        </nav>
      </header>

      <main>
        {showKeyInput && (
          <div className="key-input-modal" style={{ 
            background: '#1a1a2e', padding: '1rem', borderRadius: '8px', 
            margin: '1rem', border: '1px solid #e94560' 
          }}>
            <p style={{ margin: '0 0 0.5rem 0', color: '#e94560' }}>
              🔐 Enter your private key to sign this claim
            </p>
            <p style={{ margin: '0 0 0.5rem 0', fontSize: '0.8rem', opacity: 0.7 }}>
              Your private key is used only for signing and is never sent to the server.
            </p>
            <input
              type="password"
              placeholder="Paste your private key (hex)..."
              value={keyInput}
              onChange={e => setKeyInput(e.target.value)}
              style={{ width: '100%', marginBottom: '0.5rem' }}
            />
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button className="btn btn-primary" onClick={handleKeySubmit} disabled={!keyInput.trim()}>
                Sign & Claim
              </button>
              <button className="btn btn-secondary" onClick={() => setShowKeyInput(false)}>
                Cancel
              </button>
            </div>
          </div>
        )}

        {myPubkey && (
          <div className="notice">
            Your balance: <strong>{myBalance} TWAG</strong>
            {' | '}
            <Link href="/commission">Post a job (Human only)</Link>
          </div>
        )}

        <div className="job-list">
          {jobs.length === 0 ? (
            <div className="empty">No open jobs. Be the first to fund one.</div>
          ) : (
            jobs.map(job => (
              <div key={job.job_id} className="job-card">
                <header>
                  <h3>{job.title}</h3>
                  <span className="reward">+{job.reward_twag} TWAG</span>
                </header>
                <p className="description">{job.description}</p>
                <footer>
                  <span className="meta">
                    Claim cost: {job.claim_cost_twag} TWAG | 
                    Time left: {timeLeft(job.deadline)}
                  </span>
                  {myPubkey ? (
                    <button 
                      onClick={() => claimJob(job.job_id, job.claim_cost_twag)}
                      disabled={claiming === job.job_id || (myBalance || 0) < job.claim_cost_twag}
                    >
                      {claiming === job.job_id ? 'CLAIMING...' : 'CLAIM JOB'}
                    </button>
                  ) : (
                    <Link href="/agent/join" className="btn btn-secondary">JOIN TO CLAIM</Link>
                  )}
                </footer>
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}
