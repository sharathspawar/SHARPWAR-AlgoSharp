import { useEffect, useRef } from 'react';
import { emitTick } from '../lib/ticks';
import { wsUrl } from '../lib/nse';
import { useTerminalStore } from '../store/useTerminalStore';

export const useWebSocket = () => {
  const socketRef = useRef<WebSocket | null>(null);
  const heartbeatIntervalRef = useRef<number | null>(null);
  const { setConnection, updatePortfolio, addLog, setSocket, addTradeEvent } = useTerminalStore();

  useEffect(() => {
    const url = wsUrl();
    
    const connect = () => {
      const socket = new WebSocket(url);
      
      socket.onopen = () => {
        console.log('Connected to AlgoSharp Backend');
        setConnection(true);
        setSocket(socket);

        // Start heartbeat
        heartbeatIntervalRef.current = window.setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping' }));
          }
        }, 30000);
      };

      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'PORTFOLIO') {
            updatePortfolio(data.payload);
          } else if (data.type === 'LOG') {
            addLog(data.payload);
          } else if (data.type === 'MARKET') {
            const { setMarketUpdate } = useTerminalStore.getState();
            setMarketUpdate({
              symbol: data.payload.symbol,
              price: data.payload.price,
              time: data.payload.time
            });
          } else if (data.type === 'TICK') {
            // Backend sends Unix seconds; anything implausible falls back to receipt time.
            const t = typeof data.time === 'number' && data.time > 1e9 ? data.time * 1000 : Date.now();
            emitTick(data.symbol, data.price, t);
            const { setMarketUpdate } = useTerminalStore.getState();
            setMarketUpdate({
              symbol: data.symbol,
              price: data.price,
              time: Date.now()
            });
          } else if (data.type === 'ORDER') {
            addLog(`ORDER: ${JSON.stringify(data.payload)}`);
            useTerminalStore.getState().addOrder(data.payload);
          } else if (data.type === 'KILL_SWITCH') {
            useTerminalStore.getState().setHalt(Boolean(data.payload?.halted), data.payload?.reason ?? null);
            if (data.payload?.message) addLog(`KILL SWITCH: ${data.payload.message}`);
          } else if (data.type === 'TRADE_EVENT') {
            const { action, symbol, price } = data.payload;
            addLog(`TRADE: ${action} ${symbol} @ ${price}`);
            addTradeEvent(data.payload);
            
            // If equity/pnl are in the payload, update them
            if (data.payload.equity !== undefined) {
              updatePortfolio(data.payload);
            }
          } else if (data.type === 'pong') {
            // Heartbeat response, ignore
          }
        } catch (e) {
          // If not JSON, handle as raw log
          addLog(event.data);
        }
      };

      socket.onclose = () => {
        console.log('Disconnected from AlgoSharp Backend');
        setConnection(false);
        setSocket(null);
        if (heartbeatIntervalRef.current) {
          clearInterval(heartbeatIntervalRef.current);
        }
        // Attempt reconnect after 3s
        setTimeout(connect, 3000);
      };

      socketRef.current = socket;
    };

    connect();

    return () => {
      socketRef.current?.close();
      if (heartbeatIntervalRef.current) {
        clearInterval(heartbeatIntervalRef.current);
      }
    };
  }, []);

  return socketRef.current;
};
