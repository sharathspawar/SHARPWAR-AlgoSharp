import React from 'react';
import clsx from 'clsx';

interface Trade {
  time: string;
  price: string;
  size: number;
  up: boolean;
}

const TimeAndSales = () => {
  const trades: Trade[] = [
    { time: '21:00:15', price: '2945.15', size: 150, up: true },
    { time: '21:00:14', price: '2945.10', size: 25, up: false },
    { time: '21:00:14', price: '2945.10', size: 10, up: false },
    { time: '21:00:13', price: '2945.15', size: 500, up: true },
    { time: '21:00:12', price: '2945.20', size: 1200, up: true },
    { time: '21:00:10', price: '2945.15', size: 50, up: false },
    { time: '21:00:09', price: '2945.10', size: 80, up: false },
    { time: '21:00:08', price: '2945.15', size: 200, up: true },
    { time: '21:00:07', price: '2945.15', size: 15, up: true },
    { time: '21:00:05', price: '2945.10', size: 300, up: false },
  ];

  return (
    <div className="flex flex-col h-full bg-surface-bg font-number text-[11px]">
      <div className="grid grid-cols-3 px-2 py-1 border-b border-border-dark text-text-muted font-sans font-bold uppercase text-[9px]">
        <span>Time</span>
        <span className="text-right">Price</span>
        <span className="text-right">Size</span>
      </div>
      <div className="flex-1 overflow-y-auto">
        {trades.map((trade, i) => (
          <div key={i} className="grid grid-cols-3 px-2 py-0.5 hover:bg-white/5 cursor-pointer">
            <span className="text-text-muted">{trade.time}</span>
            <span className={clsx("text-right font-bold", trade.up ? "text-gain-green" : "text-loss-red")}>
              {trade.price}
            </span>
            <span className={clsx("text-right", trade.size > 100 ? "text-text-primary font-bold" : "text-text-secondary")}>
              {trade.size.toLocaleString()}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

export default TimeAndSales;
