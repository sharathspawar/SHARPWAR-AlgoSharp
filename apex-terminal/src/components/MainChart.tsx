import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createChart, ColorType } from 'lightweight-charts';
import type { IChartApi, ISeriesApi, IPriceLine } from 'lightweight-charts';
import { Maximize2, Settings, Crosshair, TrendingUp, BarChart2, Layers, Camera, Target, ArrowUpCircle } from 'lucide-react';
import clsx from 'clsx';
import { useTerminalStore } from '../store/useTerminalStore';
import { NseHttpError, fmtPrice, useNseHistory, useNseQuote } from '../lib/nse';
import { placeOrder } from '../lib/orders';
import type { NseQuote } from '../lib/nse';

const EMA_PERIOD = 20;

interface Bar { time: string; open: number; high: number; low: number; close: number }

/** Exponential moving average of closes; the first value is the SMA of the first `period` bars. */
const ema = (bars: Bar[], period: number) => {
  const out: { time: string; value: number }[] = [];
  if (bars.length < period) return out;
  const k = 2 / (period + 1);
  let prev = bars.slice(0, period).reduce((sum, b) => sum + b.close, 0) / period;
  out.push({ time: bars[period - 1].time, value: prev });
  for (let i = period; i < bars.length; i++) {
    prev = bars[i].close * k + prev * (1 - k);
    out.push({ time: bars[i].time, value: prev });
  }
  return out;
};

/**
 * Today's daily bar from the delayed live quote, when NSE's end-of-day history
 * does not have today yet. Null outside market days or if the quote lacks O/H/L.
 */
const todayBarFrom = (quote: NseQuote | undefined, lastHistoryDate: string | undefined): Bar | null => {
  if (!quote?.as_of || quote.open == null || quote.high == null || quote.low == null) return null;
  const date = quote.as_of.slice(0, 10); // backend sends IST timestamps
  if (!lastHistoryDate || date <= lastHistoryDate) return null;
  return { time: date, open: quote.open, high: quote.high, low: quote.low, close: quote.ltp };
};

const INTRADAY_UNAVAILABLE = 'Intraday candles need a broker feed, which is not connected yet. NSE public data is daily.';

interface PlannedOrder {
  entry: number;
  sl: number;
  target: number;
}

interface MainChartProps {
  symbol?: string;
  index: number;
}

