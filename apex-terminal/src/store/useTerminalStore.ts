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
  activeWorkspace: 'NSE' | 'FOREX' | 'MACRO' | 'ANALYTICS';
  layoutMode: 'SINGLE' | 'DUAL' | 'QUAD';
  marketUpdate: { symbol: string, price: number, time: number } | null;
  socket: WebSocket | null;
  
  // Actions
  setConnection: (status: boolean) => void;
  setSocket: (socket: WebSocket | null) => void;
  setActiveWorkspace: (ws: 'NSE' | 'FOREX' | 'MACRO' | 'ANALYTICS') => void;
  setLayoutMode: (mode: 'SINGLE' | 'DUAL' | 'QUAD') => void;
  setMarketUpdate: (update: { symbol: string, price: number, time: number }) => void;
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
  activeWorkspace: 'NSE',
  layoutMode: 'QUAD',
  marketUpdate: null,
  socket: null,

  setConnection: (status) => set({ isConnected: status }),
  setSocket: (socket) => set({ socket }),
  setActiveWorkspace: (activeWorkspace) => set({ activeWorkspace }),
  setLayoutMode: (layoutMode) => set({ layoutMode }),
  setMarketUpdate: (marketUpdate) => set({ marketUpdate }),
  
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
