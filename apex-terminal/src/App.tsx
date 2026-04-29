import React from 'react';
import TopBar from './components/TopBar';
import GlobalMarkets from './components/GlobalMarkets';
import Watchlist from './components/Watchlist';
import MainChart from './components/MainChart';
import RightPanel from './components/RightPanel';
import BottomTabs from './components/BottomTabs';
import MarketScanner from './components/MarketScanner';
import { useWebSocket } from './hooks/useWebSocket';

function App() {
  useWebSocket(); // Initialize backend connection
  const [isScannerOpen, setIsScannerOpen] = React.useState(false);
  return (
    <div className="h-screen w-screen flex flex-col bg-primary-bg text-text-primary overflow-hidden">
      {/* Priority 1: Top Bar & Global Markets */}
      <TopBar onOpenScanner={() => setIsScannerOpen(true)} />
      <GlobalMarkets />

      {/* Main Workspace Area */}
      <div className="flex-1 flex overflow-hidden">
        
        {/* Priority 2: Left Sidebar - Watchlist */}
        <div className="w-[300px] h-full border-r border-border-dark flex-shrink-0 bg-surface-bg flex flex-col">
          <Watchlist />
        </div>

        {/* Center Section: Chart & Bottom Management */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">
          <div className="flex-1 relative p-0.5 min-h-0">
            <MainChart />
          </div>
          
          {/* Priority 6: Bottom Management Tabs */}
          <div className="h-[300px] shrink-0">
            <BottomTabs />
          </div>
        </div>

        {/* Priority 5: Right Sidebar - Order Book & Tape & Order Entry */}
        <RightPanel />
      </div>

      {isScannerOpen && <MarketScanner onClose={() => setIsScannerOpen(false)} />}
    </div>
  );
}

export default App;
