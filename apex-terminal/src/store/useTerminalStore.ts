import { create } from 'zustand';

interface Position {
  symbol: string;
  direction: 'BUY' | 'SELL';
  entry: number;
  qty: number;
  ltp: number;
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
  logs: string[];
  
  // Actions
  setConnection: (status: boolean) => void;
  updateMarketData: (data: any) => void;
  updatePortfolio: (data: any) => void;
  addLog: (log: string) => void;
}

export const useTerminalStore = create<TerminalState>((set) => ({
  isConnected: false,
  heartbeat: 0,
  equity: 10000,
  dailyPnl: 0,
  marginUsed: 0,
  positions: [],
  logs: [],

  setConnection: (status) => set({ isConnected: status }),
  
  updateMarketData: (data) => set((state) => ({
    heartbeat: Date.now(),
    // Logic to update prices in watchlist/positions would go here
  })),

  updatePortfolio: (data) => set({
    equity: data.capital + data.daily_pnl,
    dailyPnl: data.daily_pnl,
    positions: Object.entries(data.open_positions || {}).map(([symbol, pos]: [string, any]) => ({
      symbol,
      direction: pos.direction,
      entry: pos.entry,
      qty: pos.qty,
      ltp: pos.ltp || pos.entry, // Default to entry if no LTP yet
      pnl: pos.pnl || 0
    }))
  }),

  addLog: (log) => set((state) => ({
    logs: [log, ...state.logs].slice(0, 100)
  })),
}));
