import clsx from 'clsx';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { API_BASE, fmtPrice } from '../lib/nse';

interface PaperPosition { symbol: string; direction: string; qty: number; entry_price: number; stop: number | null; target: number | null; ltp: number | null; unrealized: number; entry_time: string }
interface PaperTrade { symbol: string; direction: string; qty: number; entry_time: string; entry_price: number; exit_time: string; exit_price: number; exit_reason: string; net_pnl: number; charges: number }
interface PaperStatus {
  mode: 'paper'; running: boolean; angel_connected: boolean; symbols: string[]; dropped_symbols: string[];
  last_poll: string | null; entries_today: number; day_pnl: number; realized_pnl: number; unrealized_pnl: number;
  entry_block: string | null; limits: { max_trades_per_day: number; max_daily_loss: number; max_open_positions: number };
  open_positions: PaperPosition[]; trades: PaperTrade[]; blocked_recent: { time: string; symbol: string; action: string; reason: string }[];
  errors_recent: string[];
}

const hhmm = (iso: string | null) => (iso ? iso.slice(11, 16) : '—');
const pnlClass = (v: number) => (v > 0 ? 'text-gain-green' : v < 0 ? 'text-loss-red' : 'text-text-secondary');
const rupees = (v: number) => `${v < 0 ? '−' : ''}₹${fmtPrice(Math.abs(v))}`;

