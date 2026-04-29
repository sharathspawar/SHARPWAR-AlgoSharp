import React, { useState } from 'react';
import clsx from 'clsx';
import { Play, Pause, Square, Power } from 'lucide-react';
import MarketIntelligence from './MarketIntelligence';
import MacroView from './MacroView';
import { useTerminalStore } from '../store/useTerminalStore';

const BottomTabs = () => {
  const { positions, logs } = useTerminalStore();
  const [activeTab, setActiveTab] = useState('POSITIONS');

  const tabs = [
    { id: 'POSITIONS', label: 'Open Positions' },
    { id: 'MACRO', label: 'Global Macro' },
    { id: 'INTEL', label: 'Market Intelligence' },
    { id: 'ORDERS', label: 'Order History' },
    { id: 'LOG', label: 'Trade Log' },
    { id: 'STRATEGY', label: 'Strategy Console' }
  ];

  return (
    <div className="flex flex-col h-full bg-surface-bg border-t border-border-dark overflow-hidden">
      {/* Tab Header */}
      <div className="h-8 border-b border-border-dark flex bg-elevated-bg shrink-0">
        {tabs.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={clsx(
              "px-4 text-[10px] uppercase font-bold transition-colors border-r border-border-dark",
              activeTab === tab.id ? "bg-primary-bg text-accent-amber border-b-2 border-b-accent-amber" : "text-text-muted hover:text-text-primary"
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content Area */}
      <div className="flex-1 overflow-auto p-1 font-number text-[11px]">
        {activeTab === 'POSITIONS' && (
          <table className="w-full text-left">
            <thead>
              <tr className="text-text-muted uppercase text-[9px] font-bold border-b border-border-dark">
                <th className="py-2 px-2">Symbol</th>
                <th className="py-2 px-2">Qty</th>
                <th className="py-2 px-2">Avg Price</th>
                <th className="py-2 px-2">LTP</th>
                <th className="py-2 px-2">Unrealized P&L</th>
                <th className="py-2 px-2">P&L %</th>
                <th className="py-2 px-2">SL / Tgt</th>
                <th className="py-2 px-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {positions.length > 0 ? positions.map((pos, i) => (
                <tr key={i} className="border-b border-border-dark/50 hover:bg-elevated-bg">
                  <td className="py-2 px-2 font-sans font-bold text-text-primary">{pos.symbol}</td>
                  <td className="py-2 px-2 text-text-secondary">{pos.qty}</td>
                  <td className="py-2 px-2 text-text-muted">{pos.entry.toFixed(2)}</td>
                  <td className="py-2 px-2 font-bold">{pos.ltp.toFixed(2)}</td>
                  <td className={clsx(
                    "py-2 px-2 font-bold",
                    pos.pnl >= 0 ? "text-gain-green" : "text-loss-red"
                  )}>
                    {pos.pnl >= 0 ? "+" : ""}₹{pos.pnl.toLocaleString()}
                  </td>
                  <td className={clsx(
                    "py-2 px-2",
                    pos.pnl >= 0 ? "text-gain-green" : "text-loss-red"
                  )}>
                    {((pos.pnl / (pos.entry * pos.qty)) * 100).toFixed(2)}%
                  </td>
                  <td className="py-2 px-2 text-text-muted">Dynamic SL</td>
                  <td className="py-2 px-2 text-right">
                    <button className="bg-loss-red/20 text-loss-red hover:bg-loss-red hover:text-white px-2 py-0.5 rounded transition-colors uppercase font-bold text-[9px]">Exit</button>
                  </td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-text-muted italic">No open positions detected.</td>
                </tr>
              )}
            </tbody>
          </table>
        )}

        {activeTab === 'MACRO' && <MacroView />}

        {activeTab === 'INTEL' && <MarketIntelligence />}

        {activeTab === 'STRATEGY' && (
          // ... (Strategy code remains same for now)
          <div className="flex flex-col space-y-2 p-2">
            <div className="flex items-center justify-between bg-primary-bg p-2 rounded border border-border-dark">
              <div className="flex flex-col">
                <span className="font-sans font-bold text-text-primary">VWAP Mean Reversion</span>
                <span className="text-[10px] text-text-muted">Status: <span className="text-gain-green font-bold">LIVE</span> | Trades: 12 | P&L: +₹2,100</span>
              </div>
              <div className="flex space-x-2">
                <button className="p-1 hover:bg-white/10 rounded"><Pause size={14} className="text-accent-amber"/></button>
                <button className="p-1 hover:bg-white/10 rounded"><Square size={14} className="text-loss-red"/></button>
              </div>
            </div>
          </div>
        )}
        
        {activeTab === 'ORDERS' && <div className="p-4 text-text-muted italic text-center">Order history fetch in progress...</div>}
        {activeTab === 'LOG' && (
          <div className="p-2 flex flex-col space-y-1 font-mono text-[10px]">
            {logs.length > 0 ? logs.map((log, i) => (
              <div key={i} className="flex space-x-2 border-b border-border-dark/30 pb-1">
                <span className="text-accent-amber shrink-0">[{new Date().toLocaleTimeString()}]</span>
                <span className="text-text-secondary break-all">{log}</span>
              </div>
            )) : <div className="p-4 text-text-muted italic text-center">Waiting for system logs...</div>}
          </div>
        )}
        {activeTab === 'BACKTEST' && <div className="p-4 text-text-muted italic text-center">Select strategy for backtest analysis</div>}
      </div>
    </div>
  );
};

export default BottomTabs;
