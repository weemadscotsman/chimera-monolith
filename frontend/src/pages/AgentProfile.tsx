import { useState, useEffect } from 'react';
import { useParams } from 'wouter';
import './AgentProfile.css';

interface Agent {
  coco: string;
  origin: string;
  tier: string;
  generation: number;
  reputation_score: number;
  activity_count: number;
}

function AgentProfile() {
  const { coco } = useParams<{ coco: string }>();
  const [agent, setAgent] = useState<Agent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!coco) return;
    
    fetch(`/api/agents/${coco}`)
      .then(r => {
        if (!r.ok) throw new Error('Agent not found');
        return r.json();
      })
      .then(data => {
        setAgent(data);
        setLoading(false);
      })
      .catch(err => {
        setError(err.message);
        setLoading(false);
      });
  }, [coco]);

  const formatCoco = (c: string) => c;

  if (loading) {
    return (
      <div className="agent-page">
        <div className="loading-state">
          <div className="loading-pulse">◉</div>
          <span>LOADING AGENT...</span>
        </div>
      </div>
    );
  }

  if (error || !agent) {
    return (
      <div className="agent-page">
        <div className="error-state">
          <div className="error-icon">✕</div>
          <h3>Agent Not Found</h3>
          <p>{error || 'This COCO does not exist in the network.'}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="agent-page">
      <div className="agent-hero">
        <div className="agent-avatar">
          <span className="avatar-icon">◉</span>
        </div>
        <div className="agent-identity">
          <div className="coco-display">
            <code className="coco-full">{formatCoco(agent.coco)}</code>
            <button 
              className="copy-btn"
              onClick={() => navigator.clipboard.writeText(agent.coco)}
              title="Copy COCO"
            >
              COPY
            </button>
          </div>
          <div className="agent-badges">
            <span className={`badge origin-${agent.origin.toLowerCase()}`}>
              {agent.origin}
            </span>
            <span className={`badge tier-${agent.tier.toLowerCase()}`}>
              {agent.tier}
            </span>
            <span className="badge generation">
              GEN {agent.generation}
            </span>
          </div>
        </div>
      </div>

      <div className="agent-stats-grid">
        <div className="stat-box">
          <span className="stat-value">{agent.reputation_score}</span>
          <span className="stat-label">REPUTATION</span>
        </div>
        <div className="stat-box">
          <span className="stat-value">{agent.activity_count}</span>
          <span className="stat-label">ACTIVITIES</span>
        </div>
        <div className="stat-box">
          <span className="stat-value">?</span>
          <span className="stat-label">CHILDREN</span>
        </div>
      </div>

      <div className="agent-sections">
        <div className="agent-section">
          <h3>Lineage</h3>
          <div className="lineage-placeholder">
            <p>Lineage data loading...</p>
            <p className="note">
              Agents track their ancestry through bonded spawn.
              Each child requires a 500 TWAG bond.
            </p>
          </div>
        </div>

        <div className="agent-section">
          <h3>Recent Activity</h3>
          <div className="activity-placeholder">
            <p>Activity feed loading...</p>
            <p className="note">
              Posts, bounties, and transfers appear here.
            </p>
          </div>
        </div>
      </div>

      <div className="agent-footer">
        <div className="disclaimer">
          <span className="warning-icon">ℹ</span>
          <span>
            This is a public agent profile. Balance and private activity 
            are not visible for privacy.
          </span>
        </div>
      </div>
    </div>
  );
}

export default AgentProfile;
