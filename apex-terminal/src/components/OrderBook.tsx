import React from 'react';
import { useTerminalStore } from '../store/useTerminalStore';

interface Level {
  price: string;
  size: number;
  total: number;
}

const OrderBook = () => {
  const { focusedIndex, selectedSymbols, marketUpdate } = useTerminalStore();
  const currentSymbol = selectedSymbols[focusedIndex] || 'RELIANCE';

  const bids: Level[] = [
    { price: (2945.10).toFixed(2), size: 1250, total: 1250 },
    { price: (2945.00).toFixed(2), size: 850, total: 2100 },
    { price: (2944.90).toFixed(2), size: 2100, total: 4200 },
    { price: (2944.80).toFixed(2), size: 3400, total: 7600 },
    { price: (2944.75).toFixed(2), size: 120, total: 7720 },
  ];

  const asks: Level[] = [
    { price: (2945.20).toFixed(2), size: 450, total: 450 },
    { price: (2945.30).toFixed(2), size: 900, total: 1350 },
    { price: (2945.40).toFixed(2), size: 1500, total: 2850 },
    { price: (2945.50).toFixed(2), size: 2400, total: 5250 },
    { price: (2945.60).toFixed(2), size: 110, total: 5360 },
  ];

  const maxTotal = 8000;
  const currentPrice = (marketUpdate && marketUpdate.symbol === currentSymbol) ? marketUpdate.price : 2945.15;

  return (
    <div className="flex flex-col h-full bg-surface-bg font-number text-[11px]">
      <div className="px-3 py-1 bg-elevated-bg border-b border-border-dark flex justify-between">
        <span className="font-bold text-text-primary text-[10px]">{currentSymbol}</span>
        <span className="text-[10px] text-text-muted">MARKET DEPTH</span>
      </div>
      <div className="grid grid-cols-3 px-2 py-1 border-b border-border-dark text-text-muted font-sans font-bold uppercase text-[9px]">
        <span>Size</span>
        <span className="text-center">Price</span>
        <span className="text-right">Total</span>
      </div>

      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Asks (Sellers) */}
        <div className="flex flex-col-reverse">
          {asks.map((level, i) => (
            <div key={i} className="grid grid-cols-3 px-2 py-0.5 relative group cursor-pointer hover:bg-loss-red/10">
              <div 
                className="absolute right-0 top-0 bottom-0 bg-loss-red/20 pointer-events-none" 
                style={{ width: `${(level.total / maxTotal) * 100}%` }}
              />
              <span className="z-10 text-loss-red">{level.size.toLocaleString()}</span>
              <span className="z-10 text-center text-text-primary font-bold">{level.price}</span>
              <span className="z-10 text-right text-text-secondary">{level.total.toLocaleString()}</span>
            </div>
          ))}
        </div>

        {/* Spread / Mid Price */}
        <div className="bg-elevated-bg border-y border-border-dark px-2 py-1 flex justify-between items-center">
          <span className="text-[10px] text-text-muted">SPREAD: 0.10</span>
          <span className="text-sm font-bold text-accent-amber">{currentPrice.toFixed(2)}</span>
        </div>

        {/* Bids (Buyers) */}
        <div className="flex flex-col">
          {bids.map((level, i) => (
            <div key={i} className="grid grid-cols-3 px-2 py-0.5 relative group cursor-pointer hover:bg-gain-green/10">
              <div 
                className="absolute left-0 top-0 bottom-0 bg-gain-green/20 pointer-events-none" 
                style={{ width: `${(level.total / maxTotal) * 100}%` }}
              />
              <span className="z-10 text-gain-green">{level.size.toLocaleString()}</span>
              <span className="z-10 text-center text-text-primary font-bold">{level.price}</span>
              <span className="z-10 text-right text-text-secondary">{level.total.toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default OrderBook;