const MainChart = (props: MainChartProps) => {
  const { symbol: initialSymbol = 'RELIANCE', index } = props;
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick" | "Line"> | null>(null);
  const emaSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const priceLinesRef = useRef<IPriceLine[]>([]);
  
  const [symbol, setSymbol] = useState(initialSymbol);
  const [showSettings, setShowSettings] = useState(false);
  const [showVertGrid, setShowVertGrid] = useState(true);
  const [showHorzGrid, setShowHorzGrid] = useState(true);
  const [showPriceLabels, setShowPriceLabels] = useState(true);
  const [plannedOrder, setPlannedOrder] = useState<PlannedOrder | null>(null);
  
  // Sync internal symbol state with prop
  useEffect(() => {
    setSymbol(initialSymbol);
    setPlannedOrder(null); // a plan drawn for one symbol must never be sent for another
  }, [initialSymbol]);

  const { positions, socket, maximizedIndex, setMaximizedIndex, orderQty } = useTerminalStore();
  const [timeframe, setTimeframe] = useState('1D');
  const [showIndicators, setShowIndicators] = useState(false);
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

    const observer = new ResizeObserver(() => {
      if (chartContainerRef.current && chartRef.current) {
        const w = chartContainerRef.current.clientWidth;
        const h = chartContainerRef.current.clientHeight;
        if (w > 0 && h > 0) {
          chartRef.current.resize(w, h);
        }
      }
    });

    if (chartContainerRef.current) {
      observer.observe(chartContainerRef.current);
    }

    // Initial resize to catch any immediate layout state
    setTimeout(() => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.resize(
          chartContainerRef.current.clientWidth,
          chartContainerRef.current.clientHeight
        );
      }
    }, 100);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      emaSeriesRef.current = null;
      priceLinesRef.current = [];
    };
  }, []);

  // ---- Data: NSE daily history + today's bar from the delayed live quote ----
  const isDaily = timeframe === '1D';
  const history = useNseHistory(symbol, 12, isDaily);
  const liveQuote = useNseQuote(symbol, isDaily);
  const candles = history.data?.candles;
  const todayBar = useMemo(
    () => todayBarFrom(liveQuote.data, candles?.[candles.length - 1]?.time),
    [liveQuote.data, candles]
  );
  const lastBar: Bar | undefined = todayBar ?? candles?.[candles.length - 1];
  const lastHistoryEmaRef = useRef<number | null>(null);

  // Build the series whenever the history, symbol or chart type changes.
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    if (seriesRef.current) {
      chart.removeSeries(seriesRef.current);
      seriesRef.current = null;
    }
    if (emaSeriesRef.current) {
      chart.removeSeries(emaSeriesRef.current);
      emaSeriesRef.current = null;
    }
    priceLinesRef.current = [];
    lastHistoryEmaRef.current = null;
    if (!isDaily || !candles || candles.length === 0) return;

    const bars: Bar[] = candles.map(c => ({ time: c.time, open: c.open, high: c.high, low: c.low, close: c.close }));
    if (chartType === 'CANDLE') {
      const candleSeries = chart.addCandlestickSeries({
        upColor: '#00C853',
        downColor: '#FF3D3D',
        borderVisible: false,
        wickUpColor: '#00C853',
        wickDownColor: '#FF3D3D',
      });
      candleSeries.setData(bars);
      seriesRef.current = candleSeries;
    } else {
      const lineSeries = chart.addLineSeries({ color: '#00C853', lineWidth: 2 });
      lineSeries.setData(bars.map(b => ({ time: b.time, value: b.close })));
      seriesRef.current = lineSeries;
    }

    const emaPoints = ema(bars, EMA_PERIOD);
    lastHistoryEmaRef.current = emaPoints.length ? emaPoints[emaPoints.length - 1].value : null;
    const emaSeries = chart.addLineSeries({
      color: '#F0A500',
      lineWidth: 1,
      visible: showIndicators,
      title: `EMA ${EMA_PERIOD}`,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    emaSeries.setData(emaPoints);
    emaSeriesRef.current = emaSeries;

    chart.timeScale().fitContent();
    renderPositionLines();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chartType, candles, isDaily]);

  // Apply / move today's bar as the delayed quote refreshes, without rebuilding the series.
  useEffect(() => {
    if (!todayBar || !seriesRef.current) return;
    // lightweight-charts rewrites `time` in the object it is given, so always pass a copy.
    if (chartType === 'CANDLE') {
      (seriesRef.current as ISeriesApi<'Candlestick'>).update({ ...todayBar });
    } else {
      (seriesRef.current as ISeriesApi<'Line'>).update({ time: todayBar.time, value: todayBar.close });
    }
    const prevEma = lastHistoryEmaRef.current;
    if (prevEma != null && emaSeriesRef.current) {
      const k = 2 / (EMA_PERIOD + 1);
      emaSeriesRef.current.update({ time: todayBar.time, value: todayBar.close * k + prevEma * (1 - k) });
    }
  }, [todayBar, chartType, candles]);

  useEffect(() => {
    emaSeriesRef.current?.applyOptions({ visible: showIndicators });
  }, [showIndicators]);

  const chartMessage = !isDaily
    ? INTRADAY_UNAVAILABLE
    : history.isPending
      ? `Loading NSE daily history for ${symbol}…`
      : history.isError
        ? history.error instanceof NseHttpError && history.error.status === 404
          ? `No NSE data for ${symbol}.`
          : `NSE data unavailable: ${(history.error as Error).message}`
        : candles && candles.length === 0
          ? `No NSE data for ${symbol}.`
          : null;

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

  const [draggingLine, setDraggingLine] = useState<string | null>(null);

  const handleMouseDown = (e: React.MouseEvent) => {
    if (!seriesRef.current || !chartContainerRef.current) return false;
    
    const rect = chartContainerRef.current.getBoundingClientRect();
    const y = e.clientY - rect.top;

    // Detect Planned Order Lines First (20px hit area)
    if (plannedOrder) {
      const pEntryCoord = seriesRef.current.priceToCoordinate(plannedOrder.entry);
      const pSlCoord = seriesRef.current.priceToCoordinate(plannedOrder.sl);
      const pTgtCoord = seriesRef.current.priceToCoordinate(plannedOrder.target);
      
      if (pEntryCoord !== null && Math.abs(y - pEntryCoord) < 20) {
        setDraggingLine('PLAN_ENTRY');
        return true;
      } else if (pSlCoord !== null && Math.abs(y - pSlCoord) < 20) {
        setDraggingLine('PLAN_SL');
        return true;
      } else if (pTgtCoord !== null && Math.abs(y - pTgtCoord) < 20) {
        setDraggingLine('PLAN_TGT');
        return true;
      }
    }

    const pos = positions.find(p => p.symbol === symbol);
    if (!pos) return false;

    const slPrice = pos.entry * (pos.direction === 'BUY' ? 0.99 : 1.01);
    const tgtPrice = pos.entry * (pos.direction === 'BUY' ? 1.02 : 0.98);

    const slCoord = seriesRef.current.priceToCoordinate(slPrice);
    const tgtCoord = seriesRef.current.priceToCoordinate(tgtPrice);

    if (slCoord !== null && Math.abs(y - slCoord) < 20) {
      setDraggingLine('SL');
      return true;
    } else if (tgtCoord !== null && Math.abs(y - tgtCoord) < 20) {
      setDraggingLine('TGT');
      return true;
    }

    return false;
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!draggingLine || !seriesRef.current || !chartContainerRef.current) return;

    const rect = chartContainerRef.current.getBoundingClientRect();
    const y = e.clientY - rect.top;
    const price = seriesRef.current.coordinateToPrice(y);
    if (price === null) return;

    // Handle Planned Order Dragging
    if (draggingLine.toString().startsWith('PLAN_') && plannedOrder) {
      const key = draggingLine.toString().replace('PLAN_', '').toLowerCase() as keyof PlannedOrder;
      setPlannedOrder({ ...plannedOrder, [key]: price });
      return;
    }

    // Update visual line immediately for smoothness
    // In planned mode, indices are 0 (Entry), 1 (SL), 2 (Target)
    // For active positions, we need to skip the planned lines if they exist
    const activeOffset = plannedOrder ? 3 : 0;
    const finalIndex = draggingLine === 'SL' ? activeOffset : activeOffset + 1;

    if (priceLinesRef.current[finalIndex]) {
      priceLinesRef.current[finalIndex].applyOptions({ price });
    }
  };

  const handleMouseUp = async (e: React.MouseEvent) => {
    if (!draggingLine || !seriesRef.current || !chartContainerRef.current) {
        setDraggingLine(null);
        return;
    }

    const rect = chartContainerRef.current.getBoundingClientRect();
    const y = e.clientY - rect.top;
    const price = seriesRef.current.coordinateToPrice(y);
    
    if (price !== null) {
        // Send to backend
        const pos = positions.find(p => p.symbol === symbol);
        if (pos) {
            console.log(`Modifying ${draggingLine} for ${symbol} to ${price.toFixed(2)}`);
            // Note: In real production, we'd find the specific order_id for the SL/Target
            // For now, we mock the success and the store will update via websocket
            try {
                await fetch('http://localhost:8000/order/modify', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        symbol,
                        order_id: draggingLine === 'SL' ? 'MOCK_SL_ID' : 'MOCK_TGT_ID',
                        trigger_price: draggingLine === 'SL' ? price : undefined,
                        price: draggingLine === 'TGT' ? price : undefined,
                        type: draggingLine === 'SL' ? 'SL-M' : 'LIMIT'
                    })
                });
            } catch (err) {
                console.error("Modify API Error:", err);
            }
        }
    }
    
    setDraggingLine(null);
  };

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

        if (plannedOrder && seriesRef.current) {
          const entryLine = seriesRef.current.createPriceLine({
            price: plannedOrder.entry,
            color: '#F0A500',
            lineWidth: 2,
            lineStyle: 0,
            axisLabelVisible: true,
            title: 'PLAN ENTRY',
          });
          const slLine = seriesRef.current.createPriceLine({
            price: plannedOrder.sl,
            color: '#FF3D3D',
            lineWidth: 1,
            lineStyle: 2,
            axisLabelVisible: true,
            title: 'PLAN SL',
          });
          const tgtLine = seriesRef.current.createPriceLine({
            price: plannedOrder.target,
            color: '#00C805',
            lineWidth: 1,
            lineStyle: 2,
            axisLabelVisible: true,
            title: 'PLAN TARGET',
          });
          priceLinesRef.current.push(entryLine, slLine, tgtLine);
        }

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

  // Apply Chart Options (Grid, Labels, etc.)
  useEffect(() => {
    if (!chartRef.current) return;
    chartRef.current.applyOptions({
      grid: {
        vertLines: { visible: showVertGrid },
        horzLines: { visible: showHorzGrid },
      },
      rightPriceScale: {
        visible: showPriceLabels,
      }
    });
  }, [showVertGrid, showHorzGrid, showPriceLabels]);

  return (
    <div className={clsx(
      "flex flex-col h-full w-full border border-border-dark bg-surface-bg relative overflow-hidden group",
      showSettings && "z-[60]"
    )}>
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
            <span
              className="text-[9px] text-accent-amber font-bold border border-accent-amber/30 px-1 rounded whitespace-nowrap"
              title="Daily candles from NSE Bhavcopy (end of day, not adjusted for splits/bonuses). Today's bar from NSE's delayed live quote. Not for trading decisions."
            >NSE · DELAYED</span>
          </div>
          <div className="w-px h-4 bg-border-dark"></div>
          <div className="flex space-x-0.5">
            {['1m','5m','15m','30m','1H','1D'].map(tf => {
              const available = tf === '1D';
              return (
                <button key={tf} onClick={() => available && setTimeframe(tf)}
                  disabled={!available}
                  title={available ? 'Daily candles (NSE)' : INTRADAY_UNAVAILABLE}
                  className={clsx("w-7 py-1 text-[9px] rounded transition-colors font-bold uppercase",
                    !available ? "text-text-muted/40 cursor-not-allowed" :
                    timeframe === tf ? "text-accent-amber bg-primary-bg" : "text-text-muted hover:bg-primary-bg"
                  )}
                >{tf}</button>
              );
            })}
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
          <button 
            onClick={() => setShowSettings(!showSettings)} 
            className={clsx("hover:text-white transition-colors", showSettings && "text-accent-amber")}
          ><Settings size={12} /></button>
          <button 
            onClick={() => setMaximizedIndex(maximizedIndex === index ? null : index)} 
            className={clsx("hover:text-white transition-colors", maximizedIndex === index && "text-accent-amber")}
          ><Maximize2 size={12} /></button>
        </div>
      </div>

      {showSettings && (
        <div 
          onClick={(e) => e.stopPropagation()}
          onMouseDown={(e) => e.stopPropagation()}
          className="absolute top-11 right-3 z-[100] w-56 bg-elevated-bg border border-border-dark rounded-md shadow-[0_10px_40px_rgba(0,0,0,0.5)] p-4 flex flex-col space-y-4 animate-in fade-in slide-in-from-top-2 duration-200"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Settings size={14} className="text-accent-amber" />
              <span className="text-[11px] font-bold text-text-primary uppercase tracking-wider">Chart Configuration</span>
            </div>
            <button onClick={() => setShowSettings(false)} className="text-text-muted hover:text-white transition-colors">✕</button>
          </div>
          
          <div className="space-y-3">
            <div className="flex items-center justify-between group">
              <span className="text-[10px] text-text-secondary uppercase font-bold group-hover:text-text-primary transition-colors">Vertical Grid</span>
              <button 
                onClick={() => setShowVertGrid(!showVertGrid)}
                className={clsx(
                  "w-8 h-4 border rounded-full relative transition-all",
                  showVertGrid ? "bg-accent-amber/20 border-accent-amber/40" : "bg-primary-bg border-border-dark"
                )}
              >
                <div className={clsx(
                  "absolute top-1 w-2 h-2 rounded-full transition-all duration-200",
                  showVertGrid ? "right-1 bg-accent-amber shadow-[0_0_8px_rgba(240,165,0,0.6)]" : "left-1 bg-text-muted"
                )}></div>
              </button>
            </div>
            <div className="flex items-center justify-between group">
              <span className="text-[10px] text-text-secondary uppercase font-bold group-hover:text-text-primary transition-colors">Horizontal Grid</span>
              <button 
                onClick={() => setShowHorzGrid(!showHorzGrid)}
                className={clsx(
                  "w-8 h-4 border rounded-full relative transition-all",
                  showHorzGrid ? "bg-accent-amber/20 border-accent-amber/40" : "bg-primary-bg border-border-dark"
                )}
              >
                <div className={clsx(
                  "absolute top-1 w-2 h-2 rounded-full transition-all duration-200",
                  showHorzGrid ? "right-1 bg-accent-amber shadow-[0_0_8px_rgba(240,165,0,0.6)]" : "left-1 bg-text-muted"
                )}></div>
              </button>
            </div>
            <div className="flex items-center justify-between group">
              <span className="text-[10px] text-text-secondary uppercase font-bold group-hover:text-text-primary transition-colors">Price Labels</span>
              <button 
                onClick={() => setShowPriceLabels(!showPriceLabels)}
                className={clsx(
                  "w-8 h-4 border rounded-full relative transition-all",
                  showPriceLabels ? "bg-accent-amber/20 border-accent-amber/40" : "bg-primary-bg border-border-dark"
                )}
              >
                <div className={clsx(
                  "absolute top-1 w-2 h-2 rounded-full transition-all duration-200",
                  showPriceLabels ? "right-1 bg-accent-amber shadow-[0_0_8px_rgba(240,165,0,0.6)]" : "left-1 bg-text-muted"
                )}></div>
              </button>
            </div>
          </div>

          <div className="pt-3 border-t border-border-dark flex space-x-2">
            <button className="flex-1 text-[9px] bg-primary-bg hover:bg-border-dark py-2 rounded text-text-muted font-bold transition-colors">DEFAULT</button>
            <button onClick={() => setShowSettings(false)} className="flex-1 text-[9px] bg-accent-amber hover:bg-amber-500 text-black font-bold py-2 rounded shadow-lg transition-all">APPLY</button>
          </div>
        </div>
      )}

      <div className="flex-1 flex overflow-hidden relative">
        <div className="w-8 border-r border-border-dark bg-elevated-bg flex flex-col items-center py-4 space-y-4 text-text-muted shrink-0 opacity-40 group-hover:opacity-100 transition-opacity">
          <button onClick={() => setSelectedTool('CROSS')} className={clsx("p-1.5 rounded", selectedTool === 'CROSS' && "text-accent-amber")}><Crosshair size={14} /></button>
          <button onClick={() => setSelectedTool('LINE')} className={clsx("p-1.5 rounded", selectedTool === 'LINE' && "text-accent-amber")}><TrendingUp size={14} /></button>
          <button 
            onClick={() => {
              // Instant drop at the last price; with no price data there is nothing to plan against.
              const lastPrice = lastBar?.close;
              if (lastPrice != null) {
                setPlannedOrder({
                  entry: lastPrice,
                  sl: lastPrice * 0.995,
                  target: lastPrice * 1.01
                });
                setSelectedTool('CROSS'); // Allow immediate dragging
              } else {
                setSelectedTool('ORDER');
              }
            }} 
            className={clsx("p-1.5 rounded transition-all", selectedTool === 'ORDER' ? "text-accent-amber bg-accent-amber/10" : "hover:text-white")}
            title="Visual Order Planner (Instant Drop)"
          ><Target size={14} /></button>
        </div>
        <div 
          className={clsx(
            "flex-1 relative", 
            draggingLine ? "cursor-ns-resize" : "cursor-crosshair"
          )}
          ref={chartContainerRef}
          onMouseDown={(e) => {
            // Priority 1: Check for line dragging
            const foundLine = handleMouseDown(e);
            
            // Priority 2: If no line found and tool is ORDER, place new bracket
            if (!foundLine && selectedTool === 'ORDER' && chartRef.current && seriesRef.current) {
              const rect = chartContainerRef.current?.getBoundingClientRect();
              if (rect) {
                const y = e.clientY - rect.top;
                const price = seriesRef.current.coordinateToPrice(y);
                if (price) {
                  setPlannedOrder({
                    entry: price,
                    sl: price * 0.995,
                    target: price * 1.01
                  });
                  setSelectedTool('CROSS');
                }
              }
            }
          }}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={() => setDraggingLine(null)}
        >
          {plannedOrder && (
            <div className="absolute top-4 right-4 z-20 flex flex-col space-y-2 animate-in fade-in zoom-in duration-200">
               <button 
                onClick={async () => {
                  // Long if the stop is below entry, short if above. Prices from the chart are rounded to paise.
                  const r2 = (v: number) => Math.round(v * 100) / 100;
                  const result = await placeOrder({
                    symbol,
                    side: plannedOrder.sl < plannedOrder.entry ? 'BUY' : 'SELL',
                    qty: orderQty,
                    type: 'LIMIT',
                    product: 'MIS',
                    price: r2(plannedOrder.entry),
                    sl: r2(plannedOrder.sl),
                    target: r2(plannedOrder.target),
                  });
                  if (result.ok) {
                    alert(`Order placed: ${result.orderId}`);
                    setPlannedOrder(null);
                  } else if (!result.cancelled) {
                    alert(`Order not sent: ${result.message}`);
                  }
                }}
                title={`${plannedOrder.sl < plannedOrder.entry ? 'BUY' : 'SELL'} ${orderQty} ${symbol} @ ${fmtPrice(plannedOrder.entry)} (qty from the order ticket)`}
                className="bg-accent-amber text-black font-bold text-[10px] px-4 py-2 rounded shadow-lg hover:bg-amber-500 transition-all flex items-center space-x-2"
               >
                 <ArrowUpCircle size={14} />
                 <span>{plannedOrder.sl < plannedOrder.entry ? 'BUY' : 'SELL'} {orderQty} · EXECUTE</span>
               </button>
               <button 
                onClick={() => setPlannedOrder(null)}
                className="bg-primary-bg/80 text-text-muted hover:text-white text-[9px] py-1 rounded border border-border-dark transition-all"
               >CANCEL PLAN</button>
            </div>
          )}
          {lastBar && !chartMessage && (
            <div className="absolute top-2 left-2 z-10 pointer-events-none bg-primary-bg/60 p-1.5 rounded border border-border-dark/50">
              <div className="text-[9px] font-number text-text-primary flex space-x-2">
                <span className="text-text-muted">{lastBar.time}{todayBar ? ' (live)' : ''}</span>
                <span>O:<span className="text-text-secondary">{fmtPrice(lastBar.open)}</span></span>
                <span>H:<span className="text-gain-green">{fmtPrice(lastBar.high)}</span></span>
                <span>L:<span className="text-loss-red">{fmtPrice(lastBar.low)}</span></span>
                <span>C:<span className={lastBar.close >= lastBar.open ? 'text-gain-green' : 'text-loss-red'}>{fmtPrice(lastBar.close)}</span></span>
              </div>
            </div>
          )}
          {chartMessage && (
            <div className="absolute inset-0 z-10 flex items-center justify-center p-6 pointer-events-none">
              <span className="text-[11px] text-text-muted text-center max-w-xs">{chartMessage}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MainChart;
