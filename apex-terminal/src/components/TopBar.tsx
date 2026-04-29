import React, { useState, useEffect } from 'react';
import { format } from 'date-fns';
import { formatInTimeZone } from 'date-fns-tz';
import { Wifi, Skull, ShieldAlert, LayoutGrid } from 'lucide-react';
import clsx from 'clsx';
import { useTerminalStore } from '../store/useTerminalStore';

interface TopBarProps {
  onOpenScanner: () => void;
}

const TopBar = ({ onOpenScanner }: TopBarProps) => {
  const { equity, dailyPnl, isConnected } = useTerminalStore();
  const [now, setNow] = useState(new Date());

  useEffect(() => {
    const interval = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(interval);
  }, []);

  const clocks = [
    { label: 'IST', tz: 'Asia/Kolkata' },
    { label: 'EST', tz: 'America/New_York' },
    { label: 'GMT', tz: 'Europe/London' },
    { label: 'SGX', tz: 'Asia/Singapore' }
  ];

  const handleKillAll = async () => {
    if (window.confirm("EMERGENCY: SQUARE OFF ALL POSITIONS?")) {
      try {
        const response = await fetch('http://localhost:8000/order/killall', { method: 'POST' });
        const result = await response.json();
        alert(result.message);
      } catch (e) {
        alert('Failed to execute emergency square off');
      }
    }
  };

  return (
    <div className="h-10 border-b border-border-dark bg-elevated-bg flex items-center justify-between px-4 select-none shrink-0">
      
      {/* Left: Clocks */}
      <div className="flex items-center space-x-6 text-xs">
        {clocks.map(c => (
          <div key={c.label} className="flex space-x-2">
            <span className="text-text-muted font-sans font-semibold">{c.label}</span>
            <span className="font-number text-text-primary">
              {formatInTimeZone(now, c.tz, 'HH:mm:ss')}
            </span>
          </div>
        ))}
      </div>

      {/* Center/Right: Account Metrics */}
      <div className="flex items-center space-x-6 text-xs">
        
        {/* Margin Usage */}
        <div className="flex items-center space-x-2">
          <span className="text-text-muted">Margin</span>
          <div className="w-16 h-1.5 bg-surface-bg rounded-full overflow-hidden">
            <div className="h-full bg-accent-amber w-[45%]"></div>
          </div>
          <span className="font-number text-text-primary">45%</span>
        </div>

        {/* Equity & PnL */}
        <div className="flex items-center space-x-4 border-l border-border-dark pl-6">
          <div className="flex space-x-2">
            <span className="text-text-muted">Equity</span>
            <span className="font-number text-text-primary">₹{equity.toLocaleString()}</span>
          </div>
          <div className="flex space-x-2">
            <span className="text-text-muted">Day P&L</span>
            <span className={clsx(
              "font-number font-bold",
              dailyPnl >= 0 ? "text-gain-green" : "text-loss-red"
            )}>
              {dailyPnl >= 0 ? "+" : ""}₹{dailyPnl.toLocaleString()}
            </span>
          </div>
        </div>

        {/* WebSocket Status */}
        <div className="flex items-center space-x-2 border-l border-border-dark pl-6">
          <Wifi 
            size={14} 
            className={clsx(
              isConnected ? "text-gain-green animate-pulse" : "text-loss-red"
            )} 
          />
          <span className={clsx(
            "font-number",
            isConnected ? "text-gain-green" : "text-loss-red"
          )}>
            {isConnected ? "LIVE" : "OFFLINE"}
          </span>
        </div>

        {/* Market Scanner Trigger */}
        <button 
          onClick={onOpenScanner}
          className="ml-4 flex items-center space-x-2 bg-elevated-bg border border-border-dark hover:border-accent-amber text-text-secondary hover:text-white px-3 py-1 rounded transition-all text-[10px] font-bold uppercase tracking-wider"
        >
          <LayoutGrid size={14} className="text-accent-amber" />
          <span>Scanner</span>
        </button>

        {/* Kill Switch */}
        <button 
          onClick={handleKillAll}
          className="ml-2 bg-loss-red hover:bg-red-700 text-white font-sans text-xs px-3 py-1 rounded flex items-center space-x-1 uppercase tracking-wider font-bold transition-colors shadow-[0_0_15px_rgba(255,61,61,0.3)]"
        >
          <Skull size={14} />
          <span>Kill All</span>
        </button>

      </div>
    </div>
  );
};

export default TopBar;
