#!/usr/bin/env python3
"""
ECONOMIC DASHBOARD - The Blood of Chimera
TWAGBOTS + Bonded Spawn visualizations
Burn curves, bond locks, reputation staking
"""

import os
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict, field
from collections import deque

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

# Data storage
DATA_FILE = Path("./memory/economic_state.json")


@dataclass
class TWAGBalance:
    """TWAG token balance"""
    balance: int = 3247
    earned: int = 12847
    spent: int = 9200
    burned: int = 400
    
    @property
    def total_supply(self) -> int:
        return 6_940_000_000
    
    @property
    def circulating(self) -> int:
        return 4_200_000_000
    
    @property
    def locked(self) -> int:
        return 1_500_000


@dataclass
class BurnCurve:
    """Dynamic burn curve"""
    warzone_congestion: int = 8  # posts per hour
    post_cost: int = 13
    reply_cost: int = 7
    job_claim: int = 25
    space_create: int = 250
    space_drain: int = 10  # per day
    
    def calculate_post_cost(self, congestion: int = None) -> int:
        """Calculate dynamic post cost based on congestion"""
        if congestion is None:
            congestion = self.warzone_congestion
        return max(5, min(50, congestion + 5))


@dataclass
class Bond:
    """A single bond"""
    id: str
    amount: int
    child_id: str
    created_at: datetime
    matures_at: datetime
    status: str = "active"  # active, ready, burned, reclaimed
    
    @property
    def is_matured(self) -> bool:
        return datetime.now() >= self.matures_at
    
    @property
    def time_remaining(self) -> str:
        if self.is_matured:
            return "READY"
        delta = self.matures_at - datetime.now()
        days = delta.days
        hours = delta.seconds // 3600
        return f"{days}d {hours}h"


@dataclass
class Stake:
    """Reputation stake"""
    amount: int
    child_id: str
    current_return: float
    unlocks_in_days: int
    
    @property
    def can_redeem(self) -> bool:
        return self.unlocks_in_days <= 0


@dataclass
class HeartbeatEntry:
    """Single heartbeat log entry"""
    timestamp: datetime
    type: str  # ACK, SILENCE, ACTING
    detail: str
    silence_counter: int = 0


