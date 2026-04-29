import React from 'react';
import { X, Filter, Download, LayoutGrid } from 'lucide-react';

interface ScannerResult {
  symbol: string;
  price: string;
  change: string;
  rsi: number;
  volume: string;
  signal: 'BUY' | 'SELL' | 'NEUTRAL';
}

interface MarketScannerProps {
  onClose: () => void;
}

const MarketScanner = ({ onClose }: MarketScannerProps) => {
  const results: ScannerResult[] = [
    { symbol: 'RELIANCE', price: '2945.20', change: '+1.2%', rsi: 65, volume: '2.4M', signal: 'BUY' },
    { symbol: 'TCS', price: '4120.00', change: '+1.5%', rsi: 72, volume: '1.1M', signal: 'BUY' },
    { symbol: 'INFY', price: '1620.10', change: '+0.5%', rsi: 58, volume: '3.5M', signal: 'NEUTRAL' },
    { symbol: 'HDFCBANK', price: '1440.50', change: '-0.8%', rsi: 42, volume: '8.2M', signal: 'SELL' },
    { symbol: 'SBIN', price: '765.40', change: '-1.1%', rsi: 38, volume: '12M', signal: 'SELL' },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-8 bg-black/80 backdrop-blur-sm">
      <div className="w-full h-full bg-surface-bg border border-border-dark flex flex-col rounded shadow-2xl overflow-hidden">
        
        {/* Header */}
        <div className="h-12 bg-elevated-bg border-b border-border-dark flex items-center justify-between px-4 shrink-0">
          <div className="flex items-center space-x-3">
            <Filter size={18} className="text-accent-amber" />
            <h2 className="font-bold text-lg tracking-tight">MARKET SCANNER <span className="text-xs text-text-muted ml-2 font-normal">REAL-TIME GLOBAL SCREEEN</span></h2>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-white/10 rounded transition-colors">
            <X size={20} />
          </button>
        </div>

        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar Filters */}
          <div className="w-64 border-r border-border-dark bg-primary-bg p-4 flex flex-col space-y-6">
            <div className="space-y-4">
              <h3 className="text-[10px] font-bold text-text-muted uppercase tracking-widest">Exchange</h3>
              <div className="flex flex-wrap gap-2">
                {['NSE', 'BSE', 'NYSE', 'NASDAQ'].map(ex => (
                  <button key={ex} className="px-2 py-1 bg-surface-bg border border-border-dark rounded text-[10px] font-bold text-text-secondary hover:border-accent-amber transition-colors">{ex}</button>
                ))}
              </div>
            </div>

            <div className="space-y-4">
              <h3 className="text-[10px] font-bold text-text-muted uppercase tracking-widest">Filters</h3>
              <div className="space-y-3">
                <div className="flex flex-col space-y-1">
                  <label className="text-[10px] text-text-secondary">RSI (14) Range</label>
                  <input type="range" className="w-full accent-accent-amber" />
                  <div className="flex justify-between text-[8px] text-text-muted font-number"><span>0</span><span>100</span></div>
                </div>
                <div className="flex flex-col space-y-1">
                  <label className="text-[10px] text-text-secondary">Market Cap</label>
                  <select className="bg-surface-bg border border-border-dark text-[10px] rounded p-1 outline-none text-text-primary">
                    <option>Large Cap</option>
                    <option>Mid Cap</option>
                    <option>Small Cap</option>
                  </select>
                </div>
              </div>
            </div>

            <button className="mt-auto bg-accent-amber text-black font-bold py-2 rounded text-xs uppercase tracking-wider hover:bg-amber-500 transition-colors">
              Apply Filters
            </button>
          </div>

          {/* Results Table */}
          <div className="flex-1 flex flex-col overflow-hidden">
            <div className="h-10 border-b border-border-dark flex items-center justify-between px-4 bg-elevated-bg shrink-0">
              <span className="text-xs text-text-muted">{results.length} symbols found</span>
              <div className="flex space-x-2">
                <button className="p-1.5 hover:bg-white/10 rounded"><Download size={14} /></button>
                <button className="p-1.5 hover:bg-white/10 rounded"><LayoutGrid size={14} /></button>
              </div>
            </div>

            <div className="flex-1 overflow-auto p-4">
              <table className="w-full text-left font-number text-xs border-collapse">
                <thead>
                  <tr className="text-text-muted uppercase text-[10px] font-bold border-b border-border-dark">
                    <th className="pb-3 px-2">Symbol</th>
                    <th className="pb-3 px-2">Price</th>
                    <th className="pb-3 px-2">Chg%</th>
                    <th className="pb-3 px-2">RSI (14)</th>
                    <th className="pb-3 px-2">Volume</th>
                    <th className="pb-3 px-2">AI Signal</th>
                    <th className="pb-3 px-2">Sparkline</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-dark/50">
                  {results.map((res, i) => (
                    <tr key={i} className="hover:bg-white/5 cursor-pointer group transition-colors">
                      <td className="py-4 px-2 font-sans font-bold text-text-primary group-hover:text-accent-amber">{res.symbol}</td>
                      <td className="py-4 px-2">{res.price}</td>
                      <td className={`py-4 px-2 font-bold ${res.change.startsWith('+') ? 'text-gain-green' : 'text-loss-red'}`}>{res.change}</td>
                      <td className="py-4 px-2">{res.rsi}</td>
                      <td className="py-4 px-2 text-text-secondary">{res.volume}</td>
                      <td className="py-4 px-2">
                        <span className={`px-2 py-1 rounded text-[10px] font-bold ${
                          res.signal === 'BUY' ? 'bg-gain-green/20 text-gain-green' : 
                          res.signal === 'SELL' ? 'bg-loss-red/20 text-loss-red' : 'bg-white/10 text-text-secondary'
                        }`}>
                          {res.signal}
                        </span>
                      </td>
                      <td className="py-4 px-2">
                        <svg width="60" height="20" className="opacity-50 group-hover:opacity-100 transition-opacity">
                          <path 
                            d={res.change.startsWith('+') ? "M 0 15 L 10 12 L 20 14 L 30 8 L 40 10 L 50 2" : "M 0 5 L 10 8 L 20 6 L 30 12 L 40 10 L 50 18"} 
                            fill="transparent" 
                            stroke={res.change.startsWith('+') ? 'var(--color-gain-green)' : 'var(--color-loss-red)'} 
                            strokeWidth="1.5" 
                          />
                        </svg>
                      </td>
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
