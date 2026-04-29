import React, { useState } from 'react';
import clsx from 'clsx';
import { Search, ChevronDown, Plus, MoreHorizontal } from 'lucide-react';

const MOCK_WATCHLIST = [
  { symbol: 'RELIANCE', ltp: '2945.20', change: '+1.2%', up: true, vol: 85, high52: 3000, low52: 2200, current: 2945 },
  { symbol: 'HDFCBANK', ltp: '1440.50', change: '-0.8%', up: false, vol: 60, high52: 1750, low52: 1360, current: 1440 },
  { symbol: 'INFY', ltp: '1620.10', change: '+0.5%', up: true, vol: 40, high52: 1730, low52: 1215, current: 1620 },
  { symbol: 'TCS', ltp: '4120.00', change: '+1.5%', up: true, vol: 70, high52: 4250, low52: 3100, current: 4120 },
  { symbol: 'SBIN', ltp: '765.40', change: '-1.1%', up: false, vol: 90, high52: 775, low52: 500, current: 765 },
  { symbol: 'ICICIBANK', ltp: '1085.30', change: '+0.2%', up: true, vol: 55, high52: 1100, low52: 890, current: 1085 },
  { symbol: 'ITC', ltp: '425.60', change: '-0.3%', up: false, vol: 80, high52: 499, low52: 399, current: 425 },
  { symbol: 'L&T', ltp: '3650.00', change: '+2.1%', up: true, vol: 75, high52: 3750, low52: 2100, current: 3650 },
  { symbol: 'AXISBANK', ltp: '1040.20', change: '+0.8%', up: true, vol: 50, high52: 1150, low52: 850, current: 1040 },
  { symbol: 'KOTAKBANK', ltp: '1755.90', change: '-1.5%', up: false, vol: 65, high52: 2060, low52: 1690, current: 1755 },
];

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

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="p-3 border-b border-border-dark flex items-center justify-between">
        <div className="flex items-center space-x-2 cursor-pointer hover:text-white text-text-primary transition-colors">
          <span className="font-bold text-sm tracking-wide">NIFTY 50</span>
          <ChevronDown size={14} />
        </div>
        <div className="flex space-x-2 text-text-muted">
          <Plus size={16} className="cursor-pointer hover:text-white transition-colors" />
          <MoreHorizontal size={16} className="cursor-pointer hover:text-white transition-colors" />
        </div>
      </div>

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
      <div className="flex-1 overflow-y-auto overflow-x-hidden">
        {MOCK_WATCHLIST.map((item) => (
          <div 
            key={item.symbol} 
            className="grid grid-cols-[3fr_2fr_2fr_1fr] gap-2 px-3 py-2 border-b border-border-dark hover:bg-elevated-bg cursor-pointer transition-colors items-center group"
          >
            <div className="flex flex-col">
              <span className="font-bold text-xs text-text-primary group-hover:text-accent-amber transition-colors">{item.symbol}</span>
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
        ))}
      </div>
    </div>
  );
};

export default Watchlist;
