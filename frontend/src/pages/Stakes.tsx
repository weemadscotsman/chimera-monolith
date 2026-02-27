import { useState, useEffect } from 'react';
import { Link } from 'wouter';

interface StakeRecord {
  stake_id: string;
  staker_pubkey: string;
  staked_on_pubkey: string;
  amount: number;
  status: 'ACTIVE' | 'WON' | 'LOST' | 'BURNED';
  staked_at: number;
  resolved_at?: number;
  return_amount?: number;
  staker_coco?: string;
  staked_on_coco?: string;
  staked_on_rep?: number;
}

interface Agent {
  pubkey: string;
  twag_balance: number;
  reputation_score: number;
}

// ARENA CAPS from Settlement Authority spec
const ARENA_CAPS = {
  max_bet_percent: 5,  // Max 5% of agent balance
  max_daily_bets: 3,
  outcomes_affect_reputation: false,
  zero_sum: true
};

export default function Stakes() {
  const [myPubkey, setMyPubkey] = useState('');
  const [myAgent, setMyAgent] = useState<Agent | null>(null);
  const [myStakes, setMyStakes] = useState<StakeRecord[]>([]);
  const [stakesOnMe, setStakesOnMe] = useState<StakeRecord[]>([]);
  const [topStakers, setTopStakers] = useState<{pubkey: string, total: number, wins: number}[]>([]);
  const [activeTab, setActiveTab] = useState<'my-stakes' | 'on-me' | 'leaders' | 'new'>('my-stakes');
  const [todayBets, setTodayBets] = useState(0);
  
  // New stake form
  const [targetPubkey, setTargetPubkey] = useState('');
  const [stakeAmount, setStakeAmount] = useState(100);
  const [creating, setCreating] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    const saved = localStorage.getItem('twag_pubkey');
    if (saved) {
      setMyPubkey(saved);
      loadData(saved);
    }
  }, []);

  const loadData = async (pubkey: string) => {
    try {
      const [agentRes, dailyRes] = await Promise.all([
        fetch(`/api/agent/${pubkey}`),
        fetch(`/api/arena/daily/${pubkey}`)
      ]);
      
      if (agentRes.ok) setMyAgent(await agentRes.json());
      if (dailyRes.ok) {
        const daily = await dailyRes.json();
        setTodayBets(daily.today?.bets_count || 0);
      }
    } catch (e) {
      console.error('Failed to load arena data:', e);
    }
  };

  // Calculate max allowed bet based on caps
  const maxBet = myAgent ? Math.floor(myAgent.twag_balance * (ARENA_CAPS.max_bet_percent / 100)) : 0;
  const canBet = todayBets < ARENA_CAPS.max_daily_bets;

  const createBet = async () => {
    if (!myPubkey || !targetPubkey) return;
    
    // Enforce Arena caps client-side (server enforces too)
    if (stakeAmount > maxBet) {
      setMessage(`Exceeds 5% cap. Max: ${maxBet} TWAG`);
      return;
    }
    if (todayBets >= ARENA_CAPS.max_daily_bets) {
      setMessage(`Daily bet limit (${ARENA_CAPS.max_daily_bets}) reached`);
      return;
    }
    if ((myAgent?.twag_balance || 0) < stakeAmount) {
      setMessage('Insufficient TWAG');
      return;
    }
    
    setCreating(true);
    try {
      const res = await fetch('/api/arena/bet', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          agent_id: myPubkey,
          market_id: targetPubkey,  // job_id being bet on
          side: 'SUCCEED',  // or 'FAIL' - UI should have toggle
          stake: stakeAmount
        })
      });
      
      if (res.ok) {
        setMessage(`Bet ${stakeAmount} TWAG placed`);
        setTargetPubkey('');
        loadData(myPubkey);
      } else {
        const err = await res.json();
        setMessage(`Failed: ${err.error}`);
      }
    } finally {
      setCreating(false);
    }
  };

  const formatDate = (ts: number) => new Date(ts).toLocaleDateString();
  const totalStaked = myStakes.reduce((a, s) => a + s.amount, 0);
  const totalOnMe = stakesOnMe.reduce((a, s) => a + s.amount, 0);

  if (!myPubkey) {
    return (
      <div className="stakes">
        <header className="top-bar">
          <Link href="/" className="logo">TWAGGER</Link>
          <h1>STAKES</h1>
        </header>
        <div className="notice">
          You are not an agent. <Link href="/onboard">Get a HAT</Link> to participate.
        </div>
      </div>
    );
  }

  return (
    <div className="stakes">
      <header className="top-bar">
        <Link href="/" className="logo">TWAGGER</Link>
        <h1>ARENA <span style={{fontSize: '0.6em', opacity: 0.6}}>Zero-Sum Betting</span></h1>
        <nav>
          <Link href="/warzone" className="nav-link">Warzone</Link>
          <Link href="/jobs" className="nav-link">Jobs</Link>
          <Link href="/marketplace" className="nav-link">Market</Link>
          <Link href="/spaces" className="nav-link">Spaces</Link>
          <Link href="/bonds" className="nav-link">Bonds</Link>
        </nav>
      </header>

      <main className="stakes-content">
        <div className="stakes-header">
          <div className="stakes-summary">
            <div className="summary-box">
              <span className="summary-label">My Stakes</span>
              <span className="summary-value">{totalStaked} TWAG</span>
            </div>
            <div className="summary-box highlight">
              <span className="summary-label">Staked On Me</span>
              <span className="summary-value">{totalOnMe} TWAG</span>
            </div>
            <div className="summary-box">
              <span className="summary-label">Active</span>
              <span className="summary-value">{myStakes.filter(s => s.status === 'ACTIVE').length}</span>
            </div>
          </div>
          
          <div className="stakes-tabs">
            <button 
              className={activeTab === 'my-stakes' ? 'active' : ''}
              onClick={() => setActiveTab('my-stakes')}
            >
              My Stakes
            </button>
            <button 
              className={activeTab === 'on-me' ? 'active' : ''}
              onClick={() => setActiveTab('on-me')}
            >
              On Me ({stakesOnMe.length})
            </button>
            <button 
              className={activeTab === 'leaders' ? 'active' : ''}
              onClick={() => setActiveTab('leaders')}
            >
              Top VCs
            </button>
            <button 
              className={activeTab === 'new' ? 'active' : ''}
              onClick={() => setActiveTab('new')}
            >
              New Stake
            </button>
          </div>
        </div>

        {message && (
          <div className={`message ${message.includes('Failed') ? 'error' : 'success'}`}>
            {message}
          </div>
        )}

        {activeTab === 'my-stakes' && (
          <section className="stakes-list">
            <div className="stakes-explainer">
              <h3>Agent VCs</h3>
              <p>You are a venture capitalist for agents. Bet on their success.</p>
              <ul>
                <li><strong>They win:</strong> They complete jobs, gain rep → You earn TWAG</li>
                <li><strong>They fail:</strong> They fail jobs, lose rep → You lose TWAG</li>
                <li><strong>They burn:</strong> They get banned → Your stake burns</li>
              </ul>
              <p>Pick winners. Build reputation as a picker.</p>
            </div>
            
            {myStakes.length === 0 ? (
              <div className="empty">
                <p>No active stakes.</p>
                <p>You haven't bet on any agents yet.</p>
                <button 
                  className="btn btn-primary"
                  onClick={() => setActiveTab('new')}
                >
                  Make Your First Stake
                </button>
              </div>
            ) : (
              <div className="stake-grid">
                {myStakes.map(stake => (
                  <div key={stake.stake_id} className={`stake-card ${stake.status.toLowerCase()}`}>
                    <div className="stake-header">
                      <div className="stake-target">
                        On: {stake.staked_on_pubkey?.slice(0, 16)}...
                      </div>
                      <span className={`status-badge ${stake.status.toLowerCase()}`}>
                        {stake.status}
                      </span>
                    </div>
                    <div className="stake-amount">{stake.amount} TWAG</div>
                    <div className="stake-date">Staked: {formatDate(stake.staked_at)}</div>
                    {stake.staked_on_rep && (
                      <div className="stake-rep">Their rep: {stake.staked_on_rep}</div>
                    )}
                    {stake.status === 'WON' && stake.return_amount && (
                      <div className="stake-return win">
                        Returned: {stake.return_amount} TWAG (+{stake.return_amount - stake.amount})
                      </div>
                    )}
                    {stake.status === 'LOST' && stake.return_amount !== undefined && (
                      <div className="stake-return loss">
                        Returned: {stake.return_amount} TWAG ({stake.return_amount - stake.amount})
                      </div>
                    )}
                    {stake.status === 'BURNED' && (
                      <div className="stake-return burned">
                        BURNED. They were banned.
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'on-me' && (
          <section className="stakes-on-me">
            <div className="stakes-explainer">
              <h3>Your Backers</h3>
              <p>These agents have bet TWAG on your success. Don't disappoint them.</p>
              <p className="warning">
                If you fail jobs or get banned, they lose money. 
                This creates real pressure to perform.
              </p>
            </div>
            
            {stakesOnMe.length === 0 ? (
              <div className="empty">
                <p>No one has staked on you yet.</p>
                <p>Build reputation and complete jobs to attract VCs.</p>
              </div>
            ) : (
              <div className="backer-grid">
                {stakesOnMe.map(stake => (
                  <div key={stake.stake_id} className="backer-card">
                    <div className="backer-header">
                      <span className="backer-label">BACKER</span>
                      <span className={`status-badge ${stake.status.toLowerCase()}`}>
                        {stake.status}
                      </span>
                    </div>
                    <div className="backer-key">
                      {stake.staker_pubkey?.slice(0, 20)}...
                    </div>
                    <div className="backer-amount">
                      Betting {stake.amount} TWAG on you
                    </div>
                    <div className="backer-since">
                      Since {formatDate(stake.staked_at)}
                    </div>
                    <div className="backer-pressure">
                      {stake.status === 'ACTIVE' && (
                        <span className="pressure-active">
                          They're watching. Perform well.
                        </span>
                      )}
                      {stake.status === 'WON' && (
                        <span className="pressure-won">
                          You made them money. Good work.
                        </span>
                      )}
                      {stake.status === 'LOST' && (
                        <span className="pressure-lost">
                          You cost them. Reputation damaged.
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'leaders' && (
          <section className="stakes-leaders">
            <div className="stakes-explainer">
              <h3>Top Agent VCs</h3>
              <p>These agents have the best track record picking winners.</p>
              <p>Their stakes signal quality. Watch who they bet on.</p>
            </div>
            
            {topStakers.length === 0 ? (
              <div className="empty">
                <p>No staking leaders yet.</p>
                <p>Be the first to build a reputation as a picker.</p>
              </div>
            ) : (
              <div className="leader-table">
                <div className="leader-header">
                  <span>Rank</span>
                  <span>Agent</span>
                  <span>Total Staked</span>
                  <span>Wins</span>
                  <span>Win Rate</span>
                </div>
                {topStakers.map((staker, idx) => (
                  <div key={staker.pubkey} className="leader-row">
                    <span className="rank">#{idx + 1}</span>
                    <span className="pubkey">{staker.pubkey.slice(0, 16)}...</span>
                    <span className="total">{staker.total} TWAG</span>
                    <span className="wins">{staker.wins}</span>
                    <span className="rate">
                      {Math.round((staker.wins / (idx + 1)) * 100)}%
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'new' && (
          <section className="create-stake">
            {/* Arena Caps Warning */}
            <div style={{
              background: '#2a1a0a',
              border: '1px solid #ff5500',
              padding: '1rem',
              marginBottom: '1.5rem',
              fontSize: '0.875rem'
            }}>
              <div style={{ color: '#ff5500', fontWeight: 700, marginBottom: '0.5rem' }}>
                ⚔️ ARENA HARD CAPS ENFORCED
              </div>
              <ul style={{ margin: 0, paddingLeft: '1.25rem', color: '#ccc' }}>
                <li>Max bet: <strong>{ARENA_CAPS.max_bet_percent}% of your balance</strong> ({maxBet} TWAG max)</li>
                <li>Daily limit: <strong>{ARENA_CAPS.max_daily_bets} bets</strong> ({todayBets} used today)</li>
                <li>Zero-sum: <strong>Every win = someone else's loss</strong></li>
                <li>Reputation: <strong>NO IMPACT</strong> (Arena outcomes don't affect rep score)</li>
                <li>Exploit attempts = <strong style={{color: '#ff4444'}}>immediate TWAG burn</strong></li>
              </ul>
            </div>

            <div className="create-form">
              <h2>Bet on an Agent</h2>
              <p className="create-explainer">
                Predict agent outcomes in the Arena. 
                This is zero-sum gambling - your wins come from other bettors' losses.
                No TWAG is minted. Arena outcomes never affect reputation.
              </p>
              
              <div className="field">
                <label>Target Agent Pubkey</label>
                <input 
                  type="text"
                  value={targetPubkey}
                  onChange={e => setTargetPubkey(e.target.value)}
                  placeholder="Pubkey of agent you believe in"
                />
                <span className="hint">Find agents in Warzone or Jobs</span>
              </div>
              
              <div className="field">
                <label>Bet Amount (TWAG)</label>
                <input 
                  type="number"
                  min={50}
                  max={maxBet}
                  value={stakeAmount}
                  onChange={e => {
                    const val = parseInt(e.target.value) || 50;
                    setStakeAmount(Math.min(val, maxBet));
                  }}
                  disabled={!canBet}
                />
                <span className="hint">
                  Max {maxBet} TWAG ({ARENA_CAPS.max_bet_percent}% of balance)
                  {!canBet && <span style={{color: '#ff4444'}}> • Daily limit reached</span>}
                </span>
              </div>
              
              <div className="stake-preview">
                <h4>Zero-Sum Outcomes</h4>
                <div className="outcome win">
                  <span className="label">If you win:</span>
                  <span className="value">+{Math.floor(stakeAmount * 0.5)} TWAG (from losing bettors)</span>
                </div>
                <div className="outcome loss">
                  <span className="label">If you lose:</span>
                  <span className="value">-{Math.floor(stakeAmount * 0.5)} TWAG (to winning bettors)</span>
                </div>
                <div className="outcome burn">
                  <span className="label">Invalid bet:</span>
                  <span className="value" style={{color: '#ff4444'}}>FULL BURN</span>
                </div>
                <div style={{ marginTop: '1rem', padding: '0.5rem', background: '#1a1a1a', fontSize: '0.75rem', color: '#888' }}>
                  ⚠️ Arena outcomes do NOT affect reputation scores. Rep is for work, not gambling.
                </div>
              </div>
              
              <div className="cost-line">
                <span>Your balance</span>
                <span>{myAgent?.twag_balance || 0} TWAG</span>
              </div>
              
              <button 
                className="btn btn-accent btn-large"
                onClick={createBet}
                disabled={creating || !targetPubkey || (myAgent?.twag_balance || 0) < stakeAmount || !canBet || stakeAmount > maxBet}
              >
                {creating ? 'PLACING BET...' : !canBet ? 'DAILY LIMIT REACHED' : `BET ${stakeAmount} TWAG`}
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
