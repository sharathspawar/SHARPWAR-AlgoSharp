import React, { useState } from 'react';
import OrderBook from './OrderBook';
import TimeAndSales from './TimeAndSales';
import OptionsChain from './OptionsChain';
import AICopilot from './AICopilot';
import TradePanel from './TradePanel';
import clsx from 'clsx';

const RightPanel = () => {
  const [activeTab, setActiveTab] = useState('BOOK');

  return (
    <div className="w-[320px] h-full border-l border-border-dark bg-surface-bg flex flex-col shrink-0">
      {/* Tabbed Info Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="h-9 border-b border-border-dark flex bg-elevated-bg shrink-0">
          {['BOOK', 'TAPE', 'OPTIONS', 'AI'].map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={clsx(
                "flex-1 text-[10px] uppercase font-bold transition-colors border-r border-border-dark",
                activeTab === tab ? "bg-primary-bg text-accent-amber" : "text-text-muted hover:text-text-primary"
              )}
            >
              {tab === 'BOOK' ? 'Book' : tab === 'TAPE' ? 'Tape' : tab === 'OPTIONS' ? 'Options' : 'AI'}
            </button>
          ))}
        </div>
        
        <div className="flex-1 overflow-hidden">
          {activeTab === 'BOOK' && <OrderBook />}
          {activeTab === 'TAPE' && <TimeAndSales />}
          {activeTab === 'OPTIONS' && <OptionsChain />}
          {activeTab === 'AI' && <AICopilot />}
        </div>
      </div>

      {/* Manual Order Entry (Always visible/Docked at bottom) */}
      <div className="border-t border-border-dark h-[450px]">
        <TradePanel />
      </div>
    </div>
  );
};

export default RightPanel;