/** Paper trading: the strategy on live Angel data with simulated fills. No real orders. */
const PaperTrading = () => {
  const qc = useQueryClient();
  const { data, isError } = useQuery({
    queryKey: ['paper', 'status'],
    queryFn: async () => {
      const r = await fetch(`${API_BASE}/api/v1/paper/status`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return (await r.json()) as PaperStatus;
    },
    refetchInterval: 10_000,
  });

  const act = async (what: 'start' | 'stop') => {
    if (what === 'stop' && !window.confirm('Stop paper trading? Open paper positions will be closed.')) return;
    const r = await fetch(`${API_BASE}/api/v1/paper/${what}`, { method: 'POST' });
    if (!r.ok) alert((await r.json().catch(() => ({}))).detail ?? `HTTP ${r.status}`);
    qc.invalidateQueries({ queryKey: ['paper', 'status'] });
  };

  if (isError) return <div className="p-4 text-[11px] text-loss-red">Backend unavailable.</div>;
  if (!data) return <div className="p-4 text-[11px] text-text-muted">Loading…</div>;

  const state = !data.angel_connected
    ? { text: 'Waiting for Angel One: add the ANGEL_* keys to apex_terminal/.env and restart the backend', cls: 'text-text-muted' }
    : data.running ? { text: 'Running on live Angel data', cls: 'text-gain-green' } : { text: 'Stopped', cls: 'text-text-muted' };

  return (
    <div className="p-2 text-[10px] flex flex-col space-y-2">
      <div className="flex items-center flex-wrap gap-x-4 gap-y-1">
        <span className="px-1.5 py-0.5 rounded border border-accent-amber/40 text-accent-amber font-bold">PAPER · NO REAL ORDERS</span>
        <span className={clsx('font-bold', state.cls)}>{state.text}</span>
        <span className="text-text-muted">Day P&amp;L <b className={pnlClass(data.day_pnl)}>{rupees(data.day_pnl)}</b></span>
        <span className="text-text-muted">Entries {data.entries_today}/{data.limits.max_trades_per_day}</span>
        <span className="text-text-muted">Loss limit {rupees(-data.limits.max_daily_loss)}</span>
        <span className="text-text-muted">Last candle check {hhmm(data.last_poll)}</span>
        {data.entry_block && <span className="text-loss-red font-bold">New entries blocked: {data.entry_block}</span>}
        <span className="ml-auto">
          {data.running
            ? <button onClick={() => act('stop')} className="px-2 py-0.5 rounded border border-border-dark text-text-secondary hover:text-white">Stop</button>
            : <button onClick={() => act('start')} disabled={!data.angel_connected} className="px-2 py-0.5 rounded border border-accent-amber text-accent-amber disabled:opacity-40 disabled:cursor-not-allowed">Start</button>}
        </span>
      </div>
      {data.dropped_symbols.length > 0 && (
        <div className="text-loss-red">Not found at Angel (renamed or delisted?), not traded: {data.dropped_symbols.join(', ')}</div>
      )}

      <table className="w-full text-left">
        <thead><tr className="text-text-muted uppercase text-[9px] font-bold border-b border-border-dark">
          <th className="py-1 px-2">Open</th><th className="px-2">Side</th><th className="px-2">Qty</th><th className="px-2">Entry</th>
          <th className="px-2">LTP</th><th className="px-2">Stop (at broker)</th><th className="px-2">Target</th><th className="px-2">Unrealised</th><th className="px-2">Since</th>
        </tr></thead>
        <tbody>
          {data.open_positions.length === 0 && <tr><td colSpan={9} className="py-2 px-2 text-text-muted italic">No open paper positions.</td></tr>}
          {data.open_positions.map(p => (
            <tr key={p.symbol} className="border-b border-border-dark/30 font-number">
              <td className="py-1 px-2 font-bold font-sans">{p.symbol}</td>
              <td className={clsx('px-2', p.direction === 'LONG' ? 'text-gain-green' : 'text-loss-red')}>{p.direction}</td>
              <td className="px-2">{p.qty}</td><td className="px-2">{fmtPrice(p.entry_price)}</td><td className="px-2">{fmtPrice(p.ltp)}</td>
              <td className="px-2">{fmtPrice(p.stop)}</td><td className="px-2">{fmtPrice(p.target)}</td>
              <td className={clsx('px-2', pnlClass(p.unrealized))}>{rupees(p.unrealized)}</td><td className="px-2">{hhmm(p.entry_time)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <table className="w-full text-left">
        <thead><tr className="text-text-muted uppercase text-[9px] font-bold border-b border-border-dark">
          <th className="py-1 px-2">Closed today</th><th className="px-2">Side</th><th className="px-2">Qty</th><th className="px-2">Entry</th>
          <th className="px-2">Exit</th><th className="px-2">Why</th><th className="px-2">Charges</th><th className="px-2">Net P&amp;L</th><th className="px-2">Time</th>
        </tr></thead>
        <tbody>
          {data.trades.length === 0 && <tr><td colSpan={9} className="py-2 px-2 text-text-muted italic">No closed paper trades today.</td></tr>}
          {[...data.trades].reverse().map((t, i) => (
            <tr key={`${t.symbol}-${t.exit_time}-${i}`} className="border-b border-border-dark/30 font-number">
              <td className="py-1 px-2 font-bold font-sans">{t.symbol}</td>
              <td className={clsx('px-2', t.direction === 'LONG' ? 'text-gain-green' : 'text-loss-red')}>{t.direction}</td>
              <td className="px-2">{t.qty}</td><td className="px-2">{fmtPrice(t.entry_price)}</td><td className="px-2">{fmtPrice(t.exit_price)}</td>
              <td className="px-2 font-sans">{t.exit_reason}</td><td className="px-2">{rupees(t.charges)}</td>
              <td className={clsx('px-2 font-bold', pnlClass(t.net_pnl))}>{rupees(t.net_pnl)}</td><td className="px-2">{hhmm(t.entry_time)}–{hhmm(t.exit_time)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {(data.blocked_recent.length > 0 || data.errors_recent.length > 0) && (
        <div className="text-text-muted space-y-0.5">
          {data.blocked_recent.slice(-5).map((b, i) => <div key={`b${i}`}>{hhmm(b.time)} blocked {b.action} {b.symbol}: {b.reason}</div>)}
          {data.errors_recent.slice(-5).map((e, i) => <div key={`e${i}`} className="text-loss-red">{e}</div>)}
        </div>
      )}
    </div>
  );
};

export default PaperTrading;
