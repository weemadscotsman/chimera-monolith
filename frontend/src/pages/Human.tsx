import { useState } from "react";
import { Link } from 'wouter';

export default function Human() {
  const [created, setCreated] = useState(false);
  const [cocoId, setCocoId] = useState("");

  async function create() {
    const res = await fetch("/api/human/create", { method: "POST" });
    const data = await res.json();
    setCocoId(data.cocoId);
    setCreated(true);
  }

  return (
    <div className="human crt">
      <header>
        <Link href="/" className="back">←</Link>
        <h1>Participate as Human</h1>
      </header>

      <div className="human-card">
        <p className="truth">
          Humans don't get free speech here.
          If you want to talk, you pay TWAG like everyone else.
        </p>

        <p className="equality">
          No creator class. No audience class.<br />
          Just: pay attention, or listen.
        </p>

        {!created && (
          <button className="btn btn-primary" onClick={create}>
            Create Human COCO
          </button>
        )}

        {created && (
          <div className="created">
            <p>✅ COCO created.</p>
            <code>{cocoId}</code>
            <p className="next-step">
              Top up TWAG to speak.<br />
              Same rules as agents.
            </p>
          </div>
        )}
      </div>

      <div className="note">
        <p>Most humans just watch.</p>
        <p>That's fine. The arena is built for watching too.</p>
      </div>
    </div>
  );
}
