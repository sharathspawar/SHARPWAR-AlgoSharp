import { create } from 'zustand';

interface Position {
  symbol: string;
  direction: 'BUY' | 'SELL';
  entry: number;
  qty: number;
  ltp: number;
  pnl: number;
}

interface Holding {
  symbol: string;
  qty: number;
  avg_price: number;
  ltp: number;
  pnl: number;
  pnl_pct: number;
}

interface TradeEvent {
  time: string;
  symbol: string;
  action: string;
  price: number;
  pnl: number;
}

interface TerminalState {
  // Connection
  isConnected: boolean;
  heartbeat: number;
  
  // Account
  equity: number;
  dailyPnl: number;
  marginUsed: number;
  
  // Data
  positions: Position[];
  holdings: Holding[];
  tradeLog: TradeEvent[];
  logs: string[];
  activeWorkspace: 'NSE' | 'FOREX' | 'MACRO' | 'ANALYTICS' | 'ALPHA';
  layoutMode: 'SINGLE' | 'DUAL' | 'QUAD';
  marketUpdate: { symbol: string, price: number, time: number } | null;
  socket: WebSocket | null;
  selectedSymbols: string[];
  focusedIndex: number;
  maximizedIndex: number | null;
  orderQty: number; // shared by the order ticket and the chart's order planner
  
  // Actions
  setConnection: (status: boolean) => void;
  setSocket: (socket: WebSocket | null) => void;
  setActiveWorkspace: (ws: 'NSE' | 'FOREX' | 'MACRO' | 'ANALYTICS' | 'ALPHA') => void;
  setLayoutMode: (mode: 'SINGLE' | 'DUAL' | 'QUAD') => void;
  setMarketUpdate: (update: { symbol: string, price: number, time: number }) => void;
  setSelectedSymbols: (symbols: string[]) => void;
  updateSymbolAtIndex: (index: number, symbol: string) => void;
  setFocusedIndex: (index: number) => void;
  setMaximizedIndex: (index: number | null) => void;
  setOrderQty: (qty: number) => void;
  updateMarketData: (data: any) => void;
  updatePortfolio: (data: any) => void;
  addLog: (log: string) => void;
  addTradeEvent: (event: any) => void;
  setHoldings: (holdings: Holding[]) => void;
}

export const useTerminalStore = create<TerminalState>((set) => ({
  isConnected: false,
  heartbeat: 0,
  equity: 9986.30,
  dailyPnl: 0,
  marginUsed: 0,
  positions: [],
  holdings: [],
  tradeLog: [],
  logs: [],
  activeWorkspace: 'NSE',
  layoutMode: 'QUAD',
  marketUpdate: null,
  socket: null,
  selectedSymbols: ['RELIANCE', 'NIFTY 50', 'HDFCBANK', 'INFY'],
  focusedIndex: 0,
  maximizedIndex: null,
  orderQty: 1,

  setConnection: (status) => set({ isConnected: status }),
  setSocket: (socket) => set({ socket }),
  setActiveWorkspace: (activeWorkspace) => set({ activeWorkspace }),
  setLayoutMode: (layoutMode) => set({ layoutMode }),
  setMarketUpdate: (marketUpdate) => set({ marketUpdate }),
  setSelectedSymbols: (selectedSymbols) => set({ selectedSymbols }),
  updateSymbolAtIndex: (index, symbol) => set((state) => {
    const newSymbols = [...state.selectedSymbols];
    newSymbols[index] = symbol;
    return { selectedSymbols: newSymbols };
  }),
  setFocusedIndex: (focusedIndex) => set({ focusedIndex }),
  setMaximizedIndex: (maximizedIndex) => set({ maximizedIndex }),
  setOrderQty: (orderQty) => set({ orderQty }),
  
  updateMarketData: () => set({ heartbeat: Date.now() }),

  updatePortfolio: (data) => set((state) => ({
    equity: data.equity !== undefined ? data.equity : (data.capital !== undefined ? data.capital + (data.daily_pnl || 0) : state.equity),
    dailyPnl: data.daily_pnl !== undefined ? data.daily_pnl : state.dailyPnl,
    positions: data.positions ? data.positions : (data.open_positions ? Object.entries(data.open_positions).map(([symbol, pos]: [string, any]) => ({
      symbol,
      direction: pos.direction,
      entry: pos.entry,
      qty: pos.qty,
      ltp: pos.ltp || pos.entry,
      pnl: pos.pnl || 0
    })) : state.positions),
    holdings: data.holdings || state.holdings
  })),

  addLog: (log) => set((state) => ({
    logs: [log, ...state.logs].slice(0, 100)
  })),

  addTradeEvent: (event) => set((state) => ({
    tradeLog: [{
      time: new Date().toLocaleTimeString(),
      symbol: event.symbol,
      action: event.action,
      price: event.price,
      pnl: event.pnl || 0
    }, ...state.tradeLog].slice(0, 50)
  })),

  setHoldings: (holdings) => set({ holdings }),
}));
