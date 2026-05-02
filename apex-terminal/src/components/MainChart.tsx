import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType } from 'lightweight-charts';
import type { IChartApi, ISeriesApi, IPriceLine } from 'lightweight-charts';
import { Maximize2, Settings, Crosshair, TrendingUp, BarChart2, Layers, Camera } from 'lucide-react';
import clsx from 'clsx';
import { useTerminalStore } from '../store/useTerminalStore';

// Generate more realistic intraday data based on timeframe
const generateData = (tf: string) => {
  const data = [];
  let time = Math.floor(Date.now() / 1000) - (200 * 60 * 5);
  let currentPrice = 2945;
  const interval = tf.includes('m') ? parseInt(tf) * 60 : 
                   tf.includes('H') ? parseInt(tf) * 3600 : 86400;

  for (let i = 0; i < 200; i++) {
    const volatility = currentPrice * 0.002;
    const open = currentPrice + (Math.random() - 0.5) * volatility;
    const high = open + Math.random() * volatility;
    const low = open - Math.random() * volatility;
    const close = low + Math.random() * (high - low);
    
    data.push({ time: time as any, open, high, low, close });
    currentPrice = close;
    time += interval;
  }
  return data;
};

interface MainChartProps {
  symbol?: string;
}

const MainChart = ({ symbol: initialSymbol = 'RELIANCE' }: MainChartProps) => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick" | "Line"> | null>(null);
  const emaSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const priceLinesRef = useRef<IPriceLine[]>([]);
  
  const { positions, socket, marketUpdate } = useTerminalStore();
  const [symbol, setSymbol] = useState(initialSymbol);
  const [timeframe, setTimeframe] = useState('5m');
  const [showIndicators, setShowIndicators] = useState(true);
  const [chartType, setChartType] = useState<'CANDLE' | 'LINE'>('CANDLE');
  const [selectedTool, setSelectedTool] = useState<string | null>(null);
  const [isSearching, setIsSearching] = useState(false);

  // Initialize Chart
  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#8B8FA8',
      },
      grid: {
        vertLines: { color: 'rgba(30, 33, 48, 0.4)' },
        horzLines: { color: 'rgba(30, 33, 48, 0.4)' },
      },
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
      timeScale: {
        timeVisible: true,
        borderColor: '#1E2130',
      },
      crosshair: {
        mode: 1,
        vertLine: { color: '#F0A500', labelBackgroundColor: '#F0A500' },
        horzLine: { color: '#F0A500', labelBackgroundColor: '#F0A500' },
      }
    });

    chartRef.current = chart;

    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
        });
      }
    };

    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, []);

  // Update Data and Series
  useEffect(() => {
    if (!chartRef.current) return;
    
    const fetchData = async () => {
      try {
          if (seriesRef.current) {
            chartRef.current.removeSeries(seriesRef.current);
            seriesRef.current = null;
          }
          if (emaSeriesRef.current) {
            chartRef.current.removeSeries(emaSeriesRef.current);
            emaSeriesRef.current = null;
          }

          // Map TF to backend interval
          const intervalMap: Record<string, string> = {
            '1m': 'minute', '5m': '5minute', '15m': '15minute', '30m': '30minute', '1H': '60minute', '1D': 'day'
          };
          const interval = intervalMap[timeframe] || '5minute';

          let data: any[] = [];
          try {
            const response = await fetch(`http://localhost:8000/chart/${symbol}?interval=${interval}`);
            const result = await response.json();
            if (result.status === 'success' && result.data.length > 0) {
              data = result.data;
            } else {
              data = generateData(timeframe);
            }
          } catch (e) {
            data = generateData(timeframe);
          }

          if (chartType === 'CANDLE') {
            const candleSeries = chartRef.current.addCandlestickSeries({
              upColor: '#00C853',
              downColor: '#FF3D3D',
              borderVisible: false,
              wickUpColor: '#00C853',
              wickDownColor: '#FF3D3D',
            });
            candleSeries.setData(data as any);
            seriesRef.current = candleSeries;
          } else {
            const lineSeries = chartRef.current.addLineSeries({
              color: '#00C853',
              lineWidth: 2,
            });
            lineSeries.setData(data.map(d => ({ time: d.time, value: d.close })));
            seriesRef.current = lineSeries;
          }

          const emaSeries = chartRef.current.addLineSeries({ 
            color: '#F0A500', 
            lineWidth: 1, 
            visible: showIndicators 
          });
          const emaData = data.map(d => ({ time: d.time, value: (d.high + d.low + d.close) / 3 }));
          emaSeries.setData(emaData);
          emaSeriesRef.current = emaSeries;

          chartRef.current.timeScale().fitContent();
          renderPositionLines();
      } catch (err) {
          console.error("Chart Update Error:", err);
      }
    };

    fetchData();
  }, [chartType, timeframe, symbol, chartRef.current]);

  // Subscription Logic
  useEffect(() => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: 'SUBSCRIBE', symbol }));
    }
    return () => {
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: 'UNSUBSCRIBE', symbol }));
      }
    };
  }, [symbol, socket]);

  // Real-time Update Logic
  useEffect(() => {
    if (marketUpdate && marketUpdate.symbol === symbol && seriesRef.current) {
      try {
        seriesRef.current.update({
          time: marketUpdate.time as any,
          close: marketUpdate.price,
          open: marketUpdate.price, 
          high: marketUpdate.price,
          low: marketUpdate.price
        } as any);
      } catch (e) {
        // ignore tick if time is invalid (e.g. before start)
      }
    }
  }, [marketUpdate]);

  const renderPositionLines = () => {
    if (!seriesRef.current || chartType !== 'CANDLE') return;

    // Clear old lines
    try {
        priceLinesRef.current.forEach(line => {
            if (seriesRef.current) {
                (seriesRef.current as any).removePriceLine(line);
            }
        });
        priceLinesRef.current = [];

        const pos = positions.find(p => p.symbol === symbol);
        if (pos && seriesRef.current) {
          const s = seriesRef.current as any;
          const entryLine = s.createPriceLine({
            price: pos.entry,
            color: '#8B8FA8',
            lineWidth: 1,
            lineStyle: 2,
            axisLabelVisible: true,
            title: 'ENTRY',
          });
          
          const slLine = s.createPriceLine({
            price: pos.entry * (pos.direction === 'BUY' ? 0.99 : 1.01),
            color: '#FF3D3D',
            lineWidth: 2,
            lineStyle: 0,
            axisLabelVisible: true,
            title: 'STOP LOSS',
          });

          const tgtLine = s.createPriceLine({
            price: pos.entry * (pos.direction === 'BUY' ? 1.02 : 0.98),
            color: '#00C853',
            lineWidth: 2,
            lineStyle: 0,
            axisLabelVisible: true,
            title: 'TARGET',
          });

          priceLinesRef.current = [entryLine, slLine, tgtLine];
        }
    } catch (err) {
        console.warn("PriceLine Error:", err);
    }
  };

  useEffect(() => {
    renderPositionLines();
  }, [positions, showIndicators, symbol]);

  return (
    <div className="flex flex-col h-full w-full border border-border-dark bg-surface-bg relative overflow-hidden group">
      <div className="h-10 border-b border-border-dark flex items-center justify-between px-3 bg-elevated-bg shrink-0">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            {isSearching ? (
              <input 
                autoFocus
                onBlur={() => setIsSearching(false)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    setSymbol(e.currentTarget.value.toUpperCase());
                    setIsSearching(false);
                  }
                }}
                className="bg-primary-bg border border-accent-amber/50 rounded px-2 py-0.5 text-[10px] text-white w-24 outline-none"
                placeholder="SEARCH..."
              />
            ) : (
              <span 
                onClick={() => setIsSearching(true)}
                className="font-bold text-text-primary text-sm tracking-tight cursor-pointer hover:text-accent-amber"
              >{symbol}</span>
            )}
            <span className="text-[9px] text-accent-amber font-bold border border-accent-amber/30 px-1 rounded">LIVE</span>
          </div>
          <div className="w-px h-4 bg-border-dark"></div>
          <div className="flex space-x-0.5">
            {['1m','5m','15m','30m','1H','1D'].map(tf => (
              <button key={tf} onClick={() => setTimeframe(tf)}
                className={clsx("w-7 py-1 text-[9px] rounded hover:bg-primary-bg transition-colors font-bold uppercase",
                  timeframe === tf ? "text-accent-amber bg-primary-bg" : "text-text-muted"
                )}
              >{tf}</button>
            ))}
          </div>
        </div>
        <div className="flex items-center space-x-2 text-text-muted opacity-40 group-hover:opacity-100 transition-opacity">
          <button onClick={() => setChartType('CANDLE')} className={clsx("p-1 rounded", chartType === 'CANDLE' ? "text-accent-amber" : "")}><BarChart2 size={12} /></button>
          <button onClick={() => setChartType('LINE')} className={clsx("p-1 rounded", chartType === 'LINE' ? "text-accent-amber" : "")}><TrendingUp size={12} /></button>
          <button onClick={() => setShowIndicators(!showIndicators)} className={clsx(showIndicators ? "text-accent-amber" : "")}><Layers size={12} /></button>
          <button onClick={() => {
            if (chartRef.current) {
              const dataUrl = chartRef.current.takeScreenshot().toDataURL();
              const link = document.createElement('a');
              link.download = `${symbol}-chart.png`;
              link.href = dataUrl;
              link.click();
            }
          }}><Camera size={12} /></button>
          <button className="hover:text-white"><Settings size={12} /></button>
          <button className="hover:text-white"><Maximize2 size={12} /></button>
        </div>
      </div>
      <div className="flex-1 flex overflow-hidden">
        <div className="w-8 border-r border-border-dark bg-elevated-bg flex flex-col items-center py-4 space-y-4 text-text-muted shrink-0 opacity-40 group-hover:opacity-100 transition-opacity">
          <button onClick={() => setSelectedTool('CROSS')} className={clsx("p-1.5 rounded", selectedTool === 'CROSS' && "text-accent-amber")}><Crosshair size={14} /></button>
          <button onClick={() => setSelectedTool('LINE')} className={clsx("p-1.5 rounded", selectedTool === 'LINE' && "text-accent-amber")}><TrendingUp size={14} /></button>
        </div>
        <div className="flex-1 relative" ref={chartContainerRef}>
          <div className="absolute top-2 left-2 z-10 pointer-events-none bg-primary-bg/60 p-1.5 rounded border border-border-dark/50">
             <div className="text-[9px] font-number text-text-primary flex space-x-2">
               <span>O:<span className="text-gain-green">2940.1</span></span>
               <span>H:<span className="text-gain-green">2955.5</span></span>
               <span>L:<span className="text-loss-red">2930.0</span></span>
               <span>C:<span className="text-gain-green">2945.2</span></span>
             </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MainChart;
