import { useTerminalStore } from '../store/useTerminalStore';
import { fmtAsOf, fmtPrice, useNseQuote } from '../lib/nse';

/**
 * Market depth needs a broker's level-2 feed (Angel / Kite), which is not wired in yet.
 * Until then this shows NSE's delayed quote for the focused symbol, clearly labelled,
 * instead of an invented order book.
 */
const OrderBook = () => {
  const { focusedIndex, selectedSymbols, marketUpdate } = useTerminalStore();
  const currentSymbol = selectedSymbols[focusedIndex] || 'RELIANCE';
  const { data: q, isPending, isError } = useNseQuote(currentSymbol);
  const tick = marketUpdate && marketUpdate.symbol === currentSymbol ? marketUpdate.price : null;

  const rows: [string, string][] = q
    ? [
        ['Open', fmtPrice(q.open)],
        ['High', fmtPrice(q.high)],
        ['Low', fmtPrice(q.low)],
        ['Prev close', fmtPrice(q.prev_close)],
        ['Volume', q.volume == null ? '—' : q.volume.toLocaleString('en-IN')],
        ['52w high', fmtPrice(q.high_52w)],
        ['52w low', fmtPrice(q.low_52w)],
      ]
    : [];

  return (
    <div className="flex flex-col h-full bg-surface-bg font-number text-[11px]">
      <div className="px-3 py-1 bg-elevated-bg border-b border-border-dark flex justify-between">
        <span className="font-bold text-text-primary text-[10px]">{currentSymbol}</span>
        <span className="text-[10px] text-text-muted">MARKET DEPTH</span>
      </div>

      <div className="px-3 py-3 border-b border-border-dark font-sans text-[10px] leading-relaxed text-text-muted">
        No depth feed connected. Bid/ask levels need a broker level-2 feed (Angel or Kite); NSE&apos;s public data has none.
      </div>

      <div className="px-3 py-2 flex items-baseline justify-between border-b border-border-dark">
        <span className="font-sans text-[10px] text-text-muted uppercase font-bold">
          {tick != null ? 'Last (live tick)' : `Last · NSE delayed${q?.as_of ? ` · ${fmtAsOf(q.as_of)}` : ''}`}
        </span>
        <span className="text-sm font-bold text-accent-amber">{fmtPrice(tick ?? q?.ltp)}</span>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-1">
        {isPending && <div className="py-2 text-text-muted font-sans text-[10px]">Loading…</div>}
        {isError && !q && <div className="py-2 text-loss-red font-sans text-[10px]">No NSE quote for {currentSymbol}.</div>}
        {rows.map(([k, v]) => (
          <div key={k} className="flex justify-between py-0.5">
            <span className="text-text-muted font-sans">{k}</span>
            <span className="text-text-primary">{v}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

export default OrderBook;
