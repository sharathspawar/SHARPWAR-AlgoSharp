import { useState } from 'react';
import { Search, Info, Settings2 } from 'lucide-react';
import clsx from 'clsx';

import { useTerminalStore } from '../store/useTerminalStore';
import { fmtAsOf, fmtPrice, useNseQuote } from '../lib/nse';
import { placeOrder, validateOrder, type OrderRequest, type Side } from '../lib/orders';

type OrderType = OrderRequest['type'];

const num = (v: string) => (v.trim() === '' ? null : Number(v));

const TradePanel = () => {
  const { focusedIndex, selectedSymbols, marketUpdate, orderQty, setOrderQty, tradingHalted } = useTerminalStore();
  const currentSymbol = selectedSymbols[focusedIndex] || 'RELIANCE';

  const [orderType, setOrderType] = useState<OrderType>('MARKET');
  const [productType, setProductType] = useState('MIS');
  const [limitPrice, setLimitPrice] = useState('');
  const [sl, setSl] = useState('');
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [sending, setSending] = useState(false);

  // Prices and stops belong to one symbol: clear them when the focused symbol changes,
  // so a price typed for one stock is never sent for another.
  const [ticketSymbol, setTicketSymbol] = useState(currentSymbol);
  if (ticketSymbol !== currentSymbol) {
    setTicketSymbol(currentSymbol);
    setLimitPrice('');
    setSl('');
    setStatus(null);
  }

  // Reference price: a broker tick if one exists for this symbol, else NSE's delayed quote.
  const quote = useNseQuote(currentSymbol);
  const tick = marketUpdate && marketUpdate.symbol === currentSymbol ? marketUpdate.price : null;
  const refPrice = tick ?? quote.data?.ltp ?? null;
  const refLabel = tick != null
    ? 'live tick'
    : quote.data
      ? `NSE delayed${fmtAsOf(quote.data.as_of) ? ` · ${fmtAsOf(quote.data.as_of)}` : ''}`
      : quote.isPending ? 'loading…' : 'unavailable';

  const isMarket = orderType === 'MARKET';
  const price = isMarket ? refPrice : num(limitPrice);
  const slValue = num(sl);
  const orderValue = price != null ? price * orderQty : null;
  const risk = price != null && slValue != null ? Math.abs(price - slValue) * orderQty : null;

  const buildOrder = (side: Side): OrderRequest => ({
    symbol: currentSymbol,
    side,
    qty: orderQty,
    type: orderType,
    product: productType,
    price: isMarket ? null : price,
    sl: slValue,
  });
  // For a MARKET order the stop is checked against the reference price.
  const problemFor = (side: Side) => validateOrder({ ...buildOrder(side), price });

  const chooseOrderType = (type: OrderType) => {
    setOrderType(type);
    if (type !== 'MARKET' && limitPrice === '' && refPrice != null) setLimitPrice(refPrice.toFixed(2));
  };

  const handleTrade = async (side: Side) => {
    const problem = haltProblem ?? problemFor(side);
    if (problem) {
      setStatus({ ok: false, text: problem });
      return;
    }
    setSending(true);
    const result = await placeOrder(buildOrder(side));
    setSending(false);
    if (result.ok) setStatus({ ok: true, text: `Order placed: ${result.orderId}` });
    else if (!result.cancelled) setStatus({ ok: false, text: `Order failed: ${result.message}` });
  };

  const haltProblem = tradingHalted ? 'Trading halted by the kill switch. Resume from the top bar first.' : null;
  const buyProblem = haltProblem ?? problemFor('BUY');
  const sellProblem = haltProblem ?? problemFor('SELL');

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
            <span className="bg-primary-bg border border-border-dark text-text-primary text-xs rounded p-1.5 font-bold" title="Orders go to NSE cash only">NSE</span>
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
              onClick={() => chooseOrderType(type as OrderType)}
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
              min={1}
              step={1}
              value={Number.isFinite(orderQty) ? orderQty : ''}
              onChange={(e) => setOrderQty(Math.trunc(Number(e.target.value)))}
              className="bg-primary-bg border border-border-dark text-text-primary text-sm rounded px-2 py-1.5 w-24 text-right focus:border-accent-amber outline-none font-number"
            />
          </div>

          <div className="flex items-center justify-between">
            <label className="text-xs text-text-muted">Price</label>
            <input 
              type="number" 
              value={isMarket ? (refPrice != null ? refPrice.toFixed(2) : '') : limitPrice}
              placeholder={isMarket ? '—' : 'price'}
              onChange={(e) => setLimitPrice(e.target.value)}
              disabled={isMarket}
              title={isMarket ? 'Market order: shown price is only a reference' : undefined}
              className="bg-primary-bg border border-border-dark text-text-primary text-sm rounded px-2 py-1.5 w-24 text-right focus:border-accent-amber outline-none font-number disabled:opacity-50"
            />
          </div>

          <div className="text-[10px] text-text-muted text-right -mt-2">
            Ref {refPrice != null ? `₹${fmtPrice(refPrice)}` : '—'} · {refLabel}
          </div>

          <div className="flex items-center justify-between">
            <label className="text-xs text-text-muted">Stop Loss</label>
            <input 
              type="number" 
              value={sl}
              placeholder="optional"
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
              <span>Order value{isMarket ? ' (approx.)' : ''}:</span>
              <span className="font-number text-text-primary">{orderValue != null ? `₹${fmtPrice(orderValue)}` : '—'}</span>
            </div>
            <div className="flex justify-between">
              <span>Risk to stop:</span>
              <span className="font-number text-loss-red">{risk != null ? `₹${fmtPrice(risk)}` : '—'}</span>
            </div>
          </div>
        </div>

        {!status && buyProblem && sellProblem && (
          <div className="text-[11px] text-text-muted">{buyProblem}</div>
        )}
        {status && (
          <div role="status" className={clsx('text-[11px]', status.ok ? 'text-gain-green' : 'text-loss-red')}>{status.text}</div>
        )}

        {/* Action Buttons */}
        <div className="flex space-x-2 pt-2 mt-auto">
          <button 
            onClick={() => handleTrade('BUY')}
            disabled={sending || buyProblem != null}
            title={buyProblem ?? undefined}
            className="disabled:opacity-40 disabled:cursor-not-allowed flex-1 bg-gain-green hover:bg-green-600 text-white font-bold py-3 rounded text-sm uppercase tracking-wider transition-colors shadow-[0_0_15px_rgba(0,200,83,0.2)]"
          >
            BUY (B)
          </button>
          <button 
            onClick={() => handleTrade('SELL')}
            disabled={sending || sellProblem != null}
            title={sellProblem ?? undefined}
            className="disabled:opacity-40 disabled:cursor-not-allowed flex-1 bg-loss-red hover:bg-red-600 text-white font-bold py-3 rounded text-sm uppercase tracking-wider transition-colors shadow-[0_0_15px_rgba(255,61,61,0.2)]"
          >
            SELL (S)
          </button>
        </div>

      </div>
    </div>
  );
};

export default TradePanel;
