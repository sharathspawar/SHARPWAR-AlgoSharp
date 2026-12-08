import { useState } from 'react';
import clsx from 'clsx';
import { Search, ChevronDown, Plus, MoreHorizontal, Check } from 'lucide-react';
import { useTerminalStore } from '../store/useTerminalStore';
import { fmtAsOf, fmtPct, fmtPrice, latestAsOf, useNseQuotes } from '../lib/nse';

// Symbol lists only: prices come live (delayed) from NSE via /api/v1/nse/quotes.
const WATCHLISTS: Record<string, string[]> = {
  'NIFTY 50': ['RELIANCE', 'HDFCBANK', 'INFY', 'TCS', 'SBIN'],
  'BANK NIFTY': ['HDFCBANK', 'ICICIBANK', 'AXISBANK', 'KOTAKBANK', 'FEDERALBNK'],
  'IT SECTOR': ['TCS', 'INFY', 'WIPRO', 'HCLTECH', 'TECHM'],
  'MY FAVORITES': ['ATHERENERG', 'SUZLON', 'BEL'],
};

const RangeBar52w = ({ low, high, current }: { low: number | null, high: number | null, current: number }) => {
  if (low == null || high == null || high <= low) return <div className="w-16 h-1 flex-shrink-0" />;
  const position = ((current - low) / (high - low)) * 100;
  
  return (
    <div className="w-16 h-1 bg-primary-bg relative rounded overflow-hidden flex-shrink-0">
      <div className="absolute top-0 bottom-0 left-0 bg-surface-bg w-full"></div>
      <div 
        className="absolute top-0 bottom-0 w-1.5 bg-accent-amber rounded-full z-10"
        style={{ left: `calc(${Math.max(0, Math.min(position, 100))}% - 3px)` }}
      />
    </div>
  );
};

