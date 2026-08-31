import React, { useState, useEffect } from 'react';
import { Search, Info, Settings2 } from 'lucide-react';
import clsx from 'clsx';

import { useTerminalStore } from '../store/useTerminalStore';

const TradePanel = () => {
  const { focusedIndex, selectedSymbols, marketUpdate } = useTerminalStore();
  const currentSymbol = selectedSymbols[focusedIndex] || 'RELIANCE';

  const [orderType, setOrderType] = useState('MARKET');
  const [productType, setProductType] = useState('MIS');
  const [qty, setQty] = useState('100');
  const [price, setPrice] = useState('2945.20');
  const [sl, setSl] = useState('2930.00');

  // Update price when symbol changes or real-time tick comes
  useEffect(() => {
    if (marketUpdate && marketUpdate.symbol === currentSymbol) {
      if (orderType === 'MARKET') {
        setPrice(marketUpdate.price.toFixed(2));
      }
    }
  }, [marketUpdate, currentSymbol, orderType]);

  const riskAmount = (parseFloat(price) - parseFloat(sl)) * parseInt(qty || '0');

  const handleTrade = async (side: 'BUY' | 'SELL') => {
    try {
      const response = await fetch('http://localhost:8000/order/place', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          symbol: currentSymbol,
          side,
          qty,
          type: orderType,
          price: orderType === 'MARKET' ? null : price,
          sl
        })
      });
      const result = await response.json();
      if (result.status === 'success') {
        alert(`Order Placed: ${result.order_id}`);
      } else {
        alert(`Order Failed: ${result.message}`);
      }
    } catch (e) {
      alert('Failed to connect to backend execution server');
    }
  };

  return (
    <div className="w-full h-full bg-surface-bg flex flex-col shrink-0">
      
      {/* Header */}
      <div className="h-10 border-b border-border-dark flex items-center justify-between px-3 bg-elevated-bg shrink-0">
        <h2 className="font-bold text-sm text-text-primary tracking-wide">ORDER TICKET</h2>
        <Settings2 size={14} className="text-text-muted hover:text-white cursor-pointer" />
      </div>

      <div className="p-3 flex-1 overflow-y-auto flex flex-col space-y-4">
        
        {/* Symbol & Exchange */}
        <div className="space-y-2">
          <div className="flex space-x-2">
            <select className="bg-primary-bg border border-border-dark text-text-primary text-xs rounded p-1.5 focus:border-accent-amber outline-none">
              <option>NSE</option>
              <option>NSE-FO</option>
              <option>BSE</option>
              <option>NYSE</option>
              <option>CRYPTO</option>
            </select>
            <div className="relative flex-1">
              <Search size={12} className="absolute left-2 top-2 text-text-muted" />
              <input 
                type="text" 
                value={currentSymbol}
                readOnly
                className="w-full bg-primary-bg border border-border-dark text-text-primary text-xs rounded py-1.5 pl-7 pr-2 focus:border-accent-amber outline-none font-bold uppercase"
              />
            </div>
          </div>
        </div>

        {/* Product Type Toggle */}
        <div className="flex bg-primary-bg p-1 rounded border border-border-dark">
          {['MIS', 'CNC', 'NRML'].map(type => (
            <button 
              key={type}
              onClick={() => setProductType(type)}
              className={clsx(
                "flex-1 py-1 text-[11px] rounded font-bold transition-colors",
                productType === type ? "bg-surface-bg text-white shadow-sm border border-border-dark" : "text-text-muted hover:text-text-primary"
              )}
            >
              {type}
            </button>
          ))}
        </div>

        {/* Order Type Tabs */}
        <div className="grid grid-cols-4 gap-1">
          {['MARKET', 'LIMIT', 'SL', 'BRACKET'].map(type => (
            <button 
              key={type}
              onClick={() => setOrderType(type)}
              className={clsx(
                "py-1.5 text-[10px] uppercase font-bold rounded border transition-colors",
                orderType === type ? "bg-accent-amber/20 border-accent-amber text-accent-amber" : "bg-primary-bg border-border-dark text-text-muted hover:border-text-muted"
              )}
            >
              {type}
            </button>
          ))}
        </div>

        {/* Inputs */}
        <div className="space-y-3 pt-2">
          
          <div className="flex items-center justify-between">
            <label className="text-xs text-text-muted">Quantity</label>
            <input 
              type="number" 
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              className="bg-primary-bg border border-border-dark text-text-primary text-sm rounded px-2 py-1.5 w-24 text-right focus:border-accent-amber outline-none font-number"
            />
          </div>

          <div className="flex items-center justify-between">
            <label className="text-xs text-text-muted">Price</label>
            <input 
              type="number" 
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              disabled={orderType === 'MARKET'}
              className="bg-primary-bg border border-border-dark text-text-primary text-sm rounded px-2 py-1.5 w-24 text-right focus:border-accent-amber outline-none font-number disabled:opacity-50"
            />
          </div>

          <div className="flex items-center justify-between">
            <label className="text-xs text-text-muted">Stop Loss</label>
            <input 
              type="number" 
              value={sl}
              onChange={(e) => setSl(e.target.value)}
              className="bg-primary-bg border border-border-dark text-text-primary text-sm rounded px-2 py-1.5 w-24 text-right focus:border-accent-amber outline-none font-number"
            />
          </div>

        </div>

        {/* Risk Calculation */}
        <div className="bg-primary-bg border border-border-dark rounded p-2 flex items-start space-x-2 mt-2">
          <Info size={14} className="text-info-blue mt-0.5 shrink-0" />
          <div className="text-[10px] text-text-muted">
            <div className="flex justify-between mb-1">
              <span>Estimated Margin:</span>
              <span className="font-number text-text-primary">₹58,904</span>
            </div>
            <div className="flex justify-between">
              <span>Risk (Price - SL):</span>
              <span className="font-number text-loss-red">₹{riskAmount.toFixed(2)}</span>
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex space-x-2 pt-2 mt-auto">
          <button 
            onClick={() => handleTrade('BUY')}
            className="flex-1 bg-gain-green hover:bg-green-600 text-white font-bold py-3 rounded text-sm uppercase tracking-wider transition-colors shadow-[0_0_15px_rgba(0,200,83,0.2)]"
          >
            BUY (B)
          </button>
          <button 
            onClick={() => handleTrade('SELL')}
            className="flex-1 bg-loss-red hover:bg-red-600 text-white font-bold py-3 rounded text-sm uppercase tracking-wider transition-colors shadow-[0_0_15px_rgba(255,61,61,0.2)]"
          >
            SELL (S)
          </button>
        </div>

      </div>
    </div>
  );
};

export default TradePanel;
