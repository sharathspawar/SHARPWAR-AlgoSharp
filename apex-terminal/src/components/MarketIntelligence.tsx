import React from 'react';
import { Newspaper, Globe, Calendar, Zap, ArrowUpRight, ArrowDownRight } from 'lucide-react';

const MarketIntelligence = () => {
  return (
    <div className="grid grid-cols-3 gap-4 h-full p-2 overflow-auto font-sans">
      
      {/* Column 1: News & Tickers */}
      <div className="space-y-4">
        <div className="bg-primary-bg border border-border-dark rounded overflow-hidden flex flex-col h-[200px]">
          <div className="h-8 px-3 bg-elevated-bg border-b border-border-dark flex items-center space-x-2">
            <Newspaper size={14} className="text-info-blue" />
            <span className="text-[10px] font-bold uppercase tracking-widest">Global News Feed</span>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-3">
            {[
              { time: '20:45', text: 'US Treasury yields rise ahead of inflation data.', symbol: 'US10Y' },
              { time: '20:12', text: 'NIFTY IT hits 52-week high on strong deal pipeline.', symbol: 'NIFTYIT' },
              { time: '19:55', text: 'Crude oil stabilizes as supply concerns ease.', symbol: 'CRUDE' },
            ].map((news, i) => (
              <div key={i} className="flex flex-col space-y-1 border-b border-border-dark/30 pb-2">
                <div className="flex justify-between items-center text-[8px] text-text-muted">
                  <span>{news.time}</span>
                  <span className="bg-white/5 px-1 rounded text-white">{news.symbol}</span>
                </div>
                <p className="text-[10px] text-text-secondary leading-tight">{news.text}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-primary-bg border border-border-dark rounded overflow-hidden flex flex-col h-[180px]">
          <div className="h-8 px-3 bg-elevated-bg border-b border-border-dark flex items-center space-x-2">
            <Zap size={14} className="text-accent-amber" />
            <span className="text-[10px] font-bold uppercase tracking-widest">Live Block Deals</span>
          </div>
          <div className="flex-1 overflow-y-auto p-2 font-number text-[10px]">
            {[
              { symbol: 'RELIANCE', size: '4.2L', price: '2945.00', time: '15:29' },
              { symbol: 'HDFCBANK', size: '12.5L', price: '1440.10', time: '15:28' },
            ].map((deal, i) => (
              <div key={i} className="flex justify-between items-center py-1 border-b border-border-dark/30">
                <span className="font-sans font-bold text-text-primary">{deal.symbol}</span>
                <span className="text-accent-amber">{deal.size}</span>
                <span className="text-text-muted">{deal.time}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Column 2: FII/DII & Heatmap */}
      <div className="space-y-4">
        <div className="bg-primary-bg border border-border-dark rounded overflow-hidden flex flex-col">
          <div className="h-8 px-3 bg-elevated-bg border-b border-border-dark flex items-center space-x-2">
            <Globe size={14} className="text-gain-green" />
            <span className="text-[10px] font-bold uppercase tracking-widest">Institutional Activity (Cr)</span>
          </div>
          <div className="p-3 grid grid-cols-2 gap-4">
            <div className="bg-surface-bg p-2 rounded border border-border-dark flex flex-col items-center">
              <span className="text-[9px] text-text-muted font-bold uppercase">FII Net</span>
              <span className="text-xs font-number text-gain-green font-bold">+1,245.50</span>
              <ArrowUpRight size={12} className="text-gain-green mt-1" />
            </div>
            <div className="bg-surface-bg p-2 rounded border border-border-dark flex flex-col items-center">
              <span className="text-[9px] text-text-muted font-bold uppercase">DII Net</span>
              <span className="text-xs font-number text-loss-red font-bold">-840.20</span>
              <ArrowDownRight size={12} className="text-loss-red mt-1" />
            </div>
          </div>
        </div>

        <div className="bg-primary-bg border border-border-dark rounded overflow-hidden flex-1">
          <div className="h-8 px-3 bg-elevated-bg border-b border-border-dark flex items-center space-x-2">
            <LayoutGrid size={14} className="text-text-muted" />
            <span className="text-[10px] font-bold uppercase tracking-widest">Sector Heatmap</span>
          </div>
          <div className="p-2 grid grid-cols-3 grid-rows-2 gap-1 h-[200px]">
            {[
              { name: 'IT', chg: '+2.4%', color: 'bg-gain-green/40' },
              { name: 'FIN', chg: '-0.8%', color: 'bg-loss-red/20' },
              { name: 'AUTO', chg: '+1.1%', color: 'bg-gain-green/20' },
              { name: 'MTL', chg: '-2.5%', color: 'bg-loss-red/40' },
              { name: 'OIL', chg: '+0.5%', color: 'bg-gain-green/10' },
              { name: 'PHARMA', chg: '+0.2%', color: 'bg-gain-green/10' },
            ].map((s, i) => (
              <div key={i} className={`flex flex-col items-center justify-center rounded border border-white/5 ${s.color} hover:border-white/20 cursor-pointer transition-colors`}>
                <span className="text-[10px] font-bold text-white">{s.name}</span>
                <span className="text-[9px] font-number">{s.chg}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Column 3: Economic Calendar */}
      <div className="bg-primary-bg border border-border-dark rounded overflow-hidden flex flex-col">
        <div className="h-8 px-3 bg-elevated-bg border-b border-border-dark flex items-center space-x-2">
          <Calendar size={14} className="text-warning-orange" />
          <span className="text-[10px] font-bold uppercase tracking-widest">Macro Events Calendar</span>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-3 font-number">
          {[
            { date: '25 APR', time: '14:30', event: 'US Core PCE (MoM)', impact: 'HIGH', val: '0.3% Est' },
            { date: '25 APR', time: '19:30', event: 'Fed Chair Speaks', impact: 'HIGH', val: '-' },
            { date: '26 APR', time: '10:00', event: 'India Nikkei PMI', impact: 'MED', val: '61.2 Est' },
          ].map((ev, i) => (
            <div key={i} className="flex flex-col space-y-1 border-b border-border-dark/30 pb-2">
              <div className="flex justify-between items-center text-[8px]">
                <span className="text-accent-amber font-bold">{ev.date} | {ev.time}</span>
                <span className={`px-1 rounded ${ev.impact === 'HIGH' ? 'bg-loss-red/20 text-loss-red' : 'bg-warning-orange/20 text-warning-orange'}`}>{ev.impact}</span>
              </div>
              <div className="flex justify-between items-center text-[10px]">
                <span className="text-text-primary">{ev.event}</span>
                <span className="text-text-muted">{ev.val}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
};

// Internal LayoutGrid icon if not imported
const LayoutGrid = ({ size, className }: { size: number, className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <rect width="7" height="7" x="3" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="14" rx="1" />
    <rect width="7" height="7" x="3" y="14" rx="1" />
  </svg>
);

export default MarketIntelligence;
