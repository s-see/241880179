import { useEffect, useState, useRef } from 'react';
import type { TaskStatus } from '../types';

const BACKOFF_DELAYS = [1000, 2000, 4000, 8000, 16000];
const MAX_ATTEMPTS = 5;

export function useTaskWebSocket(taskId: string | null) {
  const [status, setStatus] = useState<TaskStatus | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const manualCloseRef = useRef(false);
  const reconnectCountRef = useRef(0);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!taskId) return;

    manualCloseRef.current = false;
    reconnectCountRef.current = 0;

    const wsUrl = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/tasks/${taskId}/stream`;

    const connect = () => {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onmessage = (e) => {
        reconnectCountRef.current = 0;
        setStatus(JSON.parse(e.data));
      };

      ws.onclose = () => {
        if (manualCloseRef.current) return;
        if (reconnectCountRef.current >= MAX_ATTEMPTS) return;
        const delay = BACKOFF_DELAYS[reconnectCountRef.current] ?? BACKOFF_DELAYS[MAX_ATTEMPTS - 1];
        reconnectCountRef.current += 1;
        reconnectTimerRef.current = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      manualCloseRef.current = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [taskId]);

  return status;
}
