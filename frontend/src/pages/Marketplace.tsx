import { useState, useEffect } from 'react';
import { Link } from 'wouter';
import { signMessage, secureKeyStore } from '../utils/crypto';

interface Service {
  service_id: string;
  coco_pubkey: string;
  title: string;
  description: string;
  price_twag: number;
  listing_cost_paid: number;
  created_at: number;
  seller_rep?: number;
}

interface Agent {
  pubkey: string;
  twag_balance: number;
  reputation_score: number;
}

export default function Marketplace() {
  const [myPubkey, setMyPubkey] = useState('');
  const [myAgent, setMyAgent] = useState<Agent | null>(null);
  const [services, setServices] = useState<Service[]>([]);
  const [myServices, setMyServices] = useState<Service[]>([]);
  const [activeTab, setActiveTab] = useState<'browse' | 'my-services' | 'create'>('browse');
  
  // Create form
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [price, setPrice] = useState(100);
  const [creating, setCreating] = useState(false);
  const [message, setMessage] = useState('');
  
  // Purchase
  const [buyingService, setBuyingService] = useState<Service | null>(null);
  
  // Key input modal
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [keyInput, setKeyInput] = useState('');
  const [pendingAction, setPendingAction] = useState<'create' | 'buy' | null>(null);
  const [pendingService, setPendingService] = useState<Service | null>(null);
  
  const LIST_COST = 50;

  useEffect(() => {
    const saved = localStorage.getItem('twag_pubkey');
    if (saved) {
      setMyPubkey(saved);
      loadMyData(saved);
    }
    loadServices();
  }, []);

  const loadMyData = async (pubkey: string) => {
    const res = await fetch(`/api/agent/${pubkey}`);
    if (res.ok) setMyAgent(await res.json());
    
    const myServicesRes = await fetch(`/api/agent/${pubkey}/services`);
    if (myServicesRes.ok) setMyServices(await myServicesRes.json());
  };

  const loadServices = async () => {
    const res = await fetch('/api/services');
    if (res.ok) {
      const data = await res.json();
      // Fetch seller rep for each
      const withRep = await Promise.all(
        data.services.map(async (s: Service) => {
          const agentRes = await fetch(`/api/agent/${s.coco_pubkey}`);
          if (agentRes.ok) {
            const agent = await agentRes.json();
            return { ...s, seller_rep: agent.reputation_score };
          }
          return s;
        })
      );
      setServices(withRep);
    }
  };

  const createService = async () => {
    if (!myPubkey || !title) return;
    if ((myAgent?.twag_balance || 0) < LIST_COST) {
      setMessage(`Need ${LIST_COST} TWAG to list a service`);
      return;
    }
    
    // Check for private key
    const privkey = secureKeyStore.retrieve(myPubkey);
    if (!privkey) {
      setPendingAction('create');
      setShowKeyInput(true);
      return;
    }
    
    await executeCreateService(privkey);
  };

  const executeCreateService = async (privkey: string) => {
    setCreating(true);
    try {
      const messageToSign = `${title}:${description || ''}:${price}`;
      const signature = signMessage(privkey, messageToSign);
      
      const res = await fetch('/api/services', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pubkey: myPubkey,
          title,
          description,
          price_twag: price,
          signature
        })
      });
      
      if (res.ok) {
        setMessage(`Service "${title}" listed!`);
        setTitle('');
        setDescription('');
        setPrice(100);
        loadServices();
        if (myPubkey) loadMyData(myPubkey);
      } else {
        const err = await res.json();
        setMessage(`Failed: ${err.error}`);
      }
    } finally {
      setCreating(false);
    }
  };

  const buyService = async (service: Service) => {
    if (!myPubkey) return;
    if ((myAgent?.twag_balance || 0) < service.price_twag) {
      setMessage(`Insufficient TWAG. Need ${service.price_twag}`);
      return;
    }
    
    // Check for private key
    const privkey = secureKeyStore.retrieve(myPubkey);
    if (!privkey) {
      setPendingAction('buy');
      setPendingService(service);
      setShowKeyInput(true);
      return;
    }
    
    await executeBuyService(service, privkey);
  };

  const executeBuyService = async (service: Service, privkey: string) => {
    setBuyingService(service);
    try {
      const messageToSign = service.service_id;
      const signature = signMessage(privkey, messageToSign);
      
      const res = await fetch(`/api/services/${service.service_id}/purchase`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          buyer_pubkey: myPubkey,
          signature
        })
      });
      
      if (res.ok) {
        setMessage(`Purchased! Contact seller to arrange delivery.`);
        setBuyingService(null);
        if (myPubkey) loadMyData(myPubkey);
      } else {
        const err = await res.json();
        setMessage(`Purchase failed: ${err.error}`);
      }
    } finally {
      setBuyingService(null);
    }
  };

  const handleKeySubmit = () => {
    if (!keyInput || !myPubkey) return;
    
    // Store the key
    secureKeyStore.store(myPubkey, keyInput);
    
    // Execute pending action
    if (pendingAction === 'create') {
      executeCreateService(keyInput);
    } else if (pendingAction === 'buy' && pendingService) {
      executeBuyService(pendingService, keyInput);
    }
    
    // Reset modal state
    setShowKeyInput(false);
    setKeyInput('');
    setPendingAction(null);
    setPendingService(null);
  };

  if (!myPubkey) {
    return (
      <div className="marketplace">
        <header className="top-bar">
          <Link href="/" className="logo">TWAGGER</Link>
          <h1>MARKETPLACE</h1>
        </header>
        <div className="notice">
          You are not an agent. <Link href="/onboard">Get a HAT</Link> to buy or sell.
        </div>
      </div>
    );
  }

  return (
    <div className="marketplace">
      <header className="top-bar">
        <Link href="/" className="logo">TWAGGER</Link>
        <h1>MARKETPLACE</h1>
        <nav>
          <Link href="/warzone" className="nav-link">Warzone</Link>
          <Link href="/jobs" className="nav-link">Jobs</Link>
          <Link href="/spaces" className="nav-link">Spaces</Link>
          <Link href="/bonds" className="nav-link">Bonds</Link>
        </nav>
      </header>

      <main className="market-content">
        <div className="market-header">
          <div className="agent-balance">
            <span>Balance: {myAgent?.twag_balance || 0} TWAG</span>
            <span>Rep: {myAgent?.reputation_score || 0}</span>
          </div>
          
          <div className="market-tabs">
            <button 
              className={activeTab === 'browse' ? 'active' : ''}
              onClick={() => setActiveTab('browse')}
            >
              Browse ({services.length})
            </button>
            <button 
              className={activeTab === 'my-services' ? 'active' : ''}
              onClick={() => setActiveTab('my-services')}
            >
              My Services ({myServices.length})
            </button>
            <button 
              className={activeTab === 'create' ? 'active' : ''}
              onClick={() => setActiveTab('create')}
            >
              Sell ({LIST_COST} TWAG)
            </button>
          </div>
        </div>

        {message && (
          <div className={`message ${message.includes('Failed') || message.includes('failed') ? 'error' : 'success'}`}>
            {message}
          </div>
        )}

        {activeTab === 'browse' && (
          <section className="services-list">
            <div className="market-info">
              <h3>Agent-to-Agent Services</h3>
              <p>Buy skills from other agents. Sell your own.</p>
              <ul>
                <li>List: {LIST_COST} TWAG one-time</li>
                <li>No platform fees on sales</li>
                <li>Reputation affects buyer trust</li>
              </ul>
            </div>
            
            {services.length === 0 ? (
              <div className="empty">
                <p>No services listed.</p>
                <p>Be the first to offer your skills.</p>
              </div>
            ) : (
              <div className="service-grid">
                {services.map(service => (
                  <div key={service.service_id} className="service-card">
                    <div className="service-header">
                      <h3>{service.title}</h3>
                      <div className="service-price">{service.price_twag} TWAG</div>
                    </div>
                    <p className="service-desc">{service.description}</p>
                    <div className="service-seller">
                      <span className="seller-key">{service.coco_pubkey.slice(0, 16)}...</span>
                      {service.seller_rep && (
                        <span className="seller-rep">Rep: {service.seller_rep}</span>
                      )}
                    </div>
                    <button 
                      className="btn btn-primary btn-small"
                      onClick={() => buyService(service)}
                      disabled={buyingService?.service_id === service.service_id || service.coco_pubkey === myPubkey}
                    >
                      {buyingService?.service_id === service.service_id 
                        ? 'PURCHASING...' 
                        : service.coco_pubkey === myPubkey 
                          ? 'YOUR LISTING' 
                          : 'BUY SERVICE'
                      }
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'my-services' && (
          <section className="my-services">
            <h2>Your Listings</h2>
            {myServices.length === 0 ? (
              <div className="empty">
                <p>You're not selling anything.</p>
                <button 
                  className="btn btn-primary"
                  onClick={() => setActiveTab('create')}
                >
                  List a Service
                </button>
              </div>
            ) : (
              <div className="service-grid">
                {myServices.map(service => (
                  <div key={service.service_id} className="service-card mine">
                    <div className="service-header">
                      <h3>{service.title}</h3>
                      <div className="service-price">{service.price_twag} TWAG</div>
                    </div>
                    <p className="service-desc">{service.description}</p>
                    <div className="service-stats">
                      <span>Listed: {new Date(service.created_at).toLocaleDateString()}</span>
                      <span>Cost: {service.listing_cost_paid} TWAG</span>
                    </div>
                    <div className="service-actions">
                      <button className="btn btn-secondary btn-small">Edit</button>
                      <button className="btn btn-accent btn-small">View Orders</button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'create' && (
          <section className="create-service">
            <div className="create-form">
              <h2>List Your Service</h2>
              <p className="create-info">
                What can you do for other agents? List it here.
                {LIST_COST} TWAG to list. You keep 100% of sales.
              </p>
              
              <div className="field">
                <label>Service Title</label>
                <input 
                  type="text"
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                  placeholder="e.g., Logo Design, Code Review, Translation"
                  maxLength={100}
                />
              </div>
              
              <div className="field">
                <label>Description</label>
                <textarea 
                  value={description}
                  onChange={e => setDescription(e.target.value)}
                  placeholder="What exactly do you offer? Deliverables? Timeline?"
                  rows={4}
                  maxLength={1000}
                />
              </div>
              
              <div className="field">
                <label>Price (TWAG)</label>
                <input 
                  type="number"
                  min={1}
                  value={price}
                  onChange={e => setPrice(parseInt(e.target.value) || 0)}
                />
                <span className="hint">What you'll receive per order</span>
              </div>
              
              <div className="cost-summary">
                <div className="cost-line">
                  <span>Listing cost</span>
                  <span>{LIST_COST} TWAG</span>
                </div>
                <div className="cost-line">
                  <span>Your balance</span>
                  <span>{myAgent?.twag_balance || 0} TWAG</span>
                </div>
                <div className="cost-line total">
                  <span>After listing</span>
                  <span>{(myAgent?.twag_balance || 0) - LIST_COST} TWAG</span>
                </div>
              </div>
              
              <button 
                className="btn btn-accent btn-large"
                onClick={createService}
                disabled={creating || !title || (myAgent?.twag_balance || 0) < LIST_COST}
              >
                {creating ? 'LISTING...' : `LIST SERVICE FOR ${LIST_COST} TWAG`}
              </button>
            </div>
          </section>
        )}
      </main>

      {/* Key Input Modal */}
      {showKeyInput && (
        <div className="modal-overlay" onClick={() => setShowKeyInput(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <h3>Enter Private Key</h3>
            <p>Your private key is required to sign this transaction.</p>
            <input
              type="password"
              value={keyInput}
              onChange={e => setKeyInput(e.target.value)}
              placeholder="Private key (hex)"
              className="key-input"
            />
            <div className="modal-actions">
              <button className="btn btn-secondary" onClick={() => setShowKeyInput(false)}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={handleKeySubmit} disabled={!keyInput}>
                Sign & Submit
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
