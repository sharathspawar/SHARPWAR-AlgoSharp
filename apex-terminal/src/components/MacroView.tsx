import React, { useState } from 'react';
import { Globe, TrendingUp, AlertTriangle, Zap, Clock } from 'lucide-react';
import clsx from 'clsx';

interface RegionEvent {
  title: string;
  impact: 'HIGH' | 'MEDIUM' | 'LOW';
  time: string;
}

interface RegionInfo {
  name: string;
  status: 'OPEN' | 'CLOSED' | 'CLOSING';
  currency: string;
  change: string;
  events: RegionEvent[];
}

const REGION_DATA: Record<string, RegionInfo> = {
  'INDIA': {
    name: 'India (NSE/BSE)',
    status: 'CLOSED',
    currency: 'INR (₹83.45)',
    change: '+0.12%',
    events: [
      { title: 'RBI Repo Rate held at 6.5%', impact: 'HIGH', time: '2h ago' },
      { title: 'Reliance Jio Q4 earnings beat', impact: 'MEDIUM', time: '4h ago' },
      { title: 'Monsoon forecast: Above normal', impact: 'LOW', time: '1d ago' }
    ]
  },
  'USA': {
    name: 'USA (NYSE/NASDAQ)',
    status: 'OPEN',
    currency: 'USD ($)',
    change: '-0.45%',
    events: [
      { title: 'CPI Data: 3.4% YoY (Higher)', impact: 'HIGH', time: 'LIVE' },
      { title: 'Nvidia stock hits new ATH', impact: 'MEDIUM', time: '1h ago' },
      { title: 'Fed Chair Powell speech tonight', impact: 'HIGH', time: '3h from now' }
    ]
  },
  'EUROPE': {
    name: 'Europe (LSE/DAX)',
    status: 'OPEN',
    currency: 'EUR (€)',
    change: '+0.22%',
    events: [
      { title: 'ECB hints at June rate cut', impact: 'HIGH', time: '1h ago' },
      { title: 'Eurozone inflation falls to 2.4%', impact: 'MEDIUM', time: '5h ago' }
    ]
  },
  'CHINA': {
    name: 'China (SSE/HKG)',
    status: 'CLOSED',
    currency: 'CNY (¥)',
    change: '+1.45%',
    events: [
      { title: 'Property sector stimulus announced', impact: 'HIGH', time: '6h ago' },
      { title: 'Tech regulatory easing continues', impact: 'MEDIUM', time: '12h ago' }
    ]
  }
};

