import React from 'react';
import clsx from 'clsx';
import { Sparkles } from 'lucide-react';
import TopBar from './components/TopBar';
import GlobalMarkets from './components/GlobalMarkets';
import Watchlist from './components/Watchlist';
import MainChart from './components/MainChart';
import RightPanel from './components/RightPanel';
import BottomTabs from './components/BottomTabs';
import MarketScanner from './components/MarketScanner';
import { useWebSocket } from './hooks/useWebSocket';
import { useTerminalStore } from './store/useTerminalStore';
import MacroView from './components/MacroView';
import MarketIntelligence from './components/MarketIntelligence';
import AICopilot from './components/AICopilot';
import MFExplorer from './components/MFExplorer';

function App() {
  useWebSocket(); // Initialize backend connection
  const { activeWorkspace, layoutMode, selectedSymbols, focusedIndex, setFocusedIndex, maximizedIndex } = useTerminalStore();
  const [isScannerOpen, setIsScannerOpen] = React.useState(false);

  const renderNSEWorkspace = () => {
    const renderChart = (index: number) => (
      <div 
        key={index}
        onClick={() => setFocusedIndex(index)}
        className={clsx(
          "relative flex-1 flex flex-col min-w-0 transition-all duration-200",
          focusedIndex === index ? "ring-1 ring-accent-amber/50 z-10 shadow-[0_0_20px_rgba(240,165,0,0.05)]" : "opacity-90 grayscale-[0.2]"
        )}
      >
        {focusedIndex === index && (
          <div className="absolute top-0 left-0 w-1 h-full bg-accent-amber z-20" />
        )}
        <MainChart symbol={selectedSymbols[index] || 'RELIANCE'} index={index} />
      </div>
    );

    if (maximizedIndex !== null) {
      return (
        <div className="flex-1 p-0.5 flex flex-col">
          {renderChart(maximizedIndex)}
        </div>
      );
    }

    if (layoutMode === 'SINGLE') {
      return (
        <div className="flex-1 p-0.5 flex flex-col">
          {renderChart(0)}
        </div>
      );
    }
    if (layoutMode === 'DUAL') {
      return (
        <div className="flex-1 grid grid-cols-2 gap-0.5 p-0.5">
          {renderChart(0)}
          {renderChart(1)}
        </div>
      );
    }
    return (
      <div className="flex-1 grid grid-cols-2 grid-rows-2 gap-0.5 p-0.5 bg-border-dark/30">
        {renderChart(0)}
        {renderChart(1)}
        {renderChart(2)}
        {renderChart(3)}
      </div>
    );
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-primary-bg text-text-primary overflow-hidden">
      {/* Priority 1: Top Bar & Global Markets */}
      <TopBar onOpenScanner={() => setIsScannerOpen(true)} />
      <GlobalMarkets />

      {/* Main Workspace Area */}
      <div className="flex-1 flex overflow-hidden">
        {activeWorkspace === 'NSE' && (
          <div className="flex-1 flex overflow-hidden">
            <div className="w-[280px] h-full border-r border-border-dark flex-shrink-0 bg-surface-bg flex flex-col">
              <Watchlist />
            </div>
            <div className="flex-1 flex flex-col overflow-hidden min-w-0">
              {renderNSEWorkspace()}
              <div className="h-[240px] shrink-0">
                <BottomTabs />
              </div>
            </div>
            <RightPanel />
          </div>
        )}

        {activeWorkspace === 'FOREX' && (
          <div className="flex-1 flex overflow-hidden">
             {/* Forex Specific View */}
             <div className="w-[280px] h-full border-r border-border-dark flex-shrink-0 bg-surface-bg">
                <div className="p-3 border-b border-border-dark font-bold text-xs uppercase text-text-muted">FX Majors</div>
                {/* Mock FX Watchlist */}
                <div className="p-3 space-y-2">
                  {['EURUSD', 'USDJPY', 'GBPUSD', 'USDINR'].map(fx => (
                    <div key={fx} className="flex justify-between items-center p-2 bg-elevated-bg rounded border border-border-dark">
                      <span className="text-xs font-bold">{fx}</span>
                      <span className="text-xs font-number text-gain-green">1.0845</span>
                    </div>
                  ))}
                </div>
             </div>
             <div className="flex-1 grid grid-cols-2 gap-0.5 p-0.5 bg-border-dark/30">
                <MainChart symbol="EURUSD" index={100} />
                <MainChart symbol="USDINR" index={101} />
             </div>
             <RightPanel />
          </div>
        )}

        {activeWorkspace === 'MACRO' && (
          <div className="flex-1 flex overflow-hidden">
             <MacroView />
          </div>
        )}

        {activeWorkspace === 'ANALYTICS' && (
          <div className="flex-1 flex overflow-hidden">
             <div className="w-[300px] border-r border-border-dark bg-surface-bg">
               <MarketIntelligence />
             </div>
             <div className="flex-1 bg-primary-bg p-6 overflow-auto">
                <h2 className="text-xl font-bold mb-6 text-accent-amber">STRATEGY PERFORMANCE ANALYTICS</h2>
                <div className="grid grid-cols-3 gap-6 mb-8">
                  <div className="bg-elevated-bg p-4 rounded-lg border border-border-dark">
                    <div className="text-xs text-text-muted uppercase mb-1">Sharpe Ratio</div>
                    <div className="text-2xl font-bold text-gain-green">2.84</div>
                  </div>
                  <div className="bg-elevated-bg p-4 rounded-lg border border-border-dark">
                    <div className="text-xs text-text-muted uppercase mb-1">Win Rate</div>
                    <div className="text-2xl font-bold text-text-primary">68.5%</div>
                  </div>
                  <div className="bg-elevated-bg p-4 rounded-lg border border-border-dark">
                    <div className="text-xs text-text-muted uppercase mb-1">Max Drawdown</div>
                    <div className="text-2xl font-bold text-loss-red">-4.2%</div>
                  </div>
                </div>
                {/* AICopilot integrated here */}
                <div className="h-[500px] border border-border-dark rounded-lg overflow-hidden bg-surface-bg">
                  <AICopilot />
                </div>
             </div>
          </div>
        )}

        {activeWorkspace === 'ALPHA' && (
          <div className="flex-1 flex overflow-hidden">
            <div className="w-[350px] h-full border-r border-border-dark flex-shrink-0">
              <MFExplorer />
            </div>
            <div className="flex-1 bg-primary-bg p-6 overflow-auto">
              <div className="max-w-4xl mx-auto">
                <h2 className="text-2xl font-bold mb-2 text-white tracking-tight flex items-center">
                  <Sparkles size={24} className="text-accent-amber mr-3" />
                  ALPHA CLONING ENGINE
                </h2>
                <p className="text-text-muted mb-8 text-sm leading-relaxed">
                  Analyze the highest conviction bets of top-tier fund managers and billionaire investors. 
                  Our cloning engine deconstructs institutional filings into actionable trade setups.
                </p>

                <div className="grid grid-cols-2 gap-6">
                  <div className="bg-elevated-bg border border-border-dark rounded-xl p-5">
                    <h3 className="text-sm font-bold text-accent-amber uppercase mb-4">Sentiment Divergence</h3>
                    <div className="space-y-4">
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-text-secondary">Institutional Buy-in (Last 30d)</span>
                        <span className="text-gain-green font-bold">+₹4,200 Cr</span>
                      </div>
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-text-secondary">Retail Sentiment</span>
                        <span className="text-loss-red font-bold">Bearish</span>
                      </div>
                      <div className="w-full h-1.5 bg-primary-bg rounded-full overflow-hidden">
                        <div className="h-full bg-gain-green w-3/4"></div>
                      </div>
                      <p className="text-[10px] text-text-muted italic">Bullish divergence detected: Big money is accumulating while retail exits.</p>
                    </div>
                  </div>

                  <div className="bg-elevated-bg border border-border-dark rounded-xl p-5">
                    <h3 className="text-sm font-bold text-accent-amber uppercase mb-4">Conviction Hot-map</h3>
                    <div className="flex flex-wrap gap-2">
                       {['RELIANCE', 'HDFCBANK', 'TITAN', 'ZOMATO', 'TATA_MOTORS'].map(s => (
                         <div key={s} className="bg-primary-bg px-2 py-1 rounded border border-accent-amber/30 text-[10px] font-bold">
                           {s} <span className="text-accent-amber ml-1">98%</span>
                         </div>
                       ))}
                    </div>
                    <p className="text-[10px] text-text-muted mt-4 italic">Stocks present in 5+ top-performing fund portfolios.</p>
                  </div>
                </div>

                <div className="mt-8 bg-surface-bg border border-accent-amber/20 rounded-xl p-8 text-center">
                   <h3 className="text-lg font-bold text-white mb-2">Automated Clone Execution</h3>
                   <p className="text-xs text-text-muted mb-6">Connect your brokerage account to automatically shadow-trade these portfolios with custom risk management.</p>
                   <button className="bg-accent-amber text-black font-bold py-2 px-6 rounded-lg text-xs hover:shadow-[0_0_20px_rgba(240,165,0,0.3)] transition-all">
                     ENABLE ALPHA SHADOW (BETA)
                   </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {isScannerOpen && <MarketScanner onClose={() => setIsScannerOpen(false)} />}
    </div>
  );
}

export default App;
