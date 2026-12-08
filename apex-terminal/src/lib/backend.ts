/** Backend trading state (kill switch, recorded orders) and the kill-switch calls. */
import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { API_BASE } from './nse';
import { useTerminalStore, type OrderRecord } from '../store/useTerminalStore';

interface BackendState {
  trading_halted: boolean;
  halt_reason: string | null;
  orders: OrderRecord[];
}

export interface KillReport {
  halted: boolean;
  broker_connected: boolean;
  message: string;
  monitoring_stopped: string[];
  cancelled: { order_id: string; symbol: string }[];
  squared_off: { symbol: string; side: string; qty: number; order_id: string; average_price?: number | null }[];
  /** Accepted by Kite but not executed within the confirm window: the position may still be open. */
  pending?: { symbol: string; side: string; qty: number; order_id: string; message: string }[];
  failures: { step: string; symbol?: string; order_id?: string; error: string }[];
}

/** Keeps the store's halt flag and order list in step with the backend (WebSocket pushes changes; this covers reloads and missed events). */
export function useSyncBackendState() {
  const { setHalt, setOrders } = useTerminalStore();
  const { data } = useQuery({
    queryKey: ['backend', 'state'],
    queryFn: async () => {
      const res = await fetch(`${API_BASE}/state`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return (await res.json()) as BackendState;
    },
    refetchInterval: 15_000,
  });
  useEffect(() => {
    if (!data) return;
    setHalt(data.trading_halted, data.halt_reason);
    setOrders(data.orders ?? []);
  }, [data, setHalt, setOrders]);
}

export async function killAll(): Promise<KillReport> {
  const res = await fetch(`${API_BASE}/order/killall`, { method: 'POST' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function resumeTrading(): Promise<void> {
  const res = await fetch(`${API_BASE}/order/resume`, { method: 'POST' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}

export function describeKill(r: KillReport): string {
  const lines = [r.message];
  if (r.monitoring_stopped.length) lines.push(`Stopped SL/target monitoring: ${r.monitoring_stopped.join(', ')}`);
  r.cancelled.forEach(c => lines.push(`Cancelled ${c.order_id} ${c.symbol ?? ''}`));
  r.squared_off.forEach(p => lines.push(`CLOSED ${p.side} ${p.qty} ${p.symbol} → ${p.order_id}${p.average_price ? ` @ ₹${p.average_price}` : ''}`));
  (r.pending ?? []).forEach(p => lines.push(`NOT YET EXECUTED ${p.side} ${p.qty} ${p.symbol} (${p.order_id}): ${p.message}`));
  r.failures.forEach(f => lines.push(`FAILED ${f.step} ${f.symbol ?? f.order_id ?? ''}: ${f.error}`));
  return lines.join('\n');
}