const MacroView = () => {
  const [selectedRegion, setSelectedRegion] = useState<string>('INDIA');
  const region = REGION_DATA[selectedRegion];

  return (
    <div className="flex flex-col h-full bg-primary-bg overflow-hidden">
      
      {/* Top Strip: Global Sentiment */}
      <div className="h-8 border-b border-border-dark flex items-center space-x-6 px-4 bg-elevated-bg shrink-0">
        <div className="flex items-center space-x-2">
          <Globe size={14} className="text-accent-amber" />
          <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Global Macro Pulse</span>
        </div>
        <div className="flex space-x-4 text-[10px] font-number">
          <span className="text-text-secondary">Fear/Greed Index: <span className="text-gain-green">64 (Greed)</span></span>
          <span className="text-text-secondary">Yield Curve: <span className="text-loss-red">Inverted (-0.45)</span></span>
          <span className="text-text-secondary">Crude Oil: <span className="text-gain-green">$84.20 (+1.2%)</span></span>
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        
        {/* Left: World Map (Simplified Interaction) */}
        <div className="flex-1 border-r border-border-dark relative flex items-center justify-center p-4">
          <div className="text-text-muted absolute top-4 left-4 text-[10px] font-bold uppercase">Geospatial Intelligence</div>
          
          {/* Interactive Regions Overlay */}
          <div className="grid grid-cols-2 gap-4 w-full max-w-md">
            {Object.keys(REGION_DATA).map(r => (
              <button
                key={r}
                onClick={() => setSelectedRegion(r)}
                className={clsx(
                  "h-24 rounded border flex flex-col items-center justify-center space-y-2 transition-all",
                  selectedRegion === r 
                    ? "bg-accent-amber/10 border-accent-amber shadow-[0_0_15px_rgba(240,165,0,0.1)]" 
                    : "bg-surface-bg border-border-dark hover:border-text-muted"
                )}
              >
                <span className="text-xs font-bold tracking-widest">{r}</span>
                <span className={clsx(
                  "text-[9px] font-bold uppercase px-1.5 py-0.5 rounded",
                  REGION_DATA[r].status === 'OPEN' ? "bg-gain-green/20 text-gain-green" : "bg-text-muted/20 text-text-muted"
                )}>
                  {REGION_DATA[r].status}
                </span>
              </button>
            ))}
          </div>
          
          <div className="absolute bottom-4 left-4 right-4 text-center">
            <p className="text-[9px] text-text-muted italic italic">Select a region to view localized high-impact events and institutional positioning.</p>
          </div>
        </div>

        {/* Right: Regional Intelligence Panel */}
        <div className="w-[350px] flex flex-col bg-surface-bg shrink-0">
          <div className="p-4 border-b border-border-dark">
            <h3 className="text-sm font-bold text-text-primary mb-1 uppercase tracking-wider">{region.name}</h3>
            <div className="flex items-center justify-between">
              <span className="text-xs text-text-secondary font-number">{region.currency}</span>
              <span className={clsx(
                "text-xs font-number font-bold",
                region.change.startsWith('+') ? "text-gain-green" : "text-loss-red"
              )}>
                {region.change} Today
              </span>
            </div>
          </div>

          <div className="flex-1 overflow-auto p-3 space-y-3">
            <div className="text-[10px] font-bold text-text-muted uppercase flex items-center space-x-1">
              <TrendingUp size={12} />
              <span>Key Catalysts</span>
            </div>
            
            {region.events.map((event, idx) => (
              <div key={idx} className="bg-primary-bg p-3 rounded border border-border-dark hover:border-accent-amber transition-colors">
                <div className="flex justify-between items-start mb-1">
                  <span className={clsx(
                    "text-[8px] font-bold px-1 rounded",
                    event.impact === 'HIGH' ? "bg-loss-red/20 text-loss-red" : 
                    event.impact === 'MEDIUM' ? "bg-accent-amber/20 text-accent-amber" : "bg-info-blue/20 text-info-blue"
                  )}>
                    {event.impact} IMPACT
                  </span>
                  <div className="flex items-center space-x-1 text-text-muted text-[8px]">
                    <Clock size={10} />
                    <span>{event.time}</span>
                  </div>
                </div>
                <p className="text-[11px] text-text-primary leading-tight font-medium">{event.title}</p>
              </div>
            ))}

            <div className="pt-4 space-y-2">
              <div className="text-[10px] font-bold text-text-muted uppercase flex items-center space-x-1">
                <Zap size={12} />
                <span>Sector Rotation (Live)</span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="bg-gain-green/10 border border-gain-green/20 p-2 rounded">
                  <div className="text-[9px] text-gain-green font-bold uppercase">Inflow</div>
                  <div className="text-xs font-bold text-text-primary">Financials, IT</div>
                </div>
                <div className="bg-loss-red/10 border border-loss-red/20 p-2 rounded">
                  <div className="text-[9px] text-loss-red font-bold uppercase">Outflow</div>
                  <div className="text-xs font-bold text-text-primary">FMCG, Energy</div>
                </div>
              </div>
            </div>
          </div>

          {/* AI Briefing Footer */}
          <div className="p-3 bg-accent-amber/5 border-t border-border-dark flex items-start space-x-2">
            <AlertTriangle size={14} className="text-accent-amber mt-0.5 shrink-0" />
            <div className="text-[10px] text-text-secondary italic">
              <span className="font-bold text-accent-amber uppercase not-italic mr-1">AI Notice:</span>
              Regional volatility expected to spike during US market opening. Tighten SL on carry-trades.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MacroView;
