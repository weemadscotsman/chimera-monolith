"""
MoldySpot Gateway v2.0 - Bleeding Edge AI Agent Platform
Features: Multi-Agent Orchestration, RAG, Real-time Streaming, Plugin System, Advanced Safety
"""
# SPENDING PROTECTION - LOAD FIRST (BEFORE ANYTHING)
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

# Layer 1: HTTP Firewall (blocks network connections)
from http_firewall import install_firewall
install_firewall()

# Layer 2: Spending Blocker (blocks API calls)
from safety_spending import SpendingBlocker
SpendingBlocker.block_all()

import os
import sys
import json
import asyncio
import logging
import secrets
import hashlib
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Callable, AsyncGenerator
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import traceback

# FastAPI & Web
from fastapi import FastAPI, HTTPException, Depends, Request, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import uvicorn

# Load environment
from dotenv import load_dotenv
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[
        logging.FileHandler('logs/gateway.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('moldyspot')

# Security Configuration
API_KEY = os.getenv("MOLDYSPOT_API_KEY") or secrets.token_urlsafe(32)
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(32)
ADMIN_KEY = os.getenv("ADMIN_KEY") or secrets.token_urlsafe(32)

# Rate limiting
limiter = Limiter(key_func=get_remote_address)

# Global state
app_state = {
    'started_at': datetime.now(),
    'requests_served': 0,
    'active_connections': 0,
    'models_loaded': [],
    'plugins_loaded': [],
    'agents': {},
    'sessions': {},
    'knowledge_bases': {},
}

# Import our advanced modules (will create these)
sys.path.insert(0, str(Path(__file__).parent))

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("[START] MoldySpot Gateway v2.0 Starting...")
    
    # Initialize core systems
    from gateway.core.model_router import MultiModelRouter
    from gateway.core.memory_manager import MemoryManager
    from gateway.core.safety_layer import SafetyLayer
    from gateway.core.plugin_manager import PluginManager
    from gateway.core.agent_orchestrator import AgentOrchestrator
    from gateway.core.rag_engine import RAGEngine
    
    app.state.model_router = MultiModelRouter()
    app.state.memory = MemoryManager()
    app.state.safety = SafetyLayer()
    app.state.plugins = PluginManager()
    app.state.orchestrator = AgentOrchestrator()
    app.state.orchestrator.set_dependencies(app.state.model_router, app.state.memory)
    app.state.rag = RAGEngine()
    
    # Load plugins
    await app.state.plugins.discover_plugins()
    app_state['plugins_loaded'] = list(app.state.plugins.plugins.keys())
    
    # Initialize default knowledge base
    await app.state.rag.create_knowledge_base("default", "General purpose knowledge")
    
    # Initialize extreme capabilities (if enabled)
    if os.getenv('ENABLE_EXTREME', 'false').lower() == 'true':
        logger.warning("[WARN] EXTREME CAPABILITIES ENABLED - FULL SYSTEM CONTROL")
        from gateway.extreme.system_control import SystemController, ControlLevel
        from gateway.extreme.process_control import ProcessController
        from gateway.extreme.media_capture import MediaController
        from gateway.extreme.network_control import NetworkController
        
        app.state.system_control = SystemController()
        app.state.process_control = ProcessController()
        app.state.media_control = MediaController()
        app.state.network_control = NetworkController()
        
        # Initialize with OBSERVE level by default (read-only)
        await app.state.system_control.initialize(ControlLevel.OBSERVE)
        await app.state.media_control.initialize()
        
        logger.warning("[WARN] System Control: OBSERVE mode (screen capture only)")
        logger.warning("[WARN] Set EXTREME_CONTROL_LEVEL=INTERACT for mouse/keyboard")
        logger.warning("[WARN] Set EXTREME_CONTROL_LEVEL=FULL for complete control")
    
    logger.info(f"[READY] Gateway Ready | API Key: {API_KEY[:12]}...")
    logger.info(f"[PLUGINS] {len(app_state['plugins_loaded'])} loaded")
    
    yield
    
    # Shutdown
    logger.info("[STOP] Gateway shutting down...")
    await app.state.memory.close()
    await app.state.plugins.unload_all()

# Create FastAPI app
app = FastAPI(
    title="MoldySpot Gateway v2.0",
    description="Bleeding-edge AI Agent Platform with Multi-Agent Orchestration",
    version="2.0.0",
    lifespan=lifespan
)

# Attach rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security headers middleware
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

# Authentication
security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify API token"""
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    if credentials.credentials != API_KEY and credentials.credentials != ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return credentials.credentials

async def verify_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify admin access"""
    if not credentials or credentials.credentials != ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Admin access required")
    return credentials.credentials

# ============================================================================
# HEALTH & STATUS ENDPOINTS
# ============================================================================

@app.get("/health")
@limiter.limit("60/minute")
async def health(request: Request):
    """Health check with full system status"""
    uptime = datetime.now() - app_state['started_at']
    
    return {
        "status": "healthy",
        "version": "2.0.0",
        "uptime_seconds": uptime.total_seconds(),
        "uptime_human": str(uptime).split('.')[0],
        "requests_served": app_state['requests_served'],
        "active_connections": app_state['active_connections'],
        "features": {
            "multi_agent": True,
            "rag": True,
            "streaming": True,
            "plugins": True,
            "memory": True,
            "safety_layer": True,
            "code_execution": True,
            "file_system": True,
            "web_search": True,
        },
        "models": list(app.state.model_router.models.keys()) if hasattr(app.state, 'model_router') else [],
        "plugins": app_state['plugins_loaded'],
    }

@app.get("/api/status")
async def detailed_status(_: str = Depends(verify_token)):
    """Detailed system status"""
    memory_stats = await app.state.memory.get_stats() if hasattr(app.state, 'memory') else {}
    
    return {
        "system": {
            "uptime": str(datetime.now() - app_state['started_at']).split('.')[0],
            "requests": app_state['requests_served'],
            "active_ws": app_state['active_connections'],
        },
        "memory": memory_stats,
        "models": app.state.model_router.get_usage_report() if hasattr(app.state, 'model_router') else {},
        "agents": len(app_state['agents']),
        "sessions": len(app_state['sessions']),
        "knowledge_bases": list(app_state['knowledge_bases'].keys()),
    }

# ============================================================================
# CHAT & COMPLETION ENDPOINTS
# ============================================================================

@app.post("/api/chat")
@limiter.limit("30/minute")
async def chat(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Standard chat completion"""
    app_state['requests_served'] += 1
    
    messages = payload.get('messages', [])
    model = payload.get('model')
    temperature = payload.get('temperature', 0.7)
    max_tokens = payload.get('max_tokens', 2000)
    use_rag = payload.get('use_rag', False)
    kb_id = payload.get('knowledge_base', 'default')
    
    # Enhance with RAG if requested
    if use_rag and messages:
        last_msg = messages[-1]['content'] if messages else ""
        context = await app.state.rag.query(kb_id, last_msg, top_k=3)
        if context:
            rag_prompt = f"""Use the following context to answer the question:
{context}

Question: {last_msg}"""
            messages[-1]['content'] = rag_prompt
    
    result = await app.state.model_router.route_request(
        messages=messages,
        preferred_model=model,
        temperature=temperature,
        max_tokens=max_tokens
    )
    
    if result['success']:
        return {
            "response": result['response']['content'],
            "model": result['model'],
            "fallback_used": result.get('fallback_used', False),
            "usage": result['response'].get('usage', {})
        }
    else:
        raise HTTPException(status_code=503, detail=result['error'])

@app.post("/api/chat/stream")
async def chat_stream(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Streaming chat completion"""
    app_state['requests_served'] += 1
    
    async def generate():
        messages = payload.get('messages', [])
        model = payload.get('model')
        
        # Stream from model
        async for chunk in app.state.model_router.stream_request(messages, model):
            yield f"data: {json.dumps(chunk)}\n\n"
        
        yield "data: [DONE]\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )

# ============================================================================
# AGENT ORCHESTRATION ENDPOINTS
# ============================================================================

@app.post("/api/agents/create")
async def create_agent(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Create a new specialized agent"""
    agent_id = f"agent_{secrets.token_hex(8)}"
    
    agent_config = {
        'id': agent_id,
        'name': payload.get('name', f'Agent {agent_id[:8]}'),
        'type': payload.get('type', 'general'),
        'model': payload.get('model'),
        'system_prompt': payload.get('system_prompt', 'You are a helpful assistant.'),
        'tools': payload.get('tools', ['read_file', 'write_file', 'shell']),
        'auto_approve': payload.get('auto_approve', []),
        'created_at': datetime.now().isoformat(),
    }
    
    app_state['agents'][agent_id] = agent_config
    await app.state.orchestrator.register_agent(agent_config)
    
    return {"agent_id": agent_id, "config": agent_config}

@app.get("/api/agents")
async def list_agents(_: str = Depends(verify_token)):
    """List all agents"""
    return {"agents": list(app_state['agents'].values())}

@app.post("/api/agents/{agent_id}/run")
async def run_agent(agent_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Run an agent with a task"""
    if agent_id not in app_state['agents']:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    task = payload.get('task')
    context = payload.get('context', {})
    
    result = await app.state.orchestrator.execute_task(agent_id, task, context)
    return result

@app.post("/api/agents/{agent_id}/chat")
async def chat_with_agent(agent_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Chat with a specific agent"""
    if agent_id not in app_state['agents']:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    message = payload.get('message')
    session_id = payload.get('session_id')
    
    result = await app.state.orchestrator.chat(agent_id, message, session_id)
    return result

@app.delete("/api/agents/{agent_id}")
async def delete_agent(agent_id: str, _: str = Depends(verify_token)):
    """Delete an agent"""
    if agent_id in app_state['agents']:
        del app_state['agents'][agent_id]
        await app.state.orchestrator.unregister_agent(agent_id)
    return {"status": "deleted"}

# ============================================================================
# TOOL ENDPOINTS
# ============================================================================

@app.post("/api/tools/read_file")
@limiter.limit("100/minute")
async def read_file(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Read file contents"""
    path = payload.get('path')
    offset = payload.get('offset', 0)
    limit = payload.get('limit', 10000)
    
    # Safety check
    safe, reason = await app.state.safety.check_file_access(path, 'read')
    if not safe:
        raise HTTPException(status_code=403, detail=reason)
    
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        content = file_path.read_text(encoding='utf-8', errors='ignore')
        total_lines = content.count('\n') + 1
        
        # Apply offset/limit
        lines = content.split('\n')
        if offset > 0:
            lines = lines[offset:]
        if limit and len(lines) > limit:
            lines = lines[:limit]
            truncated = True
        else:
            truncated = False
        
        return {
            "content": '\n'.join(lines),
            "path": str(file_path),
            "size": file_path.stat().st_size,
            "total_lines": total_lines,
            "truncated": truncated,
            "offset": offset,
            "limit": limit
        }
    except Exception as e:
        logger.error(f"Read file error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tools/write_file")
@limiter.limit("30/minute")
async def write_file(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Write file contents"""
    path = payload.get('path')
    content = payload.get('content')
    append = payload.get('append', False)
    
    # Safety check
    safe, reason = await app.state.safety.check_file_access(path, 'write')
    if not safe:
        raise HTTPException(status_code=403, detail=reason)
    
    try:
        file_path = Path(path).resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        mode = 'a' if append else 'w'
        with open(file_path, mode, encoding='utf-8') as f:
            f.write(content)
        
        return {
            "status": "written",
            "path": str(file_path),
            "bytes_written": len(content.encode('utf-8'))
        }
    except Exception as e:
        logger.error(f"Write file error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tools/list_dir")
@limiter.limit("100/minute")
async def list_dir(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """List directory contents"""
    path = payload.get('path', '.')
    
    safe, reason = await app.state.safety.check_file_access(path, 'read')
    if not safe:
        raise HTTPException(status_code=403, detail=reason)
    
    try:
        dir_path = Path(path).resolve()
        if not dir_path.exists():
            raise HTTPException(status_code=404, detail="Directory not found")
        
        items = []
        for item in dir_path.iterdir():
            stat = item.stat()
            items.append({
                "name": item.name,
                "path": str(item),
                "type": "dir" if item.is_dir() else "file",
                "size": stat.st_size if item.is_file() else None,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "extension": item.suffix if item.is_file() else None
            })
        
        # Sort: dirs first, then files alphabetically
        items.sort(key=lambda x: (0 if x['type'] == 'dir' else 1, x['name'].lower()))
        
        return {
            "path": str(dir_path),
            "items": items,
            "total": len(items)
        }
    except Exception as e:
        logger.error(f"List dir error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tools/shell")
@limiter.limit("20/minute")
async def shell_command(request: Request, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Execute shell command"""
    command = payload.get('command')
    timeout = payload.get('timeout', 30)
    working_dir = payload.get('working_dir')
    
    # Safety check
    check = await app.state.safety.check_shell_command(command)
    if not check.approved:
        raise HTTPException(status_code=403, detail=check.reason)
    
    try:
        import subprocess
        import shlex
        
        # For simple Windows commands, use shell=True
        # For Unix or complex commands, split safely
        use_shell = False
        if os.name == 'nt':
            # Windows built-in commands need shell=True
            win_builtins = ['echo', 'dir', 'type', 'cls', 'copy', 'del', 'mkdir', 'rmdir', 'cd', 'ver']
            cmd_base = command.strip().split()[0].lower() if command else ''
            if cmd_base in win_builtins:
                use_shell = True
        
        if use_shell:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=working_dir
            )
        else:
            # Split command safely
            cmd_parts = shlex.split(command)
            result = subprocess.run(
                cmd_parts,
                shell=False,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=working_dir
            )
        
        return {
            "command": command,
            "stdout": result.stdout[:50000],  # Limit output
            "stderr": result.stderr[:10000],
            "returncode": result.returncode,
            "executed_at": datetime.now().isoformat()
        }
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=408, detail="Command timed out")
    except Exception as e:
        logger.error(f"Shell error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tools/search_files")
async def search_files(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Search files with grep/ripgrep or Python fallback"""
    pattern = payload.get('pattern')
    path = payload.get('path', '.')
    file_pattern = payload.get('file_pattern', '*')
    
    safe, reason = await app.state.safety.check_file_access(path, 'read')
    if not safe:
        raise HTTPException(status_code=403, detail=reason)
    
    try:
        import fnmatch
        import re
        from pathlib import Path
        
        # Python-based search (no external dependencies)
        search_path = Path(path).resolve()
        regex = re.compile(pattern, re.IGNORECASE)
        matches = []
        
        # Find files matching pattern
        if search_path.is_file():
            files = [search_path]
        else:
            files = list(search_path.rglob('*'))
        
        # Filter by file pattern
        filtered_files = [f for f in files if f.is_file() and fnmatch.fnmatch(f.name, file_pattern)]
        
        # Search in files
        for file_path in filtered_files[:100]:  # Limit files
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    for i, line in enumerate(f, 1):
                        if regex.search(line):
                            matches.append({
                                "file": str(file_path),
                                "line": i,
                                "content": line.strip()[:200]
                            })
                            if len(matches) >= 100:  # Limit results
                                break
            except:
                continue
        
        return {
            "pattern": pattern,
            "matches": matches,
            "total": len(matches),
            "truncated": len(matches) >= 100
        }
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# KNOWLEDGE BASE / RAG ENDPOINTS
# ============================================================================

@app.post("/api/kb/create")
async def create_knowledge_base(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Create a new knowledge base"""
    kb_id = payload.get('id') or f"kb_{secrets.token_hex(8)}"
    name = payload.get('name', 'Unnamed KB')
    description = payload.get('description', '')
    
    await app.state.rag.create_knowledge_base(kb_id, name, description)
    app_state['knowledge_bases'][kb_id] = {"name": name, "description": description}
    
    return {"kb_id": kb_id, "name": name, "status": "created"}

@app.get("/api/kb")
async def list_knowledge_bases(_: str = Depends(verify_token)):
    """List all knowledge bases"""
    kbs = await app.state.rag.list_knowledge_bases()
    return {"knowledge_bases": kbs}

@app.post("/api/kb/{kb_id}/ingest")
async def ingest_documents(kb_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Ingest documents into knowledge base"""
    sources = payload.get('sources', [])  # List of file paths or URLs
    
    results = []
    for source in sources:
        try:
            doc_id = await app.state.rag.ingest(kb_id, source)
            results.append({"source": source, "status": "success", "doc_id": doc_id})
        except Exception as e:
            results.append({"source": source, "status": "error", "error": str(e)})
    
    return {"kb_id": kb_id, "results": results}

@app.post("/api/kb/{kb_id}/query")
async def query_knowledge_base(kb_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Query knowledge base"""
    query = payload.get('query')
    top_k = payload.get('top_k', 5)
    
    results = await app.state.rag.query(kb_id, query, top_k)
    return {"query": query, "results": results}

@app.delete("/api/kb/{kb_id}")
async def delete_knowledge_base(kb_id: str, _: str = Depends(verify_token)):
    """Delete knowledge base"""
    await app.state.rag.delete_knowledge_base(kb_id)
    if kb_id in app_state['knowledge_bases']:
        del app_state['knowledge_bases'][kb_id]
    return {"status": "deleted"}

# ============================================================================
# PLUGIN ENDPOINTS
# ============================================================================

@app.get("/api/plugins")
async def list_plugins(_: str = Depends(verify_token)):
    """List all loaded plugins"""
    plugins = await app.state.plugins.list_plugins()
    return {"plugins": plugins}

@app.post("/api/plugins/install")
async def install_plugin(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Install a new plugin"""
    source = payload.get('source')  # URL, path, or code
    plugin_type = payload.get('type', 'local')  # local, url, git
    
    result = await app.state.plugins.install(source, plugin_type)
    return result

@app.post("/api/plugins/{plugin_id}/execute")
async def execute_plugin(plugin_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Execute a plugin action"""
    action = payload.get('action')
    params = payload.get('params', {})
    
    result = await app.state.plugins.execute(plugin_id, action, params)
    return result

@app.delete("/api/plugins/{plugin_id}")
async def uninstall_plugin(plugin_id: str, _: str = Depends(verify_admin)):
    """Uninstall a plugin"""
    await app.state.plugins.uninstall(plugin_id)
    return {"status": "uninstalled"}

# ============================================================================
# MEMORY & SESSION ENDPOINTS
# ============================================================================

@app.post("/api/sessions/create")
async def create_session(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Create a new chat session"""
    session_id = f"sess_{secrets.token_hex(8)}"
    title = payload.get('title', 'New Session')
    
    session = await app.state.memory.create_session(session_id, title)
    app_state['sessions'][session_id] = session
    
    return {"session_id": session_id, "title": title}

@app.get("/api/sessions")
async def list_sessions(_: str = Depends(verify_token)):
    """List all sessions"""
    sessions = await app.state.memory.list_sessions()
    return {"sessions": sessions}

@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str, _: str = Depends(verify_token)):
    """Get session details and messages"""
    session = await app.state.memory.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@app.post("/api/sessions/{session_id}/message")
async def add_message(session_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Add message to session"""
    role = payload.get('role')  # user, assistant, system, tool
    content = payload.get('content')
    metadata = payload.get('metadata', {})
    
    msg_id = await app.state.memory.add_message(session_id, role, content, metadata)
    return {"message_id": msg_id}

@app.post("/api/sessions/{session_id}/search")
async def search_session(session_id: str, payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Search within session"""
    query = payload.get('query')
    results = await app.state.memory.search(query, session_id)
    return {"results": results}

@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str, _: str = Depends(verify_token)):
    """Delete a session"""
    await app.state.memory.delete_session(session_id)
    if session_id in app_state['sessions']:
        del app_state['sessions'][session_id]
    return {"status": "deleted"}

# ============================================================================
# WEBSOCKET ENDPOINTS (REAL-TIME)
# ============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time communication"""
    await websocket.accept()
    app_state['active_connections'] += 1
    
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get('type')
            
            if msg_type == 'chat':
                # Stream chat response
                messages = data.get('messages', [])
                model = data.get('model')
                
                async for chunk in app.state.model_router.stream_request(messages, model):
                    await websocket.send_json({
                        "type": "chunk",
                        "data": chunk
                    })
                
                await websocket.send_json({"type": "done"})
            
            elif msg_type == 'agent_run':
                # Run agent and stream updates
                agent_id = data.get('agent_id')
                task = data.get('task')
                
                async for update in app.state.orchestrator.stream_task(agent_id, task):
                    await websocket.send_json({
                        "type": "agent_update",
                        "data": update
                    })
                
                await websocket.send_json({"type": "agent_done"})
            
            elif msg_type == 'ping':
                await websocket.send_json({"type": "pong"})
    
    except WebSocketDisconnect:
        app_state['active_connections'] -= 1
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        app_state['active_connections'] -= 1

# ============================================================================
# ADMIN ENDPOINTS
# ============================================================================

@app.get("/api/admin/logs")
async def get_logs(lines: int = 100, _: str = Depends(verify_admin)):
    """Get recent logs"""
    try:
        with open('logs/gateway.log', 'r') as f:
            all_lines = f.readlines()
            return {"logs": all_lines[-lines:]}
    except Exception as e:
        return {"logs": [], "error": str(e)}

@app.post("/api/admin/config")
async def update_config(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Update system configuration"""
    try:
        # Update environment variables for API keys (in-memory only for now)
        if 'openrouter_key' in payload and payload['openrouter_key']:
            os.environ['OPENROUTER_API_KEY'] = payload['openrouter_key']
        if 'anthropic_key' in payload and payload['anthropic_key']:
            os.environ['ANTHROPIC_API_KEY'] = payload['anthropic_key']
        if 'openai_key' in payload and payload['openai_key']:
            os.environ['OPENAI_API_KEY'] = payload['openai_key']
        if 'kimi_key' in payload and payload['kimi_key']:
            os.environ['KIMI_API_KEY'] = payload['kimi_key']
        
        # Update feature flags
        if 'full_pc_access' in payload:
            os.environ['FULL_PC_ACCESS'] = str(payload['full_pc_access']).lower()
        if 'auto_approve_reads' in payload:
            os.environ['AUTO_APPROVE_READS'] = str(payload['auto_approve_reads']).lower()
        if 'auto_approve_writes' in payload:
            os.environ['AUTO_APPROVE_WRITES'] = str(payload['auto_approve_writes']).lower()
        
        # Update default model
        if 'default_model' in payload and payload['default_model']:
            os.environ['DEFAULT_MODEL'] = payload['default_model']
        
        # Reload model router to pick up new API keys
        if hasattr(app.state, 'model_router'):
            result = app.state.model_router.reload_models()
            logger.info(f"[CONFIG] Models reloaded: {result['models_loaded']} models")
        
        logger.info("[CONFIG] Settings updated via admin API")
        return {"status": "updated", "models_reloaded": result if hasattr(app.state, 'model_router') else None}
    except Exception as e:
        logger.error(f"[CONFIG] Error updating settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/admin/reload")
async def reload_system(_: str = Depends(verify_admin)):
    """Reload plugins and configuration"""
    await app.state.plugins.discover_plugins()
    return {"status": "reloaded", "plugins": len(app.state.plugins.plugins)}

# ============================================================================
# EXTREME CAPABILITIES ENDPOINTS (DANGER ZONE)
# ============================================================================

def verify_extreme_enabled():
    """Check if extreme capabilities are enabled"""
    if os.getenv('ENABLE_EXTREME', 'false').lower() != 'true':
        raise HTTPException(status_code=403, detail="Extreme capabilities not enabled")
    return True

# System Control Endpoints
@app.get("/api/extreme/status")
async def extreme_status(_: str = Depends(verify_token)):
    """Get extreme capabilities status"""
    enabled = os.getenv('ENABLE_EXTREME', 'false').lower() == 'true'
    return {
        "enabled": enabled,
        "features": {
            "system_control": hasattr(app.state, 'system_control'),
            "process_control": hasattr(app.state, 'process_control'),
            "media_capture": hasattr(app.state, 'media_control'),
            "network_control": hasattr(app.state, 'network_control')
        }
    }

@app.post("/api/extreme/screen/capture")
@limiter.limit("30/minute")
async def screen_capture(request: Request, payload: Dict[str, Any], 
                        _: str = Depends(verify_token)):
    """Capture screen or region"""
    verify_extreme_enabled()
    
    region = payload.get('region')  # [x, y, width, height]
    format = payload.get('format', 'png')
    
    result = await app.state.system_control.capture_screen(
        region=tuple(region) if region else None,
        format=format
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/screen/window")
async def capture_window(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Capture specific window"""
    verify_extreme_enabled()
    
    window_title = payload.get('window_title')
    result = await app.state.system_control.capture_window(window_title)
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/mouse/move")
async def mouse_move(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Move mouse to coordinates (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.system_control.mouse_move(
        x=payload['x'],
        y=payload['y'],
        duration=payload.get('duration', 0.5)
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/mouse/click")
async def mouse_click(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Click mouse (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.system_control.mouse_click(
        x=payload.get('x'),
        y=payload.get('y'),
        button=payload.get('button', 'left'),
        clicks=payload.get('clicks', 1)
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/keyboard/type")
async def type_text(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Type text (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.system_control.type_text(
        text=payload['text'],
        interval=payload.get('interval', 0.01)
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/keyboard/press")
async def key_press(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Press key (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.system_control.key_press(
        key=payload['key'],
        presses=payload.get('presses', 1)
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

# Process Control Endpoints
@app.get("/api/extreme/processes")
async def list_processes(_: str = Depends(verify_token)):
    """List all processes"""
    verify_extreme_enabled()
    
    processes = await app.state.process_control.list_processes()
    return {
        "processes": [
            {
                "pid": p.pid,
                "name": p.name,
                "status": p.status,
                "cpu_percent": p.cpu_percent,
                "memory_mb": round(p.memory_mb, 2),
                "threads": p.threads
            }
            for p in processes[:100]  # Limit output
        ]
    }

@app.get("/api/extreme/processes/{pid}")
async def get_process_details(pid: int, _: str = Depends(verify_token)):
    """Get process details"""
    verify_extreme_enabled()
    
    result = await app.state.process_control.get_process_details(pid)
    return result

@app.post("/api/extreme/processes/{pid}/kill")
async def kill_process(pid: int, payload: Dict[str, Any], 
                      _: str = Depends(verify_admin)):
    """Kill process (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.process_control.kill_process(
        pid=pid,
        force=payload.get('force', False)
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get('error'))

@app.post("/api/extreme/processes/spawn")
async def spawn_process(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Spawn new process (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.process_control.spawn_process(
        command=payload['command'],
        cwd=payload.get('cwd'),
        capture_output=payload.get('capture_output', True)
    )
    
    return result

@app.get("/api/extreme/system")
async def get_system_info(_: str = Depends(verify_token)):
    """Get comprehensive system information"""
    verify_extreme_enabled()
    
    result = await app.state.process_control.get_system_info()
    return result

# Media Control Endpoints
@app.post("/api/extreme/media/speak")
async def speak_text(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Text to speech"""
    verify_extreme_enabled()
    
    result = await app.state.media_control.speak(
        text=payload['text'],
        voice=payload.get('voice', 'default'),
        speed=payload.get('speed', 1.0)
    )
    
    return result

@app.post("/api/extreme/media/beep")
async def beep(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Play beep sound"""
    verify_extreme_enabled()
    
    result = await app.state.media_control.beep(
        frequency=payload.get('frequency', 1000),
        duration=payload.get('duration', 0.2)
    )
    
    return result

# Network Control Endpoints
@app.get("/api/extreme/network/connections")
async def get_network_connections(_: str = Depends(verify_token)):
    """Get network connections"""
    verify_extreme_enabled()
    
    result = await app.state.network_control.get_network_connections()
    return result

@app.get("/api/extreme/network/interfaces")
async def get_network_interfaces(_: str = Depends(verify_token)):
    """Get network interfaces"""
    verify_extreme_enabled()
    
    result = await app.state.network_control.get_network_interfaces()
    return result

@app.post("/api/extreme/network/ping")
async def ping_host(payload: Dict[str, Any], _: str = Depends(verify_token)):
    """Ping host"""
    verify_extreme_enabled()
    
    result = await app.state.network_control.ping(
        target=payload['target'],
        count=payload.get('count', 4)
    )
    
    return result

@app.post("/api/extreme/network/portscan")
async def port_scan(payload: Dict[str, Any], _: str = Depends(verify_admin)):
    """Port scan (ADMIN ONLY)"""
    verify_extreme_enabled()
    
    result = await app.state.network_control.port_scan(
        target=payload['target'],
        ports=payload.get('ports', [22, 80, 443, 8080]),
        timeout=payload.get('timeout', 1.0)
    )
    
    return result

# ============================================================================
# STATIC FILES (UI) - MUST BE LAST
# ============================================================================

# Explicit routes for common static files (before catch-all)
@app.get("/")
async def root():
    """Root endpoint - serves the UI"""
    return FileResponse("ui/static/index.html")

@app.get("/app.js")
async def serve_app_js():
    """Serve the main JavaScript file"""
    return FileResponse("ui/static/app.js", media_type="application/javascript")

# Serve UI static files
if os.path.exists("ui/static"):
    app.mount("/static", StaticFiles(directory="ui/static"), name="static")

# Catch-all: Serve UI at root
@app.get("/{full_path:path}")
async def serve_ui(full_path: str):
    """Serve the web UI"""
    index_file = Path("ui/static/index.html")
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "MoldySpot Gateway v2.0", "docs": "/docs"}

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Run the gateway"""
    import argparse
    parser = argparse.ArgumentParser(description='MoldySpot Gateway v2.0')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=7345, help='Port to bind to')
    parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    args = parser.parse_args()
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    MOLDYSPOT GATEWAY v2.0                      ║
║                                                              ║
║  🚀 URL: http://{args.host}:{args.port}{' ' * (21 - len(args.host) - len(str(args.port)))}║
║  🔐 API Key: {API_KEY[:20]}...{' ' * (17 - min(20, len(API_KEY)))}║
║  📚 API Docs: http://{args.host}:{args.port}/docs{' ' * (13 - len(args.host) - len(str(args.port)))}║
║                                                              ║
║  Features: Multi-Agent • RAG • Streaming • Plugins • Memory  ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    uvicorn.run(
        "gateway.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info"
    )

if __name__ == "__main__":
    main()