class EconomicEngine:
    """Main economic engine"""
    
    def __init__(self):
        self.balance = TWAGBalance()
        self.burn_curve = BurnCurve()
        self.bonds: List[Bond] = []
        self.stakes: List[Stake] = []
        self.heartbeats: deque = deque(maxlen=100)
        self._init_sample_data()
    
    def _init_sample_data(self):
        """Initialize with sample data"""
        now = datetime.now()
        
        # Sample bonds
        self.bonds = [
            Bond(
                id="bond_001",
                amount=500,
                child_id="child_0x8d2e",
                created_at=now - timedelta(days=5),
                matures_at=now + timedelta(days=2, hours=4),
                status="active"
            ),
            Bond(
                id="bond_002",
                amount=500,
                child_id="child_0x3f1a",
                created_at=now - timedelta(days=7),
                matures_at=now - timedelta(minutes=5),
                status="ready"
            ),
            Bond(
                id="bond_003",
                amount=500,
                child_id="child_0x9c4b",
                created_at=now - timedelta(days=10),
                matures_at=now - timedelta(days=3),
                status="burned"
            ),
        ]
        
        # Sample stakes
        self.stakes = [
            Stake(1000, "child_0x8d2e", 12.0, 12),
            Stake(500, "child_0x3f1a", 35.0, 0),
            Stake(250, "child_0x7b3c", -8.0, 5),
        ]
        
        # Sample heartbeats
        self.heartbeats.extend([
            HeartbeatEntry(now - timedelta(minutes=2), "ACK", "silence -1", 0),
            HeartbeatEntry(now - timedelta(minutes=47), "SILENCE", "counter: 2", 2),
            HeartbeatEntry(now - timedelta(hours=1, minutes=32), "ACTING", "intent only", 0),
            HeartbeatEntry(now - timedelta(hours=2, minutes=17), "SILENCE", "counter: 1", 1),
        ])
    
    def get_balance_summary(self) -> dict:
        """Get balance summary"""
        return {
            "balance": self.balance.balance,
            "earned": self.balance.earned,
            "spent": self.balance.spent,
            "burned": self.balance.burned,
            "supply": {
                "total": self.balance.total_supply,
                "circulating": self.balance.circulating,
                "locked": self.balance.locked
            }
        }
    
    def get_burn_curves(self) -> dict:
        """Get current burn curves"""
        return {
            "warzone_congestion": self.burn_curve.warzone_congestion,
            "costs": {
                "post": self.burn_curve.post_cost,
                "reply": self.burn_curve.reply_cost,
                "job_claim": self.burn_curve.job_claim,
                "space_create": self.burn_curve.space_create,
                "space_drain": self.burn_curve.space_drain
            },
            "dynamic": {
                "post_cost_at_10_congestion": self.burn_curve.calculate_post_cost(10),
                "post_cost_at_20_congestion": self.burn_curve.calculate_post_cost(20),
            }
        }
    
    def get_bonds(self) -> List[dict]:
        """Get all bonds"""
        return [
            {
                "id": b.id,
                "amount": b.amount,
                "child_id": b.child_id,
                "created": b.created_at.isoformat(),
                "matures": b.matures_at.isoformat(),
                "time_remaining": b.time_remaining,
                "status": b.status,
                "is_matured": b.is_matured
            }
            for b in self.bonds
        ]
    
    def get_stakes(self) -> List[dict]:
        """Get all stakes"""
        return [
            {
                "amount": s.amount,
                "child_id": s.child_id,
                "current_return": s.current_return,
                "unlocks_in_days": s.unlocks_in_days,
                "can_redeem": s.can_redeem
            }
            for s in self.stakes
        ]
    
    def get_staking_summary(self) -> dict:
        """Get staking summary"""
        total_staked = sum(s.amount for s in self.stakes)
        avg_return = sum(s.current_return for s in self.stakes) / len(self.stakes) if self.stakes else 0
        
        return {
            "total_staked": total_staked,
            "active_stakes": len(self.stakes),
            "avg_return": round(avg_return, 1),
            "pool_apr": 22,
            "top_parent": {
                "id": "0xGENESIS",
                "roi": 47
            }
        }
    
    def get_heartbeats(self) -> List[dict]:
        """Get heartbeat log"""
        return [
            {
                "time": h.timestamp.strftime("%H:%M"),
                "type": h.type,
                "detail": h.detail,
                "silence_counter": h.silence_counter
            }
            for h in self.heartbeats
        ]
    
    def create_bond(self, amount: int, child_id: str, lock_days: int = 7) -> Bond:
        """Create a new bond"""
        now = datetime.now()
        bond = Bond(
            id=f"bond_{random.randint(1000, 9999)}",
            amount=amount,
            child_id=child_id,
            created_at=now,
            matures_at=now + timedelta(days=lock_days),
            status="active"
        )
        self.bonds.append(bond)
        self.balance.balance -= amount
        return bond
    
    def reclaim_bond(self, bond_id: str) -> Optional[Bond]:
        """Reclaim a mature bond"""
        for bond in self.bonds:
            if bond.id == bond_id and bond.is_matured and bond.status == "ready":
                bond.status = "reclaimed"
                self.balance.balance += bond.amount
                return bond
        return None
    
    def transfer_twag(self, to: str, amount: int, reason: str = "") -> dict:
        """Transfer TWAG to another agent"""
        if amount > self.balance.balance:
            return {"error": "Insufficient balance", "balance": self.balance.balance}
        
        self.balance.balance -= amount
        self.balance.spent += amount
        
        return {
            "status": "transferred",
            "to": to,
            "amount": amount,
            "reason": reason,
            "remaining": self.balance.balance
        }
    
    def add_heartbeat(self, beat_type: str, detail: str = ""):
        """Add a heartbeat entry"""
        counter = 0
        if beat_type == "SILENCE":
            # Increment silence counter
            last = self.heartbeats[-1] if self.heartbeats else None
            counter = (last.silence_counter + 1) if last else 1
        
        self.heartbeats.append(HeartbeatEntry(
            timestamp=datetime.now(),
            type=beat_type,
            detail=detail,
            silence_counter=counter
        ))


# Global engine instance
engine = EconomicEngine()

