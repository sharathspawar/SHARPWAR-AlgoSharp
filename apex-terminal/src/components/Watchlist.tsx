import React, { useState } from 'react';
import clsx from 'clsx';
import { Search, ChevronDown, Plus, MoreHorizontal, Check } from 'lucide-react';
import { useTerminalStore } from '../store/useTerminalStore';

const WATCHLISTS = {
  'NIFTY 50': [
    { symbol: 'RELIANCE', ltp: '2945.20', change: '+1.2%', up: true, vol: 85, high52: 3000, low52: 2200, current: 2945 },
    { symbol: 'HDFCBANK', ltp: '1440.50', change: '-0.8%', up: false, vol: 60, high52: 1750, low52: 1360, current: 1440 },
    { symbol: 'INFY', ltp: '1620.10', change: '+0.5%', up: true, vol: 40, high52: 1730, low52: 1215, current: 1620 },
    { symbol: 'TCS', ltp: '4120.00', change: '+1.5%', up: true, vol: 70, high52: 4250, low52: 3100, current: 4120 },
    { symbol: 'SBIN', ltp: '765.40', change: '-1.1%', up: false, vol: 90, high52: 775, low52: 500, current: 765 },
  ],
  'BANK NIFTY': [
    { symbol: 'HDFCBANK', ltp: '1440.50', change: '-0.8%', up: false, vol: 60, high52: 1750, low52: 1360, current: 1440 },
    { symbol: 'ICICIBANK', ltp: '1085.30', change: '+0.2%', up: true, vol: 55, high52: 1100, low52: 890, current: 1085 },
    { symbol: 'AXISBANK', ltp: '1040.20', change: '+0.8%', up: true, vol: 50, high52: 1150, low52: 850, current: 1040 },
    { symbol: 'KOTAKBANK', ltp: '1755.90', change: '-1.5%', up: false, vol: 65, high52: 2060, low52: 1690, current: 1755 },
    { symbol: 'FEDERALBNK', ltp: '152.30', change: '+0.4%', up: true, vol: 45, high52: 160, low52: 120, current: 152 },
  ],
  'IT SECTOR': [
    { symbol: 'TCS', ltp: '4120.00', change: '+1.5%', up: true, vol: 70, high52: 4250, low52: 3100, current: 4120 },
    { symbol: 'INFY', ltp: '1620.10', change: '+0.5%', up: true, vol: 40, high52: 1730, low52: 1215, current: 1620 },
    { symbol: 'WIPRO', ltp: '485.40', change: '-0.2%', up: false, vol: 30, high52: 540, low52: 375, current: 485 },
    { symbol: 'HCLTECH', ltp: '1445.00', change: '+1.1%', up: true, vol: 55, high52: 1550, low52: 1100, current: 1445 },
    { symbol: 'TECHM', ltp: '1280.00', change: '-0.5%', up: false, vol: 40, high52: 1400, low52: 1050, current: 1280 },
  ],
  'MY FAVORITES': [
    { symbol: 'ATHERENERG', ltp: '934.85', change: '+2.4%', up: true, vol: 90, high52: 950, low52: 300, current: 934 },
    { symbol: 'SUZLON', ltp: '42.50', change: '+4.9%', up: true, vol: 95, high52: 50, low52: 8, current: 42 },
    { symbol: 'BEL', ltp: '215.40', change: '+1.8%', up: true, vol: 80, high52: 230, low52: 90, current: 215 },
  ]
};

const RangeBar52w = ({ low, high, current }: { low: number, high: number, current: number }) => {
  const range = high - low;
  const position = ((current - low) / range) * 100;
  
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

  const currentList = WATCHLISTS[activeWatchlist as keyof typeof WATCHLISTS] || [];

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

      {/* List Header */}
      <div className="grid grid-cols-[3fr_2fr_2fr_1fr] gap-2 px-3 py-2 border-b border-border-dark text-[10px] uppercase text-text-muted font-bold">
        <span>Symbol</span>
        <span className="text-right">Price</span>
        <span className="text-right">Chg%</span>
        <span className="text-center">52W</span>
      </div>

      {/* List Body */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-thin scrollbar-thumb-border-dark">
        {currentList.filter(i => i.symbol.toLowerCase().includes(filter.toLowerCase())).map((item) => {
          const isActive = selectedSymbols.includes(item.symbol);
          return (
            <div 
              key={item.symbol} 
              onClick={() => updateSymbolAtIndex(focusedIndex, item.symbol)}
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
                  {item.symbol}
                </span>
                {/* Volume Bar Mock */}
                <div className="w-10 h-0.5 bg-primary-bg mt-1 rounded overflow-hidden flex">
                  <div 
                    className={clsx("h-full", item.up ? "bg-gain-green" : "bg-loss-red")} 
                    style={{ width: `${item.vol}%`, opacity: 0.6 }}
                  />
                </div>
              </div>
              
              <div className="text-right flex flex-col justify-center">
                <span className="font-number text-xs font-bold text-text-primary">{item.ltp}</span>
              </div>

              <div className="text-right flex flex-col justify-center">
                <span className={clsx(
                  "font-number text-xs font-bold bg-opacity-10 px-1 py-0.5 rounded ml-auto",
                  item.up ? "text-gain-green bg-gain-green" : "text-loss-red bg-loss-red"
                )}>
                  {item.change}
                </span>
              </div>

              <div className="flex items-center justify-end">
                <RangeBar52w low={item.low52} high={item.high52} current={item.current} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default Watchlist;
