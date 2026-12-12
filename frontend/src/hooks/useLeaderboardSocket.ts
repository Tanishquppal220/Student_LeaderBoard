import { useEffect, useRef, useState, useCallback } from 'react';
import type { LeaderboardEvent } from '../types';

export type ConnectionStatus = 'connected' | 'connecting' | 'disconnected';

interface UseLeaderboardSocketOptions {
  enabled?: boolean;
  onEvent?: (event: LeaderboardEvent) => void;
}

export function useLeaderboardSocket(options: UseLeaderboardSocketOptions = {}) {
  const { enabled = true, onEvent } = options;
  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>('disconnected');
  const [lastEvent, setLastEvent] = useState<LeaderboardEvent | null>(null);
  const [eventHistory, setEventHistory] = useState<LeaderboardEvent[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const heartbeatIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const onEventRef = useRef(onEvent);
  const connectRef = useRef<() => void>(() => {});
  const isMountedRef = useRef(true);

  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  const getWebSocketUrl = useCallback(() => {
    const fallbackApiUrl = ['5173', '3000'].includes(window.location.port)
      ? `${window.location.protocol}//${window.location.hostname}:8000`
      : '';
    const rawApiUrl = (import.meta.env.VITE_API_URL || fallbackApiUrl).replace(
      /\/+$/,
      ''
    );
    if (rawApiUrl) {
      const wsProto = rawApiUrl.startsWith('https') ? 'wss:' : 'ws:';
      const host = rawApiUrl.replace(/^https?:\/\//, '');
      return `${wsProto}//${host}/api/v1/leaderboard/ws`;
    }
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${wsProto}//${window.location.host}/api/v1/leaderboard/ws`;
  }, []);

  const connect = useCallback(() => {
    if (!enabled) return;

    if (
      wsRef.current &&
      (wsRef.current.readyState === WebSocket.OPEN ||
        wsRef.current.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    setConnectionStatus('connecting');
    const url = getWebSocketUrl();

    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnectionStatus('connected');
        reconnectAttemptsRef.current = 0;

        // Setup ping heartbeat every 20 seconds
        if (heartbeatIntervalRef.current) clearInterval(heartbeatIntervalRef.current);
        heartbeatIntervalRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (messageEvent) => {
        try {
          const data: LeaderboardEvent = JSON.parse(messageEvent.data);
          if (data.type === 'PONG') return;

          setLastEvent(data);
          setEventHistory((prev) => [data, ...prev].slice(0, 10));

          if (onEventRef.current) {
            onEventRef.current(data);
          }
        } catch {
          // Ignore non-json messages
        }
      };

      ws.onerror = () => {
        // Will trigger onclose and attempt reconnect
      };

      ws.onclose = () => {
        setConnectionStatus('disconnected');
        if (heartbeatIntervalRef.current) {
          clearInterval(heartbeatIntervalRef.current);
          heartbeatIntervalRef.current = null;
        }

        // Exponential backoff reconnect (only when still mounted and enabled)
        if (enabled && isMountedRef.current) {
          const delay = Math.min(
            1000 * Math.pow(1.5, reconnectAttemptsRef.current),
            10000
          );
          reconnectAttemptsRef.current += 1;
          reconnectTimeoutRef.current = setTimeout(() => {
            if (isMountedRef.current) {
              connectRef.current();
            }
          }, delay);
        }
      };
    } catch {
      setConnectionStatus('disconnected');
    }
  }, [enabled, getWebSocketUrl]);

  useEffect(() => {
    connectRef.current = connect;
  }, [connect]);

  useEffect(() => {
    isMountedRef.current = true;
    if (enabled) {
      connect();
    } else {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setConnectionStatus('disconnected');
    }

    return () => {
      isMountedRef.current = false;
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      if (heartbeatIntervalRef.current) clearInterval(heartbeatIntervalRef.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [enabled, connect]);

  const sendPing = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send('ping');
    }
  }, []);

  return {
    connectionStatus,
    isConnected: connectionStatus === 'connected',
    lastEvent,
    eventHistory,
    sendPing,
  };
}
