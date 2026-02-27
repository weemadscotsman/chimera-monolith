#!/usr/bin/env python3
"""
CHIMERA ORCHESTRATOR v2.0 - ACTUAL SUPERVISION
Real process management with health checks, restarts, and event bus.
"""

import os
import sys
import json
import time
import signal
import psutil
import asyncio
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

class ServiceState(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"

@dataclass
class ServiceDef:
    """Service definition"""
    name: str
    cmd: List[str]
    port: int
    health_endpoint: str
    required: bool = True
    restart_max: int = 3
    restart_window: int = 60  # seconds
    
@dataclass
class ServiceInstance:
    """Running service instance"""
    definition: ServiceDef
    process: Optional[subprocess.Popen] = None
    state: ServiceState = ServiceState.STOPPED
    pid: Optional[int] = None
    start_time: Optional[datetime] = None
    restarts: int = 0
    restart_history: List[datetime] = field(default_factory=list)
    last_health_check: Optional[datetime] = None
    health_failures: int = 0
    
    @property
    def uptime_seconds(self) -> float:
        if not self.start_time:
            return 0
        return (datetime.now() - self.start_time).total_seconds()
    
    def can_restart(self) -> bool:
        """Check if restart is allowed under rate limit"""
        now = datetime.now()
        # Clean old restart history
        self.restart_history = [
            t for t in self.restart_history 
            if (now - t).total_seconds() < self.definition.restart_window
        ]
        return len(self.restart_history) < self.definition.restart_max


class EventBus:
    """Central event dispatcher"""
    
    def __init__(self):
        self.subscribers: Dict[str, List[Callable]] = {}
        self.event_log: List[Dict] = []
        
    def subscribe(self, event_type: str, callback: Callable):
        """Subscribe to event type"""
        if event_type not in self.subscribers:
            self.subscribers[event_type] = []
        self.subscribers[event_type].append(callback)
        
    def publish(self, event_type: str, data: Dict):
        """Publish event to all subscribers"""
        event = {
            "type": event_type,
            "data": data,
            "timestamp": datetime.now().isoformat()
        }
        self.event_log.append(event)
        
        # Notify subscribers
        for callback in self.subscribers.get(event_type, []):
            try:
                callback(event)
            except Exception as e:
                print(f"[EVENT BUS] Subscriber error: {e}")
                
    def get_events(self, since: datetime = None, limit: int = 100) -> List[Dict]:
        """Get recent events"""
        events = self.event_log
        if since:
            events = [e for e in events if datetime.fromisoformat(e["timestamp"]) > since]
        return events[-limit:]


class ChimeraOrchestrator:
    """Real service orchestrator with supervision"""
    
    def __init__(self):
        self.services: Dict[str, ServiceInstance] = {}
        self.event_bus = EventBus()
        self.running = False
        self.health_check_interval = 10  # seconds
        self.shutdown_event = asyncio.Event()
        
        # Define services
        self.service_defs = {
            "gateway": ServiceDef(
                name="Gateway",
                cmd=[sys.executable, "main_secured.py", "gateway"],
                port=7345,
                health_endpoint="/health",
                required=True
            ),
            "api": ServiceDef(
                name="Chimera API",
                cmd=[sys.executable, "chimera_api.py"],
                port=9000,
                health_endpoint="/health",
                required=True
            ),
            "propaganda": ServiceDef(
                name="Propaganda Engine",
                cmd=[sys.executable, "propaganda.py"],
                port=5001,
                health_endpoint="/api/status",
                required=False
            ),
            "cognitive": ServiceDef(
                name="Cognitive Bridge",
                cmd=[sys.executable, "cognitive_bridge.py"],
                port=5002,
                health_endpoint="/api/state",
                required=False
            ),
            "economic": ServiceDef(
                name="Economic Dashboard",
                cmd=[sys.executable, "economic_ui.py"],
                port=5003,
                health_endpoint="/api/status",
                required=False
            ),
            "ui": ServiceDef(
                name="UI Server",
                cmd=[sys.executable, "-m", "http.server", "8080"],
                port=8080,
                health_endpoint="/",
                required=True
            )
        }
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        print(f"\n[ORCHESTRATOR] Received signal {signum}, shutting down...")
        self.shutdown_event.set()
        
    def start_service(self, name: str) -> bool:
        """Start a service with proper tracking"""
        if name not in self.service_defs:
            print(f"[ORCHESTRATOR] Unknown service: {name}")
            return False
            
        definition = self.service_defs[name]
        instance = ServiceInstance(definition=definition)
        
        print(f"[ORCHESTRATOR] Starting {definition.name}...")
        instance.state = ServiceState.STARTING
        
        try:
            process = subprocess.Popen(
                definition.cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                # Create new process group so we can kill it properly
                start_new_session=True
            )
            
            instance.process = process
            instance.pid = process.pid
            instance.start_time = datetime.now()
            instance.state = ServiceState.HEALTHY  # Assume healthy until checked
            
            self.services[name] = instance
            
            # Publish event
            self.event_bus.publish("service.started", {
                "service": name,
                "pid": process.pid
            })
            
            print(f"[ORCHESTRATOR] {definition.name} started (PID: {process.pid})")
            return True
            
        except Exception as e:
            instance.state = ServiceState.FAILED
            print(f"[ORCHESTRATOR] Failed to start {definition.name}: {e}")
            self.event_bus.publish("service.failed", {
                "service": name,
                "error": str(e)
            })
            return False
            
    def stop_service(self, name: str, force: bool = False) -> bool:
        """Stop a service gracefully"""
        if name not in self.services:
            return False
            
        instance = self.services[name]
        if not instance.process:
            return False
            
        print(f"[ORCHESTRATOR] Stopping {instance.definition.name}...")
        
        try:
            # Try graceful shutdown first
            if not force:
                instance.process.terminate()
                try:
                    instance.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    print(f"[ORCHESTRATOR] {name} didn't terminate, forcing...")
                    force = True
                    
            if force:
                # Kill entire process group
                os.killpg(os.getpgid(instance.process.pid), signal.SIGKILL)
                instance.process.wait()
                
            instance.state = ServiceState.STOPPED
            instance.process = None
            instance.pid = None
            
            self.event_bus.publish("service.stopped", {"service": name})
            print(f"[ORCHESTRATOR] {name} stopped")
            return True
            
        except Exception as e:
            print(f"[ORCHESTRATOR] Error stopping {name}: {e}")
            return False
            
    async def health_check(self, name: str) -> bool:
        """Check if service is healthy"""
        import aiohttp
        
        if name not in self.services:
            return False
            
        instance = self.services[name]
        if not instance.process or instance.process.poll() is not None:
            instance.state = ServiceState.FAILED
            return False
            
        definition = instance.definition
        url = f"http://localhost:{definition.port}{definition.health_endpoint}"
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                async with session.get(url) as response:
                    healthy = response.status == 200
                    instance.last_health_check = datetime.now()
                    
                    if healthy:
                        instance.health_failures = 0
                        if instance.state != ServiceState.HEALTHY:
                            instance.state = ServiceState.HEALTHY
                            self.event_bus.publish("service.healthy", {"service": name})
                    else:
                        instance.health_failures += 1
                        if instance.health_failures >= 3:
                            instance.state = ServiceState.DEGRADED
                            
                    return healthy
                    
        except Exception as e:
            instance.health_failures += 1
            if instance.health_failures >= 3:
                instance.state = ServiceState.FAILED
            return False
            
    async def supervise(self):
        """Main supervision loop"""
        print("[ORCHESTRATOR] Supervision started")
        
        while not self.shutdown_event.is_set():
            for name, instance in self.services.items():
                # Check if process died
                if instance.process and instance.process.poll() is not None:
                    exit_code = instance.process.returncode
                    print(f"[ORCHESTRATOR] {name} exited with code {exit_code}")
                    instance.state = ServiceState.FAILED
                    
                    # Attempt restart if allowed
                    if instance.can_restart():
                        print(f"[ORCHESTRATOR] Restarting {name}...")
                        instance.restart_history.append(datetime.now())
                        instance.restarts += 1
                        self.start_service(name)
                    else:
                        print(f"[ORCHESTRATOR] {name} restart limit exceeded!")
                        if instance.definition.required:
                            print("[ORCHESTRATOR] Required service failed, initiating shutdown...")
                            self.shutdown_event.set()
                            
                # Health check
                elif instance.state in [ServiceState.HEALTHY, ServiceState.DEGRADED]:
                    healthy = await self.health_check(name)
                    if not healthy:
                        print(f"[ORCHESTRATOR] {name} health check failed ({instance.health_failures}x)")
                        
            await asyncio.wait_for(
                self.shutdown_event.wait(), 
                timeout=self.health_check_interval
            )
            
    def get_status(self) -> Dict:
        """Get full system status"""
        return {
            "services": {
                name: {
                    "state": instance.state.value,
                    "pid": instance.pid,
                    "uptime": instance.uptime_seconds,
                    "restarts": instance.restarts,
                    "health_failures": instance.health_failures
                }
                for name, instance in self.services.items()
            },
            "event_log_size": len(self.event_bus.event_log),
            "timestamp": datetime.now().isoformat()
        }
        
    async def run(self, services: List[str] = None):
        """Run orchestrator"""
        if services is None:
            services = list(self.service_defs.keys())
            
        print("=" * 60)
        print("CHIMERA ORCHESTRATOR v2.0")
        print("Real Supervision. Real Health Checks. Real Restarts.")
        print("=" * 60)
        
        # Start all services
        for name in services:
            self.start_service(name)
            await asyncio.sleep(1)  # Stagger starts
            
        # Start supervision
        try:
            await self.supervise()
        except asyncio.CancelledError:
            pass
            
        # Shutdown
        print("\n[ORCHESTRATOR] Shutting down all services...")
        for name in list(self.services.keys()):
            self.stop_service(name, force=True)
            
        print("[ORCHESTRATOR] Shutdown complete")


if __name__ == "__main__":
    orchestrator = ChimeraOrchestrator()
    
    # Example: Subscribe to events
    def on_service_started(event):
        print(f"[EVENT] Service started: {event['data']['service']}")
        
    orchestrator.event_bus.subscribe("service.started", on_service_started)
    
    # Run
    asyncio.run(orchestrator.run())
