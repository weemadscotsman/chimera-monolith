"""
Network Control - Packet capture, manipulation, and monitoring
WARNING: These capabilities can violate network security policies
"""
import socket
import asyncio
import struct
import binascii
from typing import Optional, List, Dict, Any, Callable, Tuple
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger('moldyspot.extreme.network')

class Protocol(Enum):
    TCP = socket.IPPROTO_TCP
    UDP = socket.IPPROTO_UDP
    ICMP = socket.IPPROTO_ICMP

@dataclass
class PacketInfo:
    timestamp: str
    src_ip: str
    dst_ip: str
    src_port: Optional[int]
    dst_port: Optional[int]
    protocol: str
    length: int
    payload_hex: str
    flags: Optional[str] = None

class NetworkController:
    """
    Network packet capture and manipulation
    Requires administrator/root privileges
    """
    
    def __init__(self):
        self._capturing = False
        self._socket = None
        self._packet_handlers: List[Callable] = []
        self._captured_packets: List[PacketInfo] = []
        self._filters = {
            "protocols": [],
            "ports": [],
            "ips": []
        }
        
    # =================================================================================
    # PACKET CAPTURE (Requires Admin/Root)
    # =================================================================================
    
    async def start_packet_capture(self, interface: Optional[str] = None,
                                   promiscuous: bool = False) -> Dict[str, Any]:
        """
        Start capturing network packets
        WARNING: Requires administrator privileges
        """
        logger.critical("PACKET CAPTURE STARTED - PROMISCUOUS MODE" if promiscuous else "PACKET CAPTURE STARTED")
        
        try:
            if sys.platform == "win32":
                # Windows raw socket
                self._socket = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IP)
                self._socket.bind((interface or socket.gethostbyname(socket.gethostname()), 0))
                self._socket.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
                if promiscuous:
                    self._socket.ioctl(socket.SIO_RCVALL, socket.RCVALL_ON)
            else:
                # Linux/Mac raw socket
                self._socket = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(3))
            
            self._socket.setblocking(False)
            self._capturing = True
            
            # Start capture loop
            asyncio.create_task(self._capture_loop())
            
            return {
                "success": True,
                "interface": interface or "default",
                "promiscuous": promiscuous,
                "message": "Packet capture started - use stop_packet_capture() to end"
            }
            
        except PermissionError:
            return {
                "success": False,
                "error": "Permission denied - packet capture requires administrator/root privileges"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _capture_loop(self):
        """Internal capture loop"""
        while self._capturing and self._socket:
            try:
                # Non-blocking receive
                packet = await asyncio.get_event_loop().sock_recv(self._socket, 65535)
                
                if packet:
                    parsed = self._parse_packet(packet)
                    
                    # Apply filters
                    if self._should_capture(parsed):
                        self._captured_packets.append(parsed)
                        
                        # Call handlers
                        for handler in self._packet_handlers:
                            try:
                                handler(parsed)
                            except Exception as e:
                                logger.error(f"Packet handler error: {e}")
                        
                        # Limit buffer size
                        if len(self._captured_packets) > 10000:
                            self._captured_packets = self._captured_packets[-5000:]
                            
            except BlockingIOError:
                await asyncio.sleep(0.001)
            except Exception as e:
                logger.error(f"Capture error: {e}")
                await asyncio.sleep(0.1)
    
    def _parse_packet(self, packet: bytes) -> PacketInfo:
        """Parse raw packet"""
        # Parse IP header
        ip_header = packet[:20]
        iph = struct.unpack('!BBHHHBBH4s4s', ip_header)
        
        version_ihl = iph[0]
        version = version_ihl >> 4
        ihl = version_ihl & 0xF
        iph_length = ihl * 4
        
        protocol = iph[6]
        src_addr = socket.inet_ntoa(iph[8])
        dst_addr = socket.inet_ntoa(iph[9])
        
        src_port = None
        dst_port = None
        flags = None
        
        # Parse transport layer
        if protocol == socket.IPPROTO_TCP:
            tcp_header = packet[iph_length:iph_length+20]
            tcph = struct.unpack('!HHLLBBHHH', tcp_header)
            src_port = tcph[0]
            dst_port = tcph[1]
            flags = self._parse_tcp_flags(tcph[5])
            protocol_name = "TCP"
        elif protocol == socket.IPPROTO_UDP:
            udp_header = packet[iph_length:iph_length+8]
            udph = struct.unpack('!HHHH', udp_header)
            src_port = udph[0]
            dst_port = udph[1]
            protocol_name = "UDP"
        elif protocol == socket.IPPROTO_ICMP:
            protocol_name = "ICMP"
        else:
            protocol_name = f"OTHER({protocol})"
        
        return PacketInfo(
            timestamp=datetime.now().isoformat(),
            src_ip=src_addr,
            dst_ip=dst_addr,
            src_port=src_port,
            dst_port=dst_port,
            protocol=protocol_name,
            length=len(packet),
            payload_hex=binascii.hexlify(packet[iph_length:]).decode()[:200],
            flags=flags
        )
    
    def _parse_tcp_flags(self, flag_byte: int) -> str:
        """Parse TCP flags"""
        flags = []
        if flag_byte & 0x01: flags.append("FIN")
        if flag_byte & 0x02: flags.append("SYN")
        if flag_byte & 0x04: flags.append("RST")
        if flag_byte & 0x08: flags.append("PSH")
        if flag_byte & 0x10: flags.append("ACK")
        if flag_byte & 0x20: flags.append("URG")
        return "|".join(flags) if flags else "NONE"
    
    def _should_capture(self, packet: PacketInfo) -> bool:
        """Check if packet passes filters"""
        if self._filters["protocols"] and packet.protocol not in self._filters["protocols"]:
            return False
        if self._filters["ports"]:
            ports = [p for p in [packet.src_port, packet.dst_port] if p]
            if not any(p in self._filters["ports"] for p in ports):
                return False
        if self._filters["ips"]:
            if packet.src_ip not in self._filters["ips"] and packet.dst_ip not in self._filters["ips"]:
                return False
        return True
    
    async def stop_packet_capture(self) -> Dict[str, Any]:
        """Stop packet capture"""
        self._capturing = False
        
        if self._socket:
            try:
                if sys.platform == "win32":
                    self._socket.ioctl(socket.SIO_RCVALL, socket.RCVALL_OFF)
            except:
                pass
            self._socket.close()
            self._socket = None
        
        logger.info("Packet capture stopped")
        return {"success": True, "packets_captured": len(self._captured_packets)}
    
    async def get_captured_packets(self, limit: int = 100,
                                    protocol: Optional[str] = None) -> List[Dict]:
        """Get recently captured packets"""
        packets = self._captured_packets
        
        if protocol:
            packets = [p for p in packets if p.protocol == protocol.upper()]
        
        return [
            {
                "timestamp": p.timestamp,
                "src": f"{p.src_ip}:{p.src_port}" if p.src_port else p.src_ip,
                "dst": f"{p.dst_ip}:{p.dst_port}" if p.dst_port else p.dst_ip,
                "protocol": p.protocol,
                "length": p.length,
                "flags": p.flags,
                "payload_preview": p.payload_hex[:50]
            }
            for p in packets[-limit:]
        ]
    
    def set_capture_filter(self, protocols: List[str] = None,
                          ports: List[int] = None,
                          ips: List[str] = None):
        """Set capture filters"""
        if protocols:
            self._filters["protocols"] = [p.upper() for p in protocols]
        if ports:
            self._filters["ports"] = ports
        if ips:
            self._filters["ips"] = ips
    
    def add_packet_handler(self, handler: Callable):
        """Add a callback for captured packets"""
        self._packet_handlers.append(handler)
    
    # =================================================================================
    # NETWORK SCANNING
    # =================================================================================
    
    async def port_scan(self, target: str, ports: List[int],
                       timeout: float = 1.0) -> Dict[str, Any]:
        """Scan ports on target host"""
        logger.warning(f"PORT SCAN: {target} ports {ports}")
        
        open_ports = []
        
        async def check_port(port: int):
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(target, port),
                    timeout=timeout
                )
                writer.close()
                await writer.wait_closed()
                return port
            except:
                return None
        
        # Scan ports concurrently
        tasks = [check_port(p) for p in ports]
        results = await asyncio.gather(*tasks)
        
        open_ports = [p for p in results if p is not None]
        
        return {
            "success": True,
            "target": target,
            "scanned": len(ports),
            "open_ports": open_ports
        }
    
    async def ping(self, target: str, count: int = 4) -> Dict[str, Any]:
        """Ping a host"""
        import subprocess
        
        try:
            if sys.platform == "win32":
                cmd = ['ping', '-n', str(count), target]
            else:
                cmd = ['ping', '-c', str(count), target]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            return {
                "success": result.returncode == 0,
                "target": target,
                "output": result.stdout,
                "returncode": result.returncode
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def traceroute(self, target: str, max_hops: int = 30) -> Dict[str, Any]:
        """Trace route to target"""
        import subprocess
        
        try:
            if sys.platform == "win32":
                cmd = ['tracert', '-h', str(max_hops), target]
            else:
                cmd = ['traceroute', '-m', str(max_hops), target]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            
            return {
                "success": result.returncode == 0,
                "target": target,
                "output": result.stdout
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # SOCKET OPERATIONS
    # =================================================================================
    
    async def create_raw_socket(self, protocol: str = "tcp") -> Dict[str, Any]:
        """Create a raw socket (requires admin)"""
        try:
            if protocol.lower() == "tcp":
                sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_TCP)
            elif protocol.lower() == "udp":
                sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
            elif protocol.lower() == "icmp":
                sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
            else:
                return {"success": False, "error": f"Unsupported protocol: {protocol}"}
            
            sock.setblocking(False)
            
            return {
                "success": True,
                "socket_fd": sock.fileno(),
                "protocol": protocol
            }
            
        except PermissionError:
            return {"success": False, "error": "Raw sockets require administrator privileges"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_network_connections(self) -> Dict[str, Any]:
        """Get all network connections"""
        try:
            import psutil
            
            connections = []
            for conn in psutil.net_connections():
                connections.append({
                    "fd": conn.fd,
                    "family": str(conn.family),
                    "type": str(conn.type),
                    "local": f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else None,
                    "remote": f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else None,
                    "status": conn.status,
                    "pid": conn.pid
                })
            
            return {"success": True, "connections": connections}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def get_network_interfaces(self) -> Dict[str, Any]:
        """Get network interface information"""
        try:
            import psutil
            
            interfaces = {}
            for name, addrs in psutil.net_if_addrs().items():
                interfaces[name] = {
                    "addresses": [
                        {
                            "family": str(addr.family),
                            "address": addr.address,
                            "netmask": addr.netmask,
                            "broadcast": addr.broadcast
                        }
                        for addr in addrs
                    ],
                    "stats": psutil.net_if_stats().get(name, {})._asdict() if name in psutil.net_if_stats() else {}
                }
            
            return {"success": True, "interfaces": interfaces}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # =================================================================================
    # DNS OPERATIONS
    # =================================================================================
    
    async def dns_lookup(self, hostname: str, record_type: str = "A") -> Dict[str, Any]:
        """Perform DNS lookup"""
        try:
            import dns.resolver
            
            resolver = dns.resolver.Resolver()
            answers = resolver.resolve(hostname, record_type)
            
            return {
                "success": True,
                "hostname": hostname,
                "record_type": record_type,
                "answers": [str(rdata) for rdata in answers]
            }
            
        except ImportError:
            # Fallback to socket
            try:
                import socket
                result = socket.gethostbyname_ex(hostname)
                return {
                    "success": True,
                    "hostname": result[0],
                    "aliases": result[1],
                    "addresses": result[2]
                }
            except Exception as e:
                return {"success": False, "error": str(e)}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def reverse_dns(self, ip: str) -> Dict[str, Any]:
        """Perform reverse DNS lookup"""
        try:
            import socket
            hostname = socket.gethostbyaddr(ip)
            return {
                "success": True,
                "ip": ip,
                "hostname": hostname[0],
                "aliases": hostname[1]
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

import sys