const Watchlist = () => {
  const [filter, setFilter] = useState('');
  const [activeWatchlist, setActiveWatchlist] = useState('NIFTY 50');
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  
  const { focusedIndex, updateSymbolAtIndex, selectedSymbols } = useTerminalStore();

  const symbols = WATCHLISTS[activeWatchlist] ?? [];
  const { data, isPending, isError } = useNseQuotes(symbols);
  const quoteBySymbol = new Map((data?.quotes ?? []).map(q => [q.symbol, q]));
  const asOf = fmtAsOf(latestAsOf(data?.quotes ?? []));

  return (
    <div className="flex flex-col h-full relative">
      {/* Header with Dropdown */}
      <div className="p-3 border-b border-border-dark flex items-center justify-between bg-elevated-bg/50">
        <div 
          className="flex items-center space-x-2 cursor-pointer text-text-primary hover:text-accent-amber transition-colors group"
          onClick={() => setIsDropdownOpen(!isDropdownOpen)}
        >
          <span className="font-bold text-sm tracking-wide group-hover:drop-shadow-[0_0_5px_rgba(240,165,0,0.3)]">{activeWatchlist}</span>
          <ChevronDown size={14} className={clsx("transition-transform duration-200", isDropdownOpen && "rotate-180")} />
        </div>
        <div className="flex space-x-2 text-text-muted">
          <Plus size={16} className="cursor-pointer hover:text-white transition-colors" />
          <MoreHorizontal size={16} className="cursor-pointer hover:text-white transition-colors" />
        </div>
      </div>

      {/* Watchlist Dropdown Menu */}
      {isDropdownOpen && (
        <>
          <div 
            className="fixed inset-0 z-40" 
            onClick={() => setIsDropdownOpen(false)}
          />
          <div className="absolute top-10 left-2 right-2 bg-elevated-bg border border-border-dark rounded-md shadow-2xl z-50 overflow-hidden py-1 animate-in fade-in slide-in-from-top-1 duration-200">
            {Object.keys(WATCHLISTS).map(name => (
              <button
                key={name}
                onClick={() => {
                  setActiveWatchlist(name);
                  setIsDropdownOpen(false);
                }}
                className={clsx(
                  "w-full flex items-center justify-between px-3 py-2 text-xs font-bold transition-colors",
                  activeWatchlist === name ? "text-accent-amber bg-primary-bg" : "text-text-muted hover:text-text-primary hover:bg-surface-bg"
                )}
              >
                <span>{name}</span>
                {activeWatchlist === name && <Check size={12} />}
              </button>
            ))}
          </div>
        </>
      )}

      {/* Search */}
      <div className="p-2 border-b border-border-dark bg-primary-bg">
        <div className="relative">
          <Search size={14} className="absolute left-2 top-2 text-text-muted" />
          <input 
            type="text" 
            placeholder="Search / Add symbol" 
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="w-full bg-surface-bg border border-border-dark rounded text-xs py-1.5 pl-8 pr-2 focus:outline-none focus:border-accent-amber text-text-primary placeholder:text-text-muted"
          />
        </div>
      </div>

      {/* Data status */}
      <div className="px-3 py-1 border-b border-border-dark text-[9px] uppercase tracking-wide text-text-muted font-bold flex justify-between" title="NSE public feed, delayed 1-5 minutes. Not for trading decisions.">
        <span>NSE · delayed{asOf ? ` · ${asOf}` : ''}</span>
        {isPending && <span>Loading…</span>}
        {isError && <span className="text-loss-red normal-case">{data ? 'refresh failed' : 'NSE data unavailable'}</span>}
      </div>

      {/* List Header */}
      <div className="grid grid-cols-[3fr_2fr_2fr_1fr] gap-2 px-3 py-2 border-b border-border-dark text-[10px] uppercase text-text-muted font-bold">
        <span>Symbol</span>
        <span className="text-right">Price</span>
        <span className="text-right">Chg%</span>
        <span className="text-center">52W</span>
      </div>

      {/* List Body */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-thin scrollbar-thumb-border-dark">
        {symbols.filter(sym => sym.toLowerCase().includes(filter.toLowerCase())).map((sym) => {
          const isActive = selectedSymbols.includes(sym);
          const q = quoteBySymbol.get(sym);
          const missing = data?.errors[sym];
          const up = (q?.pct_change ?? 0) >= 0;
          return (
            <div 
              key={sym} 
              onClick={() => updateSymbolAtIndex(focusedIndex, sym)}
              className={clsx(
                "grid grid-cols-[3fr_2fr_2fr_1fr] gap-2 px-3 py-2 border-b border-border-dark hover:bg-elevated-bg cursor-pointer transition-colors items-center group",
                isActive && "bg-accent-amber/5"
              )}
            >
              <div className="flex flex-col">
                <span className={clsx(
                  "font-bold text-xs transition-colors",
                  isActive ? "text-accent-amber" : "text-text-primary group-hover:text-accent-amber"
                )}>
                  {sym}
                </span>
                {missing && <span className="text-[9px] text-loss-red">{missing}</span>}
              </div>
              
              <div className="text-right flex flex-col justify-center">
                <span className="font-number text-xs font-bold text-text-primary">{fmtPrice(q?.ltp)}</span>
              </div>

              <div className="text-right flex flex-col justify-center">
                <span className={clsx(
                  "font-number text-xs font-bold px-1 py-0.5 rounded ml-auto",
                  !q ? "text-text-muted" : up ? "text-gain-green bg-gain-green/10" : "text-loss-red bg-loss-red/10"
                )}>
                  {fmtPct(q?.pct_change)}
                </span>
              </div>

              <div className="flex items-center justify-end" title={q ? `52W ${fmtPrice(q.low_52w)} – ${fmtPrice(q.high_52w)}` : undefined}>
                {q && <RangeBar52w low={q.low_52w} high={q.high_52w} current={q.ltp} />}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default Watchlist;