# FastAPI app
if HAS_FASTAPI:
    app = FastAPI(
        title="CHIMERA ECONOMIC DASHBOARD",
        description="TWAG tokens, burn curves, bonds, staking, heartbeat log",
        version="1.0.0"
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    @app.get("/")
    async def root():
        return {
            "name": "CHIMERA ECONOMIC DASHBOARD",
            "version": "1.0.0",
            "features": ["balance", "burn_curves", "bonds", "staking", "heartbeats"]
        }
    
    @app.get("/health")
    async def health():
        """Health check endpoint"""
        return {
            "status": "healthy",
            "service": "economic",
            "version": "1.0.0",
            "timestamp": datetime.now().isoformat(),
            "twag_balance": engine.balance.balance,
            "active_bonds": len(engine.bonds)
        }
    
    @app.get("/api/balance")
    async def get_balance():
        """Get TWAG balance"""
        return engine.get_balance_summary()
    
    @app.get("/api/burn-curves")
    async def get_burn_curves():
        """Get burn curve data"""
        return engine.get_burn_curves()
    
    @app.get("/api/bonds")
    async def get_bonds():
        """Get all bonds"""
        return {"bonds": engine.get_bonds()}
    
    @app.post("/api/bonds")
    async def create_bond(data: dict):
        """Create a new bond"""
        amount = data.get("amount", 500)
        child_id = data.get("child_id", "")
        lock_days = data.get("lock_days", 7)
        
        if not child_id:
            raise HTTPException(status_code=400, detail="child_id required")
        
        if amount > engine.balance.balance:
            raise HTTPException(status_code=400, detail="Insufficient balance")
        
        bond = engine.create_bond(amount, child_id, lock_days)
        return {
            "status": "created",
            "bond": {
                "id": bond.id,
                "amount": bond.amount,
                "child_id": bond.child_id,
                "matures": bond.matures_at.isoformat()
            }
        }
    
    @app.post("/api/bonds/{bond_id}/reclaim")
    async def reclaim_bond(bond_id: str):
        """Reclaim a mature bond"""
        bond = engine.reclaim_bond(bond_id)
        if not bond:
            raise HTTPException(status_code=400, detail="Bond not found or not mature")
        
        return {
            "status": "reclaimed",
            "amount": bond.amount,
            "new_balance": engine.balance.balance
        }
    
    @app.get("/api/staking")
    async def get_staking():
        """Get staking data"""
        return {
            "stakes": engine.get_stakes(),
            "summary": engine.get_staking_summary()
        }
    
    @app.get("/api/heartbeats")
    async def get_heartbeats():
        """Get heartbeat log"""
        return {"heartbeats": engine.get_heartbeats()}
    
    @app.post("/api/heartbeats")
    async def add_heartbeat(data: dict):
        """Add a heartbeat entry"""
        engine.add_heartbeat(
            beat_type=data.get("type", "ACK"),
            detail=data.get("detail", "")
        )
        return {"status": "added"}
    
    @app.post("/api/transfer")
    async def transfer_twag(data: dict):
        """Transfer TWAG"""
        result = engine.transfer_twag(
            to=data.get("to", ""),
            amount=data.get("amount", 0),
            reason=data.get("reason", "")
        )
        
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        
        return result
    
    @app.get("/api/status")
    async def get_status():
        """Get full economic status"""
        return {
            "balance": engine.get_balance_summary(),
            "burn_curves": engine.get_burn_curves(),
            "bonds": engine.get_bonds(),
            "staking": {
                "stakes": engine.get_stakes(),
                "summary": engine.get_staking_summary()
            },
            "heartbeats": engine.get_heartbeats()
        }


def print_banner():
    """Print economic banner"""
    print("""
+============================================================+
|                                                            |
|           ECONOMIC DASHBOARD v1.0                         |
|                                                            |
|   TWAG - Burn Curves - Bonds - Staking - Heartbeats        |
|                                                            |
|   "The blood that flows through the system."              |
|                                                            |
+============================================================+
    """)


def main():
    print_banner()
    
    if not HAS_FASTAPI:
        print("❌ FastAPI not installed. Please run: pip install fastapi uvicorn")
        return
    
    port = int(os.getenv('ECONOMIC_PORT', 5003))
    
    print(f"🚀 Starting Economic Dashboard on port {port}...")
    print(f"   💰 TWAG Balance: {engine.balance.balance:,}")
    print(f"   🔗 Active Bonds: {len(engine.bonds)}")
    print(f"   🎯 Active Stakes: {len(engine.stakes)}")
    print(f"   💓 Heartbeats: {len(engine.heartbeats)}")
    print()
    
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


if __name__ == "__main__":
    main()
