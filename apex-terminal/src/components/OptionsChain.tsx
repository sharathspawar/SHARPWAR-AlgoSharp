import React, { useState } from 'react';
import clsx from 'clsx';

interface StrikeData {
  strike: number;
  callBid: string;
  callAsk: string;
  callDelta: string;
  putBid: string;
  putAsk: string;
  putDelta: string;
  itm: 'CALL' | 'PUT' | 'NONE';
}

const OptionsChain = () => {
  const [expiry, setExpiry] = useState('25 APR 2024');
  
  const strikes: StrikeData[] = [
    { strike: 22400, callBid: '145.20', callAsk: '146.10', callDelta: '0.65', putBid: '22.10', putAsk: '22.80', putDelta: '-0.35', itm: 'CALL' },
    { strike: 22450, callBid: '110.50', callAsk: '111.40', callDelta: '0.58', putBid: '35.40', putAsk: '36.20', putDelta: '-0.42', itm: 'CALL' },
    { strike: 22500, callBid: '82.30', callAsk: '83.10', callDelta: '0.50', putBid: '56.70', putAsk: '57.50', putDelta: '-0.50', itm: 'NONE' }, // ATM
    { strike: 22550, callBid: '58.90', callAsk: '59.60', callDelta: '0.42', putBid: '84.20', putAsk: '85.10', putDelta: '-0.58', itm: 'PUT' },
    { strike: 22600, callBid: '41.20', callAsk: '42.00', callDelta: '0.34', putBid: '115.80', putAsk: '116.70', putDelta: '-0.66', itm: 'PUT' },
  ];

  return (
    <div className="flex flex-col h-full bg-surface-bg font-number text-[10px]">
      {/* Expiry Selector */}
      <div className="p-2 border-b border-border-dark flex items-center justify-between bg-primary-bg">
        <span className="text-text-muted font-bold uppercase text-[9px]">Expiry</span>
        <select 
          value={expiry}
          onChange={(e) => setExpiry(e.target.value)}
          className="bg-elevated-bg border border-border-dark text-text-primary text-[10px] rounded px-1 outline-none font-bold"
        >
          <option>25 APR 2024</option>
          <option>02 MAY 2024</option>
          <option>30 MAY 2024</option>
        </select>
      </div>

      {/* Header */}
      <div className="grid grid-cols-5 px-2 py-1 border-b border-border-dark text-text-muted font-sans font-bold uppercase text-[8px] bg-elevated-bg">
        <span>C-Delta</span>
        <span className="text-center">Call B/A</span>
        <span className="text-center">Strike</span>
        <span className="text-center">Put B/A</span>
        <span className="text-right">P-Delta</span>
      </div>

      <div className="flex-1 overflow-y-auto">
        {strikes.map((s, i) => (
          <div key={i} className="grid grid-cols-5 px-2 py-1 border-b border-border-dark/30 hover:bg-white/5 items-center">
            {/* Call Delta */}
            <span className="text-text-secondary">{s.callDelta}</span>
            
            {/* Call Bid/Ask */}
            <div className={clsx(
              "flex flex-col items-center justify-center rounded-sm",
              s.itm === 'CALL' ? "bg-gain-green/10" : ""
            )}>
              <span className="text-gain-green">{s.callBid}</span>
              <span className="text-text-muted text-[8px]">{s.callAsk}</span>
            </div>

            {/* Strike */}
            <div className="text-center font-bold text-accent-amber bg-primary-bg py-1 rounded border border-border-dark shadow-sm">
              {s.strike}
            </div>

            {/* Put Bid/Ask */}
            <div className={clsx(
              "flex flex-col items-center justify-center rounded-sm",
              s.itm === 'PUT' ? "bg-loss-red/10" : ""
            )}>
              <span className="text-loss-red">{s.putBid}</span>
              <span className="text-text-muted text-[8px]">{s.putAsk}</span>
            </div>

            {/* Put Delta */}
            <span className="text-right text-text-secondary">{s.putDelta}</span>
          </div>
        ))}
      </div>

      {/* IV Smile Mini Chart Placeholder */}
      <div className="h-20 border-t border-border-dark bg-primary-bg p-2 flex flex-col">
        <span className="text-[8px] text-text-muted font-bold uppercase mb-1">IV Skew (ATM: 14.5%)</span>
        <div className="flex-1 flex items-end justify-between space-x-1 px-2">
          {[12, 10, 8, 9, 11, 14].map((h, i) => (
            <div key={i} className="flex-1 bg-info-blue/30 border-t border-info-blue" style={{ height: `${h*4}%` }}></div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default OptionsChain;
