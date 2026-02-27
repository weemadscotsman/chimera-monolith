import { useEffect, useRef, useState, useCallback } from 'react';
import * as nacl from 'tweetnacl';
import { encodeBase64, decodeBase64 } from 'tweetnacl-util';

interface WSMessage {
  type: string;
  [key: string]: any;
}

// Maximum message size in bytes (1MB)
const MAX_MESSAGE_SIZE = 1024 * 1024;

export function useWS(pubkey?: string, privkey?: string) {
  const [connected, setConnected] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [lastMessage, setLastMessage] = useState<WSMessage | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const retriesRef = useRef(0);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mountedRef = useRef(true);

  const connect = useCallback(() => {
    // Use secure WebSocket (wss://) in production, ws:// only for localhost dev
    const isLocalhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
    const defaultWsUrl = isLocalhost ? 'ws://localhost:3001/ws' : 'wss://localhost:3001/ws';
    const wsUrl = import.meta.env.VITE_WS_URL || defaultWsUrl;
    
    // Security check: enforce wss:// in production environments
    if (!isLocalhost && wsUrl.startsWith('ws://')) {
      console.error('[WS] Security Error: Cannot use unencrypted ws:// in production. Use wss://');
      return;
    }
    
    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        retriesRef.current = 0;
        console.log('[WS] Connected');
        
        // Authenticate if credentials provided
        if (pubkey && privkey) {
          const timestamp = Date.now();
          const message = `ws_auth_${pubkey}_${timestamp}`;
          const messageBytes = new TextEncoder().encode(message);
          const privkeyBytes = decodeBase64(privkey);
          const signature = encodeBase64(nacl.sign.detached(messageBytes, privkeyBytes));
          
          ws.send(JSON.stringify({
            type: 'IDENTIFY',
            pubkey,
            timestamp,
            signature
          }));
        }
      };

      ws.onclose = () => {
        setConnected(false);
        wsRef.current = null;
        
        // Clear any existing reconnect timeout
        if (reconnectTimeoutRef.current) {
          clearTimeout(reconnectTimeoutRef.current);
          reconnectTimeoutRef.current = null;
        }
        
        // Don't reconnect if component is unmounted
        if (!mountedRef.current) {
          console.log('[WS] Component unmounted, skipping reconnect');
          return;
        }
        
        // Exponential backoff reconnect
        retriesRef.current++;
        const delay = Math.min(30000, 1000 * Math.pow(2, retriesRef.current));
        
        console.log(`[WS] Disconnected. Reconnecting in ${delay}ms...`);
        
        reconnectTimeoutRef.current = setTimeout(() => {
          if (mountedRef.current) {
            connect();
          }
        }, delay);
      };

      ws.onerror = (err) => {
        console.error('[WS] Error:', err);
        ws.close(); // Triggers onclose -> reconnect
      };

      ws.onmessage = (ev: MessageEvent) => {
        try {
          // Check message size limit
          const dataSize = typeof ev.data === 'string' ? ev.data.length : ev.data.size || 0;
          if (dataSize > MAX_MESSAGE_SIZE) {
            console.error(`[WS] Message size ${dataSize} exceeds limit ${MAX_MESSAGE_SIZE}`);
            return;
          }
          
          const msg = JSON.parse(ev.data);
          
          // Validate message structure
          if (!msg || typeof msg !== 'object' || !msg.type || typeof msg.type !== 'string') {
            console.error('[WS] Invalid message structure:', msg);
            return;
          }
          
          // Track authentication status
          if (msg.type === 'IDENTIFIED' && msg.authenticated) {
            setAuthenticated(true);
            console.log('[WS] Authenticated as', msg.pubkey?.slice(0, 16) + '...');
          }
          
          if (msg.type === 'ERROR') {
            console.error('[WS] Server error:', msg.error);
          }
          
          setLastMessage(msg);
        } catch (err) {
          console.error('[WS] Failed to parse message:', err);
          setLastMessage({ type: 'RAW', data: ev.data });
        }
      };
    } catch (e) {
      console.error('[WS] Failed to create connection:', e);
      // Retry on failure
      reconnectTimeoutRef.current = setTimeout(() => {
        connect();
      }, 5000);
    }
  }, [pubkey, privkey]);

  useEffect(() => {
    mountedRef.current = true;
    connect();

    return () => {
      mountedRef.current = false;
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect]);

  // Helper to send messages
  const send = useCallback((msg: object) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
      return true;
    }
    return false;
  }, []);

  return { connected, authenticated, lastMessage, send };
}
