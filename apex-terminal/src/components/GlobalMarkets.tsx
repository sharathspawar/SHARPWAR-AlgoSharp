import React from 'react';
import clsx from 'clsx';

// Mock Data for Global Strip
const Tickers = [
  { symbol: 'NIFTY 50', price: '22,453.30', change: '+0.45%', up: true },
  { symbol: 'SENSEX', price: '73,952.10', change: '+0.41%', up: true },
  { symbol: 'BANKNIFTY', price: '48,159.00', change: '-0.12%', up: false },
  { symbol: 'SGX NIFTY', price: '22,510.50', change: '+0.51%', up: true },
  { symbol: 'S&P 500', price: '5,145.20', change: '+0.11%', up: true },
  { symbol: 'NASDAQ', price: '18,124.80', change: '+0.25%', up: true },
  { symbol: 'VIX INDIA', price: '14.15', change: '-1.20%', up: false },
  { symbol: 'US VIX', price: '13.80', change: '+2.10%', up: true },
  { symbol: 'GOLD', price: '2,156.40', change: '+0.80%', up: true },
  { symbol: 'CRUDE WTI', price: '82.15', change: '-0.40%', up: false },
  { symbol: 'USD/INR', price: '83.24', change: '-0.05%', up: false },
  { symbol: 'BTC/USD', price: '68,450', change: '+1.45%', up: true },
];

const Sparkline = ({ up }: { up: boolean }) => {
  const color = up ? 'var(--color-gain-green)' : 'var(--color-loss-red)';
  // simple mock path
  const path = up 
    ? "M 0 10 L 5 8 L 10 9 L 15 5 L 20 6 L 25 2"
    : "M 0 2 L 5 4 L 10 3 L 15 8 L 20 7 L 25 10";
  return (
    <svg width="25" height="12" viewBox="0 0 25 12" className="opacity-75">
      <path d={path} fill="transparent" stroke={color} strokeWidth="1.5" />
    </svg>
  );
};

const GlobalMarkets = () => {
  return (
    <div className="h-8 border-b border-border-dark bg-primary-bg overflow-hidden flex items-center shrink-0">
      <div className="flex animate-marquee whitespace-nowrap px-4 space-x-6">
        {/* We would duplicate this for an infinite marquee effect, but flex wrap/scroll is fine too */}
        <div className="flex space-x-8">
            {Tickers.map(t => (
            <div key={t.symbol} className="flex items-center space-x-3 text-[11px] select-none">
                <span className="text-text-muted font-sans font-bold">{t.symbol}</span>
                <span className="font-number text-text-primary">{t.price}</span>
                <span className={clsx("font-number font-bold", t.up ? "text-gain-green" : "text-loss-red")}>
                {t.change}
                </span>
                <Sparkline up={t.up} />
            </div>
            ))}
        </div>
      </div>
    </div>
  );
};

export default GlobalMarkets;
