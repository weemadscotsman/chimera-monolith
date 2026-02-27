"""
Process Control - Advanced process and memory manipulation
WARNING: Extremely dangerous capabilities
"""
import os
import sys
import psutil
import asyncio
import subprocess
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger('moldyspot.extreme.process')

class ProcessPriority(Enum):
    IDLE = psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 19
    BELOW_NORMAL = psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 10
    NORMAL = psutil.NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
    ABOVE_NORMAL = psutil.ABOVE_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else -5
    HIGH = psutil.HIGH_PRIORITY_CLASS if sys.platform == "win32" else -10
    REALTIME = psutil.REALTIME_PRIORITY_CLASS if sys.platform == "win32" else -20

@dataclass
class ProcessInfo:
    pid: int
    name: str
    status: str
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    create_time: str
    exe: str
    cmdline: List[str]
    threads: int
    connections: int

class ProcessController:
    """
    Advanced process control with comprehensive safety
    """
    
    def __init__(self):
        self.blocked_processes = [
            'csrss.exe', 'wininit.exe', 'services.exe', 'lsass.exe',
            'smss.exe', 'winlogon.exe', 'crss.exe', 'system'
        ]
        self.blocked_commands = [
            'format', 'fdisk', 'diskpart', 'del /f /s /q c:\\',
            'rm -rf /', 'mkfs', 'dd if=', '> /dev/sda'
        ]
        self._callbacks: Dict[int, Callable] = {}
        self._monitored_pids: set = set()
        
    # =================================================================================
    # PROCESS LISTING AND INFO
    # =================================================================================
    
    async def list_processes(self, include_details: bool = False) -> List[ProcessInfo]:
        """List all running processes"""
        processes = []
        
        for proc in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 
                                          'memory_percent', 'memory_info', 'create_time',
                                          'exe', 'cmdline', 'num_threads']):
            try:
                info = proc.info
                processes.append(ProcessInfo(
                    pid=info['pid'],
                    name=info['name'] or "Unknown",
                    status=info['status'],
                    cpu_percent=info['cpu_percent'] or 0.0,
                    memory_percent=info['memory_percent'] or 0.0,
                    memory_mb=(info['memory_info'].rss / 1024 / 1024) if info['memory_info'] else 0.0,
                    create_time=datetime.fromtimestamp(info['create_time']).isoformat() if info['create_time'] else "",
                    exe=info['exe'] or "",
                    cmdline=info['cmdline'] or [],
                    threads=info['num_threads'] or 0,
                    connections=0  # Retrieved separately
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
                
        return sorted(processes, key=lambda p: p.memory_percent, reverse=True)
    
    async def get_process_details(self, pid: int) -> Dict[str, Any]:
        """Get detailed information about a process"""
        try:
            proc = psutil.Process(pid)
            
            with proc.oneshot():
                return {
                    "pid": pid,
                    "name": proc.name(),
                    "exe": proc.exe(),
                    "cmdline": proc.cmdline(),
                    "create_time": datetime.fromtimestamp(proc.create_time()).isoformat(),
                    "status": proc.status(),
                    "cpu_percent": proc.cpu_percent(interval=0.1),
                    "memory_info": {
                        "rss_mb": proc.memory_info().rss / 1024 / 1024,
                        "vms_mb": proc.memory_info().vms / 1024 / 1024,
                        "percent": proc.memory_percent()
                    },
                    "threads": proc.num_threads(),
                    "open_files": [f.path for f in proc.open_files()[:20]],  # Limit for safety
                    "connections": [
                        {
                            "fd": c.fd,
                            "family": str(c.family),
                            "type": str(c.type),
                            "local": c.laddr,
                            "remote": c.raddr if c.raddr else None,
                            "status": c.status
                        }
                        for c in proc.connections()
                    ],
                    "children": [p.pid for p in proc.children()],
                    "parent": proc.ppid(),
                    "nice": proc.nice(),
                    "ionice": proc.ionice() if hasattr(proc, 'ionice') else None,
                    "username": proc.username()
                }
        except psutil.NoSuchProcess:
            return {"error": "Process not found"}
        except psutil.AccessDenied:
            return {"error": "Access denied"}
    
    async def find_processes(self, name_pattern: str) -> List[ProcessInfo]:
        """Find processes by name pattern"""
        import re
        pattern = re.compile(name_pattern, re.IGNORECASE)
        
        all_procs = await self.list_processes()
        return [p for p in all_procs if pattern.search(p.name)]
    
    # =================================================================================
    # PROCESS CONTROL
    # =================================================================================
    
    async def kill_process(self, pid: int, force: bool = False) -> Dict[str, Any]:
        """Kill a process"""
        # Safety check
        if any(bp.lower() in psutil.Process(pid).name().lower() for bp in self.blocked_processes):
            logger.error(f"Attempted to kill protected process: {pid}")
            return {"success": False, "error": "Cannot kill protected system process"}
        
        try:
            proc = psutil.Process(pid)
            name = proc.name()
            
            if force:
                proc.kill()
            else:
                proc.terminate()
                
            logger.warning(f"Process killed: {name} (PID: {pid}, Force: {force})")
            return {"success": True, "pid": pid, "name": name, "force": force}
            
        except psutil.NoSuchProcess:
            return {"success": False, "error": "Process not found"}
        except psutil.AccessDenied:
            return {"success": False, "error": "Access denied"}
    
    async def suspend_process(self, pid: int) -> Dict[str, Any]:
        """Suspend (freeze) a process"""
        try:
            proc = psutil.Process(pid)
            proc.suspend()
            return {"success": True, "pid": pid, "name": proc.name(), "action": "suspended"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def resume_process(self, pid: int) -> Dict[str, Any]:
        """Resume a suspended process"""
        try:
            proc = psutil.Process(pid)
            proc.resume()
            return {"success": True, "pid": pid, "name": proc.name(), "action": "resumed"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def set_priority(self, pid: int, priority: str) -> Dict[str, Any]:
        """Set process priority"""
        try:
            proc = psutil.Process(pid)
            prio = getattr(ProcessPriority, priority.upper(), ProcessPriority.NORMAL)
            proc.nice(prio.value)
            return {"success": True, "pid": pid, "priority": priority}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def set_affinity(self, pid: int, cpus: List[int]) -> Dict[str, Any]:
        """Set CPU affinity (which cores process can use)"""
        try:
            proc = psutil.Process(pid)
            proc.cpu_affinity(cpus)
            return {"success": True, "pid": pid, "cpus": cpus}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # PROCESS SPAWNING
    # =================================================================================
    
    async def spawn_process(self, command: List[str], cwd: Optional[str] = None,
                           env: Optional[Dict[str, str]] = None,
                           capture_output: bool = True) -> Dict[str, Any]:
        """Spawn a new process"""
        # Safety check
        cmd_str = ' '.join(command).lower()
        for blocked in self.blocked_commands:
            if blocked.lower() in cmd_str:
                logger.error(f"Blocked dangerous command: {command}")
                return {"success": False, "error": f"Command blocked for safety: {blocked}"}
        
        try:
            if capture_output:
                process = await asyncio.create_subprocess_exec(
                    *command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                    env={**os.environ, **env} if env else os.environ
                )
                
                stdout, stderr = await process.communicate()
                
                return {
                    "success": process.returncode == 0,
                    "pid": process.pid,
                    "returncode": process.returncode,
                    "stdout": stdout.decode('utf-8', errors='replace')[:10000],
                    "stderr": stderr.decode('utf-8', errors='replace')[:5000]
                }
            else:
                process = await asyncio.create_subprocess_exec(
                    *command,
                    cwd=cwd,
                    env={**os.environ, **env} if env else os.environ
                )
                
                return {
                    "success": True,
                    "pid": process.pid,
                    "message": "Process started (output not captured)"
                }
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def spawn_shell(self, command: str, cwd: Optional[str] = None) -> Dict[str, Any]:
        """Spawn a shell command"""
        # Safety check
        cmd_lower = command.lower()
        for blocked in self.blocked_commands:
            if blocked.lower() in cmd_lower:
                logger.error(f"Blocked dangerous shell command: {command}")
                return {"success": False, "error": f"Command blocked for safety"}
        
        try:
            if sys.platform == "win32":
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
            else:
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd
                )
            
            stdout, stderr = await process.communicate()
            
            return {
                "success": process.returncode == 0,
                "returncode": process.returncode,
                "stdout": stdout.decode('utf-8', errors='replace')[:10000],
                "stderr": stderr.decode('utf-8', errors='replace')[:5000]
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # MEMORY OPERATIONS
    # =================================================================================
    
    async def read_memory(self, pid: int, address: int, size: int) -> Dict[str, Any]:
        """
        Read process memory (requires elevated privileges)
        WARNING: Extremely dangerous
        """
        logger.critical(f"MEMORY READ ATTEMPT: PID={pid}, Address={hex(address)}, Size={size}")
        
        try:
            if sys.platform == "win32":
                import ctypes
                from ctypes import wintypes
                
                # Open process
                PROCESS_VM_READ = 0x0010
                
                kernel32 = ctypes.windll.kernel32
                h_process = kernel32.OpenProcess(PROCESS_VM_READ, False, pid)
                
                if not h_process:
                    return {"success": False, "error": "Failed to open process"}
                
                # Read memory
                buffer = ctypes.create_string_buffer(size)
                bytes_read = ctypes.c_size_t()
                
                result = kernel32.ReadProcessMemory(
                    h_process,
                    ctypes.c_void_p(address),
                    buffer,
                    size,
                    ctypes.byref(bytes_read)
                )
                
                kernel32.CloseHandle(h_process)
                
                if result:
                    return {
                        "success": True,
                        "data": base64.b64encode(buffer.raw).decode(),
                        "bytes_read": bytes_read.value
                    }
                else:
                    return {"success": False, "error": "ReadProcessMemory failed"}
            else:
                # Linux/Mac - requires ptrace
                return {"success": False, "error": "Memory read not implemented for this platform"}
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_memory_map(self, pid: int) -> Dict[str, Any]:
        """Get process memory map"""
        try:
            proc = psutil.Process(pid)
            maps = []
            
            if sys.platform == "linux":
                # Read /proc/pid/maps
                with open(f'/proc/{pid}/maps', 'r') as f:
                    for line in f:
                        parts = line.split()
                        if len(parts) >= 5:
                            addr_range = parts[0].split('-')
                            maps.append({
                                "start": int(addr_range[0], 16),
                                "end": int(addr_range[1], 16),
                                "perms": parts[1],
                                "offset": parts[2],
                                "dev": parts[3],
                                "inode": parts[4],
                                "pathname": ' '.join(parts[5:]) if len(parts) > 5 else ""
                            })
            elif sys.platform == "win32":
                # Use Windows API to enumerate regions
                import ctypes
                from ctypes import wintypes
                
                kernel32 = ctypes.windll.kernel32
                
                PROCESS_QUERY_INFORMATION = 0x0400
                PROCESS_VM_READ = 0x0010
                
                h_process = kernel32.OpenProcess(
                    PROCESS_QUERY_INFORMATION | PROCESS_VM_READ,
                    False, pid
                )
                
                if h_process:
                    address = ctypes.c_void_p(0)
                    mbi = MEMORY_BASIC_STRUCTURE()
                    
                    while kernel32.VirtualQueryEx(h_process, address, ctypes.byref(mbi), ctypes.sizeof(mbi)):
                        if mbi.State == 0x1000:  # MEM_COMMIT
                            maps.append({
                                "base": mbi.BaseAddress,
                                "size": mbi.RegionSize,
                                "protect": mbi.Protect,
                                "state": "committed"
                            })
                        address.value += mbi.RegionSize
                    
                    kernel32.CloseHandle(h_process)
            
            return {"success": True, "maps": maps[:100]}  # Limit output
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # MONITORING
    # =================================================================================
    
    async def start_monitoring(self, pid: int, callback: Callable):
        """Start monitoring a process"""
        self._monitored_pids.add(pid)
        self._callbacks[pid] = callback
        
        async def monitor():
            while pid in self._monitored_pids:
                try:
                    proc = psutil.Process(pid)
                    info = {
                        "pid": pid,
                        "cpu": proc.cpu_percent(),
                        "memory": proc.memory_percent(),
                        "timestamp": datetime.now().isoformat()
                    }
                    callback(info)
                except psutil.NoSuchProcess:
                    callback({"pid": pid, "status": "terminated"})
                    break
                except Exception as e:
                    callback({"pid": pid, "error": str(e)})
                
                await asyncio.sleep(1)
        
        asyncio.create_task(monitor())
        return {"success": True, "message": f"Monitoring started for PID {pid}"}
    
    async def stop_monitoring(self, pid: int):
        """Stop monitoring a process"""
        self._monitored_pids.discard(pid)
        self._callbacks.pop(pid, None)
        return {"success": True}
    
    # =================================================================================
    # SYSTEM INFO
    # =================================================================================
    
    async def get_system_info(self) -> Dict[str, Any]:
        """Get comprehensive system information"""
        return {
            "boot_time": datetime.fromtimestamp(psutil.boot_time()).isoformat(),
            "cpu": {
                "count_physical": psutil.cpu_count(logical=False),
                "count_logical": psutil.cpu_count(logical=True),
                "percent": psutil.cpu_percent(interval=0.1),
                "freq": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None
            },
            "memory": {
                "total_gb": psutil.virtual_memory().total / (1024**3),
                "available_gb": psutil.virtual_memory().available / (1024**3),
                "percent": psutil.virtual_memory().percent
            },
            "disk": [
                {
                    "device": p.device,
                    "mountpoint": p.mountpoint,
                    "fstype": p.fstype,
                    "total_gb": psutil.disk_usage(p.mountpoint).total / (1024**3),
                    "used_gb": psutil.disk_usage(p.mountpoint).used / (1024**3),
                    "free_gb": psutil.disk_usage(p.mountpoint).free / (1024**3),
                    "percent": psutil.disk_usage(p.mountpoint).percent
                }
                for p in psutil.disk_partitions()
            ],
            "network": {
                "io_counters": psutil.net_io_counters()._asdict(),
                "connections": len(psutil.net_connections()),
                "interfaces": list(psutil.net_if_addrs().keys())
            },
            "process_count": len(psutil.pids())
        }

# Windows-specific structures
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    
    class MEMORY_BASIC_STRUCTURE(ctypes.Structure):
        _fields_ = [
            ("BaseAddress", ctypes.c_void_p),
            ("AllocationBase", ctypes.c_void_p),
            ("AllocationProtect", wintypes.DWORD),
            ("RegionSize", ctypes.c_size_t),
            ("State", wintypes.DWORD),
            ("Protect", wintypes.DWORD),
            ("Type", wintypes.DWORD)
        ]
