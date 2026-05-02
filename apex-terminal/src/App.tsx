import React from 'react';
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

function App() {
  useWebSocket(); // Initialize backend connection
  const { activeWorkspace, layoutMode } = useTerminalStore();
  const [isScannerOpen, setIsScannerOpen] = React.useState(false);

  const renderNSEWorkspace = () => {
    if (layoutMode === 'SINGLE') {
      return (
        <div className="flex-1 p-0.5">
          <MainChart symbol="RELIANCE" />
        </div>
      );
    }
    if (layoutMode === 'DUAL') {
      return (
        <div className="flex-1 grid grid-cols-2 gap-0.5 p-0.5">
          <MainChart symbol="RELIANCE" />
          <MainChart symbol="NIFTY 50" />
        </div>
      );
    }
    return (
      <div className="flex-1 grid grid-cols-2 grid-rows-2 gap-0.5 p-0.5 bg-border-dark/30">
        <MainChart symbol="RELIANCE" />
        <MainChart symbol="NIFTY 50" />
        <MainChart symbol="HDFCBANK" />
        <MainChart symbol="INFY" />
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
                <MainChart symbol="EURUSD" />
                <MainChart symbol="USDINR" />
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
      </div>

      {isScannerOpen && <MarketScanner onClose={() => setIsScannerOpen(false)} />}
    </div>
  );
}

export default App;
