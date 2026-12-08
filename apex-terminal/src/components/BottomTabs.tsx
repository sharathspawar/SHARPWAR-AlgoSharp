import { useState } from 'react';
import clsx from 'clsx';
import { Pause, Square, TrendingUp, TrendingDown } from 'lucide-react';
import MacroView from './MacroView';
import { useTerminalStore } from '../store/useTerminalStore';

import PaperTrading from './PaperTrading';
import OptionsChain from './OptionsChain';

const BottomTabs = () => {
  const { positions, holdings, logs, activeWorkspace, orders } = useTerminalStore();
  const [activeTab, setActiveTab] = useState('POSITIONS');

  const tabs = [
    { id: 'POSITIONS', label: 'Open Positions' },
    { id: 'PAPER', label: 'Paper Trading' },
    { id: 'HOLDINGS', label: 'Portfolio (CNC)' },
    { id: 'OPTIONS', label: 'Options Chain', hidden: activeWorkspace !== 'NSE' },
    { id: 'ORDERS', label: 'Order History' },
    { id: 'LOG', label: 'Trade Log' },
    { id: 'STRATEGY', label: 'Strategy Console' },
    { id: 'MACRO', label: 'Global Macro' },
  ];

  return (
    <div className="flex flex-col h-full bg-surface-bg border-t border-border-dark overflow-hidden">
      {/* Tab Header */}
      <div className="h-8 border-b border-border-dark flex bg-elevated-bg shrink-0">
        {tabs.filter(t => !t.hidden).map(tab => (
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
      <div className="flex-1 overflow-auto font-number text-[11px]">
        {activeTab === 'POSITIONS' && (
          <div className="p-1">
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
          </div>
        )}

        {activeTab === 'HOLDINGS' && (
          <div className="p-1">
            <table className="w-full text-left">
              <thead>
                <tr className="text-text-muted uppercase text-[9px] font-bold border-b border-border-dark">
                  <th className="py-2 px-2">Symbol</th>
                  <th className="py-2 px-2">Qty</th>
                  <th className="py-2 px-2">Avg Cost</th>
                  <th className="py-2 px-2">Current LTP</th>
                  <th className="py-2 px-2">Total Value</th>
                  <th className="py-2 px-2">Total P&L</th>
                  <th className="py-2 px-2 text-right">Returns</th>
                </tr>
              </thead>
              <tbody>
                {holdings.length > 0 ? holdings.map((hold, i) => (
                  <tr key={i} className="border-b border-border-dark/50 hover:bg-elevated-bg">
                    <td className="py-2 px-2 font-sans font-bold text-text-primary">
                      <div className="flex items-center space-x-1">
                         <span>{hold.symbol}</span>
                         {hold.pnl >= 0 ? <TrendingUp size={10} className="text-gain-green"/> : <TrendingDown size={10} className="text-loss-red"/>}
                      </div>
                    </td>
                    <td className="py-2 px-2 text-text-secondary">{hold.qty}</td>
                    <td className="py-2 px-2 text-text-muted">{hold.avg_price.toFixed(2)}</td>
                    <td className="py-2 px-2 font-bold">{hold.ltp.toFixed(2)}</td>
                    <td className="py-2 px-2 font-number">₹{(hold.qty * hold.ltp).toLocaleString()}</td>
                    <td className={clsx(
                      "py-2 px-2 font-bold",
                      hold.pnl >= 0 ? "text-gain-green" : "text-loss-red"
                    )}>
                      {hold.pnl >= 0 ? "+" : ""}₹{hold.pnl.toLocaleString()}
                    </td>
                    <td className={clsx(
                      "py-2 px-2 text-right font-bold",
                      hold.pnl_pct >= 0 ? "text-gain-green" : "text-loss-red"
                    )}>
                      {hold.pnl_pct.toFixed(2)}%
                    </td>
                  </tr>
                )) : (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-text-muted italic">No CNC holdings detected. Fetching from Zerodha...</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === 'PAPER' && <PaperTrading />}
        {activeTab === 'OPTIONS' && <OptionsChain />}

        {activeTab === 'MACRO' && <MacroView />}

        {activeTab === 'STRATEGY' && (
          <div className="flex flex-col space-y-2 p-2">
            <div className="flex items-center justify-between bg-primary-bg p-3 rounded border border-border-dark">
              <div className="flex flex-col">
                <span className="font-sans font-bold text-text-primary">AlgoSharp Autonomous Brain</span>
                <span className="text-[10px] text-text-muted">Status: <span className="text-gain-green font-bold uppercase">Scanning</span> | Strategy: 3-Layer Supply/Demand</span>
              </div>
              <div className="flex space-x-2">
                <button className="p-1.5 bg-accent-amber/10 hover:bg-accent-amber/20 rounded border border-accent-amber/20"><Pause size={14} className="text-accent-amber"/></button>
                <button className="p-1.5 bg-loss-red/10 hover:bg-loss-red/20 rounded border border-loss-red/20"><Square size={14} className="text-loss-red"/></button>
              </div>
            </div>
          </div>
        )}
        
        {activeTab === 'ORDERS' && (
          <div className="p-1">
             <table className="w-full text-left">
              <thead>
                <tr className="text-text-muted uppercase text-[9px] font-bold border-b border-border-dark">
                  <th className="py-2 px-2">Time</th>
                  <th className="py-2 px-2">Symbol</th>
                  <th className="py-2 px-2">Type</th>
                  <th className="py-2 px-2">Side</th>
                  <th className="py-2 px-2">Price</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {orders.length === 0 && (
                  <tr><td colSpan={6} className="py-6 text-center text-text-muted italic text-[10px]">No orders recorded this session.</td></tr>
                )}
                {[...orders].reverse().map(o => (
                  <tr key={o.order_id} className="border-b border-border-dark/30">
                    <td className="py-2 px-2 text-text-muted font-number">{new Date(o.timestamp * 1000).toLocaleTimeString('en-IN', { hour12: false, timeZone: 'Asia/Kolkata' })}</td>
                    <td className="py-2 px-2 font-bold">{o.symbol}</td>
                    <td className="py-2 px-2">{o.price == null ? 'MARKET' : 'LIMIT'}</td>
                    <td className={o.side === 'SELL' ? 'py-2 px-2 text-loss-red' : 'py-2 px-2 text-gain-green'}>{o.side ?? '—'} {o.qty ?? ''}</td>
                    <td className="py-2 px-2 font-number">{o.price == null ? '—' : Number(o.price).toFixed(2)}</td>
                    <td className="py-2 px-2"><span className="bg-info-blue/10 text-info-blue px-1 rounded text-[8px] font-bold uppercase">{o.status}</span></td>
                  </tr>
                ))}
              </tbody>
             </table>
          </div>
        )}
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
      </div>
    </div>
  );
};

export default BottomTabs;
