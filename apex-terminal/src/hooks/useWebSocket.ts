import { useEffect, useRef } from 'react';
import { useTerminalStore } from '../store/useTerminalStore';

export const useWebSocket = () => {
  const socketRef = useRef<WebSocket | null>(null);
  const { setConnection, updatePortfolio, addLog } = useTerminalStore();

  useEffect(() => {
    // In production this would be the actual backend URL
    const wsUrl = `ws://${window.location.hostname}:8000/ws`;
    
    const connect = () => {
      const socket = new WebSocket(wsUrl);
      
      socket.onopen = () => {
        console.log('Connected to Apex Backend');
        setConnection(true);
      };

      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'PORTFOLIO') {
            updatePortfolio(data.payload);
          } else if (data.type === 'LOG') {
            addLog(data.payload);
          } else if (data.type === 'MARKET') {
            // handle market updates
          }
        } catch (e) {
          // If not JSON, handle as raw log
          addLog(event.data);
        }
      };

      socket.onclose = () => {
        console.log('Disconnected from Apex Backend');
        setConnection(false);
        // Attempt reconnect after 3s
        setTimeout(connect, 3000);
      };

      socketRef.current = socket;
    };

    connect();

    return () => {
      socketRef.current?.close();
    };
  }, []);

  return socketRef.current;
};
