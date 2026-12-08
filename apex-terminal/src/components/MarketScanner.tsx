import { useState } from 'react';
import clsx from 'clsx';
import { X, Filter, RefreshCw } from 'lucide-react';
import { useTerminalStore } from '../store/useTerminalStore';
import { fmtAsOf, fmtPct, fmtPrice, useNseMovers } from '../lib/nse';

interface MarketScannerProps {
  onClose: () => void;
}

// Segments NSE's market-movers feed supports ('' = all NSE securities).
const SEGMENTS = [
  { id: '', label: 'All NSE' },
  { id: 'NIFTY', label: 'NIFTY 50' },
  { id: 'BANKNIFTY', label: 'BANK NIFTY' },
  { id: 'NIFTYNEXT50', label: 'NIFTY NEXT 50' },
] as const;

// NSE's movers feed returns at most 20 stocks per side.
const LIMITS = [10, 20] as const;

const MarketScanner = ({ onClose }: MarketScannerProps) => {
  const [segment, setSegment] = useState<string>('');
  const [side, setSide] = useState<'gainers' | 'losers'>('gainers');
  const [limit, setLimit] = useState<number>(20);
  const { focusedIndex, updateSymbolAtIndex } = useTerminalStore();

  const { data, isPending, isError, error, isFetching, refetch } = useNseMovers(segment, limit);
  const rows = data ? data[side] : [];
  const asOf = fmtAsOf(data?.as_of);

  const openOnChart = (symbol: string) => {
    updateSymbolAtIndex(focusedIndex, symbol);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-8 bg-black/80 backdrop-blur-sm">
      <div className="w-full h-full bg-surface-bg border border-border-dark flex flex-col rounded shadow-2xl overflow-hidden">

        {/* Header */}
        <div className="h-12 bg-elevated-bg border-b border-border-dark flex items-center justify-between px-4 shrink-0">
          <div className="flex items-center space-x-3">
            <Filter size={18} className="text-accent-amber" />
            <h2 className="font-bold text-lg tracking-tight">
              MARKET SCANNER
              <span className="text-xs text-text-muted ml-2 font-normal">NSE TOP MOVERS · DELAYED{asOf ? ` · ${asOf}` : ''}</span>
            </h2>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-white/10 rounded transition-colors" aria-label="Close scanner">
            <X size={20} />
          </button>
        </div>

        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar Filters */}
          <div className="w-64 border-r border-border-dark bg-primary-bg p-4 flex flex-col space-y-6 overflow-y-auto">
            <div className="space-y-3">
              <h3 className="text-[10px] font-bold text-text-muted uppercase tracking-widest">Segment</h3>
              <div className="flex flex-wrap gap-2">
                {SEGMENTS.map(s => (
                  <button
                    key={s.id || 'all'}
                    onClick={() => setSegment(s.id)}
                    className={clsx(
                      'px-2 py-1 border rounded text-[10px] font-bold transition-colors',
                      segment === s.id
                        ? 'border-accent-amber text-accent-amber bg-accent-amber/10'
                        : 'bg-surface-bg border-border-dark text-text-secondary hover:border-accent-amber'
                    )}
                  >{s.label}</button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              <h3 className="text-[10px] font-bold text-text-muted uppercase tracking-widest">Show</h3>
              <div className="grid grid-cols-2 gap-2">
                {(['gainers', 'losers'] as const).map(s => (
                  <button
                    key={s}
                    onClick={() => setSide(s)}
                    className={clsx(
                      'py-1.5 border rounded text-[10px] font-bold uppercase transition-colors',
                      side === s
                        ? s === 'gainers' ? 'border-gain-green text-gain-green bg-gain-green/10' : 'border-loss-red text-loss-red bg-loss-red/10'
                        : 'bg-surface-bg border-border-dark text-text-secondary hover:text-text-primary'
                    )}
                  >{s === 'gainers' ? 'Top gainers' : 'Top losers'}</button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              <h3 className="text-[10px] font-bold text-text-muted uppercase tracking-widest">Rows</h3>
              <select
                value={limit}
                onChange={e => setLimit(Number(e.target.value))}
                className="w-full bg-surface-bg border border-border-dark text-[10px] rounded p-1 outline-none text-text-primary"
              >
                {LIMITS.map(n => <option key={n} value={n}>Top {n}</option>)}
              </select>
            </div>

            <p className="mt-auto text-[10px] leading-relaxed text-text-muted">
              Source: NSE public market data, refreshed every 5 minutes and delayed. For research only, not for trading decisions.
              Click a row to open it on the focused chart.
            </p>
          </div>

          {/* Results Table */}
          <div className="flex-1 flex flex-col overflow-hidden">
            <div className="h-10 border-b border-border-dark flex items-center justify-between px-4 bg-elevated-bg shrink-0">
              <span className="text-xs text-text-muted">
                {isPending ? 'Loading…' : `${rows.length} symbols`}
                {data && <span className="ml-2">· segment {data.segment}</span>}
              </span>
              <button
                onClick={() => refetch()}
                className="p-1.5 hover:bg-white/10 rounded text-text-muted hover:text-text-primary"
                aria-label="Refresh"
                title="Refresh"
              >
                <RefreshCw size={14} className={clsx(isFetching && 'animate-spin')} />
              </button>
            </div>

            <div className="flex-1 overflow-auto p-4">
              {isError && (
                <div className="mb-3 text-xs text-loss-red">
                  {data ? 'Refresh failed; showing the last result. ' : ''}{(error as Error)?.message ?? 'NSE data unavailable'}
                </div>
              )}
              <table className="w-full text-left font-number text-xs border-collapse">
                <thead>
                  <tr className="text-text-muted uppercase text-[10px] font-bold border-b border-border-dark">
                    <th className="pb-3 px-2">#</th>
                    <th className="pb-3 px-2">Symbol</th>
                    <th className="pb-3 px-2 text-right">LTP</th>
                    <th className="pb-3 px-2 text-right">Chg%</th>
                    <th className="pb-3 px-2 text-right">Prev close</th>
                    <th className="pb-3 px-2 text-right">Volume</th>
                    <th className="pb-3 px-2 text-right">Turnover (₹)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-dark/50">
                  {rows.map((r, i) => (
                    <tr key={r.symbol} onClick={() => openOnChart(r.symbol)} className="hover:bg-white/5 cursor-pointer group transition-colors">
                      <td className="py-3 px-2 text-text-muted">{i + 1}</td>
                      <td className="py-3 px-2 font-sans font-bold text-text-primary group-hover:text-accent-amber">{r.symbol}</td>
                      <td className="py-3 px-2 text-right">{fmtPrice(r.ltp)}</td>
                      <td className={clsx('py-3 px-2 text-right font-bold', r.pct_change >= 0 ? 'text-gain-green' : 'text-loss-red')}>{fmtPct(r.pct_change)}</td>
                      <td className="py-3 px-2 text-right text-text-secondary">{fmtPrice(r.prev_close)}</td>
                      <td className="py-3 px-2 text-right text-text-secondary">{r.volume_label ?? '—'}</td>
                      <td className="py-3 px-2 text-right text-text-secondary">{r.turnover_label ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MarketScanner;
