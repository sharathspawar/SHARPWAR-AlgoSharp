import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType } from 'lightweight-charts';
import type { IChartApi, ISeriesApi } from 'lightweight-charts';
import { Maximize2, Settings, Crosshair, TrendingUp, BarChart2, Layers } from 'lucide-react';
import clsx from 'clsx';

// Generate some mock candlestick data
const generateData = () => {
  const data = [];
  let time = new Date(2024, 0, 1).getTime() / 1000;
  let currentPrice = 150;

  for (let i = 0; i < 200; i++) {
    const open = currentPrice + (Math.random() - 0.5) * 5;
    const high = open + Math.random() * 5;
    const low = open - Math.random() * 5;
    const close = low + Math.random() * (high - low);
    
    data.push({ time, open, high, low, close });
    currentPrice = close;
    time += 86400; // 1 day
  }
  return data;
};

const MainChart = () => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [timeframe, setTimeframe] = useState('1D');

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#8B8FA8', // text-secondary
      },
      grid: {
        vertLines: { color: 'rgba(30, 33, 48, 0.4)' },
        horzLines: { color: 'rgba(30, 33, 48, 0.4)' },
      },
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderColor: '#1E2130',
      },
      rightPriceScale: {
        borderColor: '#1E2130',
      },
      crosshair: {
        mode: 1, // Normal mode
        vertLine: {
            color: '#8B8FA8',
            width: 1,
            style: 1,
            labelBackgroundColor: '#F0A500',
        },
        horzLine: {
            color: '#8B8FA8',
            width: 1,
            style: 1,
            labelBackgroundColor: '#F0A500',
        },
      }
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#00C853',
      downColor: '#FF3D3D',
      borderVisible: false,
      wickUpColor: '#00C853',
      wickDownColor: '#FF3D3D',
    });

    candleSeries.setData(generateData());
    
    // Add a mock EMA
    const emaSeries = chart.addLineSeries({ color: '#F0A500', lineWidth: 1 });
    const emaData = generateData().map(d => ({ time: d.time, value: (d.high + d.low) / 2 }));
    emaSeries.setData(emaData);

    chartRef.current = chart;
    seriesRef.current = candleSeries;

    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
        });
      }
    };

    window.addEventListener('resize', handleResize);
    
    // Fit content
    chart.timeScale().fitContent();

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, []);

  return (
    <div className="flex flex-col h-full w-full border border-border-dark bg-surface-bg relative">
      {/* Chart Toolbar */}
      <div className="h-10 border-b border-border-dark flex items-center justify-between px-3 bg-elevated-bg shrink-0">
        
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2">
            <span className="font-bold text-text-primary text-sm">RELIANCE</span>
            <span className="text-xs text-text-muted bg-primary-bg px-1.5 py-0.5 rounded">NSE</span>
          </div>
          
          <div className="w-px h-4 bg-border-dark"></div>

          <div className="flex space-x-1">
            {['1m','5m','15m','1H','4H','1D','1W'].map(tf => (
              <button 
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={clsx(
                  "px-2 py-1 text-xs rounded hover:bg-primary-bg transition-colors font-bold",
                  timeframe === tf ? "text-accent-amber bg-primary-bg" : "text-text-secondary"
                )}
              >
                {tf}
              </button>
            ))}
          </div>
          
          <div className="w-px h-4 bg-border-dark"></div>

          {/* Tools mock */}
          <div className="flex space-x-2 text-text-secondary">
            <button className="p-1 hover:text-white transition-colors"><Crosshair size={14} /></button>
            <button className="p-1 hover:text-white transition-colors"><TrendingUp size={14} /></button>
            <button className="p-1 hover:text-white transition-colors"><BarChart2 size={14} /></button>
            <button className="p-1 hover:text-white transition-colors flex items-center space-x-1 text-xs">
              <Layers size={14} /> <span>Indicators</span>
            </button>
          </div>
        </div>

        <div className="flex space-x-2 text-text-secondary">
          <button className="p-1 hover:text-white transition-colors"><Settings size={14} /></button>
          <button className="p-1 hover:text-white transition-colors"><Maximize2 size={14} /></button>
        </div>

      </div>

      {/* Chart Canvas Area */}
      <div className="flex-1 relative" ref={chartContainerRef}>
        {/* Absolute floating legend */}
        <div className="absolute top-2 left-2 z-10 pointer-events-none">
           <div className="text-xs font-mono text-text-primary mb-1">
             O: <span className="text-gain-green">2940.10</span> H: <span className="text-gain-green">2955.50</span> L: <span className="text-loss-red">2930.00</span> C: <span className="text-gain-green">2945.20</span>
           </div>
           <div className="text-xs font-mono text-accent-amber">
             EMA(20): 2910.45
           </div>
        </div>
      </div>
    </div>
  );
};

export default MainChart;
