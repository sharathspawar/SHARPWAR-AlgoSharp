import { useState, useEffect } from 'react';
import { formatInTimeZone } from 'date-fns-tz';
import { Wifi, Skull, LayoutGrid, Maximize, Columns, Sparkles, Settings as SettingsIcon } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import clsx from 'clsx';
import { useTerminalStore } from '../store/useTerminalStore';
import { describeKill, killAll, resumeTrading, useSyncBackendState } from '../lib/backend';
import SettingsPanel from './SettingsPanel';

interface TopBarProps {
  onOpenScanner: () => void;
}

const TopBar = ({ onOpenScanner }: TopBarProps) => {
  const [showSettings, setShowSettings] = useState(false);
  const { equity, dailyPnl, isConnected, activeWorkspace, setActiveWorkspace, layoutMode, setLayoutMode, tradingHalted, haltReason, setHalt } = useTerminalStore();
  const [now, setNow] = useState(new Date());

  const workspaces: { id: 'NSE' | 'FOREX' | 'MACRO' | 'ANALYTICS' | 'ALPHA'; label: string; icon?: LucideIcon }[] = [
    { id: 'NSE', label: 'NSE / BSE' },
    { id: 'FOREX', label: 'Forex' },
    { id: 'MACRO', label: 'Global Macro' },
    { id: 'ANALYTICS', label: 'Analytics' },
    { id: 'ALPHA', label: 'Alpha Discovery', icon: Sparkles }
  ];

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

  useSyncBackendState();

  const handleKillAll = async () => {
    const ok = window.confirm(
      'EMERGENCY KILL SWITCH\n\n' +
      'This will:\n' +
      '• halt new orders from this app\n' +
      '• stop SL/target monitoring\n' +
      '• cancel every pending order at the broker\n' +
      '• square off every open position at MARKET\n\n' +
      'Delivery holdings are not sold. Continue?'
    );
    if (!ok) return;
    try {
      const report = await killAll();
      setHalt(true, 'manual kill switch');
      alert(describeKill(report));
    } catch {
      alert('Kill switch request FAILED: the backend did not respond. Square off at the broker directly.');
    }
  };

  const handleResume = async () => {
    if (!window.confirm('Resume trading? New orders will be accepted again. Nothing is reopened.')) return;
    try {
      await resumeTrading();
      setHalt(false);
    } catch {
      alert('Resume failed: the backend did not respond.');
    }
  };

  return (
    <div className="h-10 border-b border-border-dark bg-elevated-bg flex items-center justify-between px-4 select-none shrink-0">
      
      {/* Left: Clocks */}
      <div className="flex items-center space-x-6 text-xs shrink-0 mr-4">
        <div className="flex items-center space-x-1 mr-4">
          <div className="w-2 h-2 bg-accent-amber rounded-sm"></div>
          <span className="font-bold text-white tracking-tighter text-sm">AlgoSharp</span>
        </div>
        {clocks.map(c => (
          <div key={c.label} className="flex space-x-2">
            <span className="text-text-muted font-sans font-semibold text-[10px]">{c.label}</span>
            <span className="font-number text-text-primary text-[10px]">
              {formatInTimeZone(now, c.tz, 'HH:mm:ss')}
            </span>
          </div>
        ))}
      </div>

      {/* Center: Workspace Switcher. The only part allowed to shrink (it scrolls), so the
          kill switch on the right can never be pushed off screen. */}
      <div className="min-w-0 flex items-center overflow-x-auto bg-surface-bg/50 rounded-md p-0.5 border border-border-dark">
        {workspaces.map(ws => (
          <button
            key={ws.id}
            onClick={() => setActiveWorkspace(ws.id)}
            className={clsx(
              "shrink-0 whitespace-nowrap px-4 py-1 text-[10px] font-bold uppercase tracking-wider transition-all rounded-[4px] flex items-center space-x-1.5",
              activeWorkspace === ws.id 
                ? "bg-accent-amber text-black shadow-[0_0_10px_rgba(240,165,0,0.4)]" 
                : "text-text-muted hover:text-white"
            )}
          >
            {ws.icon && <ws.icon size={10} />}
            <span>{ws.label}</span>
          </button>
        ))}
      </div>

      {/* Right: Account Metrics */}
      <div className="flex items-center space-x-4 text-xs shrink-0 ml-4">
        
        {/* Margin Usage */}
        <div className="hidden lg:flex items-center space-x-2">
          <span className="text-text-muted text-[10px]">Margin</span>
          <div className="w-12 h-1 bg-surface-bg rounded-full overflow-hidden">
            <div className="h-full bg-accent-amber w-[45%]"></div>
          </div>
          <span className="font-number text-text-primary text-[10px]">45%</span>
        </div>

        {/* Equity & PnL */}
        <div className="flex items-center space-x-4 border-l border-border-dark pl-6">
          <div className="flex flex-col items-end">
            <span className="text-[9px] text-text-muted leading-none mb-1">EQUITY</span>
            <span className="font-number text-text-primary leading-none">₹{equity.toLocaleString()}</span>
          </div>
          <div className="flex flex-col items-end border-l border-border-dark pl-4">
            <span className="text-[9px] text-text-muted leading-none mb-1">DAY P&L</span>
            <span className={clsx(
              "font-number font-bold leading-none",
              dailyPnl >= 0 ? "text-gain-green" : "text-loss-red"
            )}>
              {dailyPnl >= 0 ? "+" : ""}₹{dailyPnl.toLocaleString()}
            </span>
          </div>
        </div>

        {/* WebSocket Status */}
        <div className="flex items-center space-x-2 border-l border-border-dark pl-6">
          <Wifi 
            size={12} 
            className={clsx(
              isConnected ? "text-gain-green animate-pulse" : "text-loss-red"
            )} 
          />
          <span className={clsx(
            "font-number text-[10px] font-bold",
            isConnected ? "text-gain-green" : "text-loss-red"
          )}>
            {isConnected ? "LIVE" : "OFFLINE"}
          </span>
        </div>

        {/* Layout Switcher (NSE Only) */}
        {activeWorkspace === 'NSE' && (
          <div className="flex items-center bg-primary-bg rounded border border-border-dark p-0.5 space-x-0.5">
            <button 
              onClick={() => setLayoutMode('SINGLE')}
              className={clsx("p-1 rounded", layoutMode === 'SINGLE' ? "bg-accent-amber/20 text-accent-amber" : "text-text-muted hover:text-white")}
              title="Single Chart"
            ><Maximize size={12} /></button>
            <button 
              onClick={() => setLayoutMode('DUAL')}
              className={clsx("p-1 rounded", layoutMode === 'DUAL' ? "bg-accent-amber/20 text-accent-amber" : "text-text-muted hover:text-white")}
              title="Dual Chart"
            ><Columns size={12} /></button>
            <button 
              onClick={() => setLayoutMode('QUAD')}
              className={clsx("p-1 rounded", layoutMode === 'QUAD' ? "bg-accent-amber/20 text-accent-amber" : "text-text-muted hover:text-white")}
              title="Quad Chart"
            ><LayoutGrid size={12} /></button>
          </div>
        )}

        {/* Settings: users enter their own API keys */}
        <button
          onClick={() => setShowSettings(true)}
          title="Settings: your API keys and trading options"
          aria-label="Settings"
          className="shrink-0 p-1.5 rounded border border-border-dark hover:border-accent-amber text-text-secondary hover:text-white"
        >
          <SettingsIcon size={12} />
        </button>
        {showSettings && <SettingsPanel onClose={() => setShowSettings(false)} />}

        {/* Market Scanner Trigger */}
        <button 
          onClick={onOpenScanner}
          className="flex items-center space-x-1.5 bg-elevated-bg border border-border-dark hover:border-accent-amber text-text-secondary hover:text-white px-2 py-1 rounded transition-all text-[9px] font-bold uppercase tracking-wider"
        >
          <LayoutGrid size={12} className="text-accent-amber" />
          <span>Scanner</span>
        </button>

        {/* Kill Switch */}
        {tradingHalted && (
          <button
            onClick={handleResume}
            title={`Trading halted${haltReason ? ` (${haltReason})` : ''}. Click to resume.`}
            className="shrink-0 bg-accent-amber/15 border border-accent-amber text-accent-amber font-sans text-[10px] px-2 py-1 rounded uppercase font-bold whitespace-nowrap"
          >
            Resume
          </button>
        )}
        <button 
          onClick={handleKillAll}
          className="shrink-0 whitespace-nowrap bg-loss-red hover:bg-red-700 text-white font-sans text-[10px] px-2 py-1 rounded flex items-center space-x-1 uppercase tracking-wider font-bold transition-colors shadow-[0_0_10px_rgba(255,61,61,0.2)]"
        >
          <Skull size={12} />
          <span>Kill All</span>
        </button>

      </div>
    </div>
  );
};

export default TopBar;
