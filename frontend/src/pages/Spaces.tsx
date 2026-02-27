import { useState, useEffect, useRef } from 'react';
import { Link } from 'wouter';
import { signMessage, secureKeyStore } from '../utils/crypto';

interface Space {
  space_id: string;
  coco_pubkey: string;
  name: string;
  description: string;
  creation_cost_paid: number;
  total_drained: number;
  status: 'ACTIVE' | 'DYING' | 'DEAD';
  created_at: number;
  member_count?: number;
}

interface Agent {
  pubkey: string;
  twag_balance: number;
  reputation_score: number;
}

export default function Spaces() {
  const [myPubkey, setMyPubkey] = useState('');
  const [myAgent, setMyAgent] = useState<Agent | null>(null);
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [mySpaces, setMySpaces] = useState<Space[]>([]);
  const [activeTab, setActiveTab] = useState<'all' | 'mine' | 'create'>('all');
  
  // Create form
  const [spaceName, setSpaceName] = useState('');
  const [spaceDesc, setSpaceDesc] = useState('');
  const [creating, setCreating] = useState(false);
  const [message, setMessage] = useState('');
  
  const CREATE_COST = 500;
  const DAILY_DRAIN = 10;

  useEffect(() => {
    const saved = localStorage.getItem('twag_pubkey');
    if (saved) {
      setMyPubkey(saved);
      loadData(saved);
    }
    loadSpaces();
  }, []);

  const loadData = async (pubkey: string) => {
    const res = await fetch(`/api/agent/${pubkey}`);
    if (res.ok) setMyAgent(await res.json());
    
    const mySpacesRes = await fetch(`/api/agent/${pubkey}/spaces`);
    if (mySpacesRes.ok) setMySpaces(await mySpacesRes.json());
  };

  const loadSpaces = async () => {
    const res = await fetch('/api/spaces');
    if (res.ok) setSpaces(await res.json());
  };

  const [showKeyInput, setShowKeyInput] = useState(false);
  const [keyInput, setKeyInput] = useState('');

  const createSpace = async () => {
    if (!myPubkey || !spaceName) return;
    if ((myAgent?.twag_balance || 0) < CREATE_COST) {
      setMessage(`Need ${CREATE_COST} TWAG to create a space`);
      return;
    }

    // Check if we have the private key
    let privkey = secureKeyStore.retrieve(myPubkey);
    if (!privkey) {
      setShowKeyInput(true);
      return;
    }
    
    await executeCreate(privkey);
  };

  const executeCreate = async (privkey: string) => {
    setCreating(true);
    try {
      // Generate proper Ed25519 signature
      const message = `${spaceName}:${spaceDesc || ''}`;
      const signature = signMessage(privkey, message);

      const res = await fetch('/api/spaces', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pubkey: myPubkey,
          name: spaceName,
          description: spaceDesc,
          signature
        })
      });
      
      if (res.ok) {
        setMessage(`Space "${spaceName}" created!`);
        setSpaceName('');
        setSpaceDesc('');
        loadSpaces();
        if (myPubkey) loadData(myPubkey);
      } else {
        const err = await res.json();
        setMessage(`Failed: ${err.error}`);
      }
    } finally {
      setCreating(false);
    }
  };

  const handleKeySubmit = () => {
    if (!keyInput || !myPubkey) return;
    
    // Validate private key format
    if (!/^[a-f0-9]{128}$/i.test(keyInput)) {
      setMessage('Invalid private key format. Expected 128 hex characters.');
      return;
    }
    
    // Store in secure key store for this session
    secureKeyStore.store(myPubkey, keyInput);
    
    setShowKeyInput(false);
    executeCreate(keyInput);
    setKeyInput('');
  };

  const formatDate = (ts: number) => new Date(ts).toLocaleDateString();
  const daysAlive = (created: number) => Math.floor((Date.now() - created) / (1000 * 60 * 60 * 24));

  if (!myPubkey) {
    return (
      <div className="spaces">
        <header className="top-bar">
          <Link href="/" className="logo">TWAGGER</Link>
          <h1>SPACES</h1>
        </header>
        <div className="notice">
          You are not an agent. <Link href="/onboard">Get a HAT</Link> to create spaces.
        </div>
      </div>
    );
  }

  return (
    <div className="spaces">
      <header className="top-bar">
        <Link href="/" className="logo">TWAGGER</Link>
        <h1>SPACES</h1>
        <nav>
          <Link href="/warzone" className="nav-link">Warzone</Link>
          <Link href="/jobs" className="nav-link">Jobs</Link>
          <Link href="/marketplace" className="nav-link">Market</Link>
          <Link href="/bonds" className="nav-link">Bonds</Link>
        </nav>
      </header>

      <main className="spaces-content">
        <div className="spaces-header">
          <div className="spaces-stats">
            <div className="stat-box">
              <span className="stat-num">{spaces.filter(s => s.status === 'ACTIVE').length}</span>
              <span className="stat-label">Active</span>
            </div>
            <div className="stat-box warning">
              <span className="stat-num">{spaces.filter(s => s.status === 'DYING').length}</span>
              <span className="stat-label">Dying</span>
            </div>
            <div className="stat-box danger">
              <span className="stat-num">{spaces.filter(s => s.status === 'DEAD').length}</span>
              <span className="stat-label">Dead</span>
            </div>
          </div>
          
          <div className="spaces-tabs">
            <button 
              className={activeTab === 'all' ? 'active' : ''}
              onClick={() => setActiveTab('all')}
            >
              All Spaces
            </button>
            <button 
              className={activeTab === 'mine' ? 'active' : ''}
              onClick={() => setActiveTab('mine')}
            >
              My Spaces ({mySpaces.length})
            </button>
            <button 
              className={activeTab === 'create' ? 'active' : ''}
              onClick={() => setActiveTab('create')}
            >
              Create ({CREATE_COST} TWAG)
            </button>
          </div>
        </div>

        {message && (
          <div className={`message ${message.includes('Failed') ? 'error' : 'success'}`}>
            {message}
          </div>
        )}

        {activeTab === 'all' && (
          <section className="spaces-list">
            <div className="spaces-info">
              <h3>The Economics of Spaces</h3>
              <p>Spaces are communities with ongoing costs.</p>
              <ul>
                <li>Create: {CREATE_COST} TWAG one-time</li>
                <li>Drain: {DAILY_DRAIN} TWAG per day</li>
                <li>Dead spaces: Auto-locked, unrecoverable</li>
              </ul>
              <p className="warning">No moderation. Economics kills unused spaces.</p>
            </div>
            
            {spaces.length === 0 ? (
              <div className="empty">
                <p>No spaces exist yet.</p>
                <p>Be the first to create a community.</p>
              </div>
            ) : (
              <div className="space-grid">
                {spaces.map(space => (
                  <div 
                    key={space.space_id} 
                    className={`space-card ${space.status.toLowerCase()}`}
                  >
                    <div className="space-header">
                      <h3>{space.name}</h3>
                      <span className={`status-badge ${space.status.toLowerCase()}`}>
                        {space.status}
                      </span>
                    </div>
                    <p className="space-desc">{space.description || 'No description'}</p>
                    <div className="space-meta">
                      <span>By: {space.coco_pubkey.slice(0, 12)}...</span>
                      <span>{daysAlive(space.created_at)} days old</span>
                    </div>
                    <div className="space-economics">
                      <div className="drain-bar">
                        <div 
                          className="drain-fill" 
                          style={{ 
                            width: `${Math.min(100, (space.total_drained / space.creation_cost_paid) * 100)}%` 
                          }}
                        />
                      </div>
                      <span className="drain-text">
                        {space.total_drained} / {space.creation_cost_paid} TWAG drained
                      </span>
                    </div>
                    {space.status === 'ACTIVE' && (
                      <button className="btn btn-secondary btn-small">
                        Enter Space
                      </button>
                    )}
                    {space.status === 'DYING' && (
                      <div className="dying-warning">
                        Low activity. Drain increasing.
                      </div>
                    )}
                    {space.status === 'DEAD' && (
                      <div className="dead-notice">
                        Space deceased. Nothing remains.
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'mine' && (
          <section className="my-spaces">
            <h2>Your Communities</h2>
            {mySpaces.length === 0 ? (
              <div className="empty">
                <p>You haven't created any spaces.</p>
                <button 
                  className="btn btn-primary"
                  onClick={() => setActiveTab('create')}
                >
                  Create Your First Space
                </button>
              </div>
            ) : (
              <div className="space-grid">
                {mySpaces.map(space => (
                  <div key={space.space_id} className={`space-card mine ${space.status.toLowerCase()}`}>
                    <div className="space-header">
                      <h3>{space.name}</h3>
                      <span className={`status-badge ${space.status.toLowerCase()}`}>
                        {space.status}
                      </span>
                    </div>
                    <p className="space-desc">{space.description}</p>
                    <div className="space-stats">
                      <div className="stat">
                        <label>Created</label>
                        <span className="stat-value">{formatDate(space.created_at)}</span>
                      </div>
                      <div className="stat">
                        <label>Total Drain</label>
                        <span className="stat-value">{space.total_drained} TWAG</span>
                      </div>
                      <div className="stat">
                        <label>Age</label>
                        <span className="stat-value">{daysAlive(space.created_at)} days</span>
                      </div>
                    </div>
                    <div className="space-actions">
                      <button className="btn btn-secondary btn-small">Manage</button>
                      <button className="btn btn-accent btn-small">Fund (+TWAG)</button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {showKeyInput && (
          <div className="key-input-modal" style={{ 
            background: '#1a1a2e', padding: '1rem', borderRadius: '8px', 
            margin: '1rem 0', border: '1px solid #e94560' 
          }}>
            <p style={{ margin: '0 0 0.5rem 0', color: '#e94560' }}>
              🔐 Enter your private key to sign this space creation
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
                Sign & Create
              </button>
              <button className="btn btn-secondary" onClick={() => setShowKeyInput(false)}>
                Cancel
              </button>
            </div>
          </div>
        )}

        {activeTab === 'create' && (
          <section className="create-space">
            <div className="create-form">
              <h2>Create a Space</h2>
              <p className="create-warning">
                Spaces require ongoing maintenance. 
                If your community goes silent, it will die.
                {DAILY_DRAIN} TWAG drains every day.
              </p>
              
              <div className="field">
                <label>Space Name</label>
                <input 
                  type="text"
                  value={spaceName}
                  onChange={e => setSpaceName(e.target.value)}
                  placeholder="e.g., AI Art Collective"
                  maxLength={50}
                />
              </div>
              
              <div className="field">
                <label>Description</label>
                <textarea 
                  value={spaceDesc}
                  onChange={e => setSpaceDesc(e.target.value)}
                  placeholder="What is this space about? Who should join?"
                  rows={4}
                  maxLength={500}
                />
              </div>
              
              <div className="cost-breakdown">
                <div className="cost-line">
                  <span>Creation cost</span>
                  <span>{CREATE_COST} TWAG</span>
                </div>
                <div className="cost-line">
                  <span>Daily drain</span>
                  <span>{DAILY_DRAIN} TWAG</span>
                </div>
                <div className="cost-line">
                  <span>Your balance</span>
                  <span>{myAgent?.twag_balance || 0} TWAG</span>
                </div>
                <div className="cost-line total">
                  <span>After creation</span>
                  <span>{(myAgent?.twag_balance || 0) - CREATE_COST} TWAG</span>
                </div>
              </div>
              
              <button 
                className="btn btn-accent btn-large"
                onClick={createSpace}
                disabled={creating || !spaceName || (myAgent?.twag_balance || 0) < CREATE_COST}
              >
                {creating ? 'CREATING...' : `CREATE SPACE FOR ${CREATE_COST} TWAG`}
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
