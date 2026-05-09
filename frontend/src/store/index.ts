import { create } from 'zustand';
import type { WSTickerPayload, WSOrderbookPayload, WSCandlePayload, WSPositionPayload, WSStrategyPayload, WSTradePayload, OrderDisplay } from '../types';

interface MarketState {
  tickers: Record<string, WSTickerPayload>;
  orderbooks: Record<string, WSOrderbookPayload>;
  candles: Record<string, Record<string, WSCandlePayload[]>>;
  trades: Record<string, WSTradePayload[]>;
  selectedSymbol: string;
  selectedTimeframe: string;
  setTicker: (ticker: WSTickerPayload) => void;
  setOrderbook: (ob: WSOrderbookPayload) => void;
  addCandle: (symbol: string, tf: string, candle: WSCandlePayload) => void;
  setCandles: (symbol: string, tf: string, candles: WSCandlePayload[]) => void;
  addTrade: (trade: WSTradePayload) => void;
  setSelectedSymbol: (symbol: string) => void;
  setSelectedTimeframe: (tf: string) => void;
}

interface OrderState {
  orders: OrderDisplay[];
  positions: Record<string, WSPositionPayload>;
  recentFills: unknown[];
  balance: Record<string, { free: number; locked: number }>;
  addOrder: (order: OrderDisplay) => void;
  updateOrder: (order: OrderDisplay) => void;
  setPosition: (pos: WSPositionPayload) => void;
  removePosition: (symbol: string) => void;
  addFill: (fill: unknown) => void;
  setBalance: (asset: string, data: { free: number; locked: number }) => void;
}

interface StrategyState {
  strategies: WSStrategyPayload[];
  activeSignal: unknown | null;
  setStrategies: (strategies: WSStrategyPayload[]) => void;
  addStrategy: (s: WSStrategyPayload) => void;
  updateStrategy: (s: WSStrategyPayload) => void;
  removeStrategy: (id: string) => void;
  setActiveSignal: (signal: unknown) => void;
}

interface AppState {
  wsConnected: boolean;
  activeTab: string;
  sidebarOpen: boolean;
  setWsConnected: (connected: boolean) => void;
  setActiveTab: (tab: string) => void;
  toggleSidebar: () => void;
}

export const useMarketStore = create<MarketState>((set) => ({
  tickers: {},
  orderbooks: {},
  candles: {},
  trades: {},
  selectedSymbol: 'BTCUSDT',
  selectedTimeframe: '1m',
  setTicker: (ticker) =>
    set(state => ({
      tickers: { ...state.tickers, [ticker.symbol]: ticker },
    })),
  setOrderbook: (ob) =>
    set(state => ({
      orderbooks: { ...state.orderbooks, [ob.symbol]: ob },
    })),
  addCandle: (symbol, tf, candle) =>
    set(state => {
      const symCandles = state.candles[symbol] || {};
      const tfCandles = symCandles[tf] || [];
      const lastIdx = tfCandles.findIndex(c => c.time === candle.time);
      let updated: WSCandlePayload[];
      if (lastIdx >= 0) {
        updated = [...tfCandles];
        updated[lastIdx] = candle;
      } else {
        updated = [...tfCandles, candle].slice(-2000);
      }
      return {
        candles: { ...state.candles, [symbol]: { ...symCandles, [tf]: updated } },
      };
    }),
  setCandles: (symbol, tf, candles) =>
    set(state => ({
      candles: { ...state.candles, [symbol]: { ...(state.candles[symbol] || {}), [tf]: candles } },
    })),
  addTrade: (trade) =>
    set(state => {
      const existing = state.trades[trade.symbol] || [];
      return {
        trades: { ...state.trades, [trade.symbol]: [trade, ...existing].slice(0, 50) },
      };
    }),
  setSelectedSymbol: (symbol) => set({ selectedSymbol: symbol }),
  setSelectedTimeframe: (tf) => set({ selectedTimeframe: tf }),
}));

export const useOrderStore = create<OrderState>((set) => ({
  orders: [],
  positions: {},
  recentFills: [],
  balance: {},
  addOrder: (order) =>
    set(state => ({ orders: [order, ...state.orders].slice(0, 100) })),
  updateOrder: (order) =>
    set(state => ({
      orders: state.orders.map(o =>
        o.clientOrderId === order.clientOrderId ? order : o
      ),
    })),
  setPosition: (pos) =>
    set(state => ({
      positions: { ...state.positions, [pos.symbol]: pos },
    })),
  removePosition: (symbol) =>
    set(state => {
      const { [symbol]: _, ...rest } = state.positions;
      return { positions: rest };
    }),
  addFill: (fill) =>
    set(state => ({ recentFills: [fill, ...state.recentFills].slice(0, 50) })),
  setBalance: (asset, data) =>
    set(state => ({
      balance: { ...state.balance, [asset]: data },
    })),
}));

export const useStrategyStore = create<StrategyState>((set) => ({
  strategies: [],
  activeSignal: null,
  setStrategies: (strategies) => set({ strategies }),
  addStrategy: (s) =>
    set(state => ({ strategies: [...state.strategies, s] })),
  updateStrategy: (s) =>
    set(state => ({
      strategies: state.strategies.map(str => str.id === s.id ? s : str),
    })),
  removeStrategy: (id) =>
    set(state => ({ strategies: state.strategies.filter(s => s.id !== id) })),
  setActiveSignal: (signal) => set({ activeSignal: signal }),
}));

export const useAppStore = create<AppState>((set) => ({
  wsConnected: false,
  activeTab: 'trade',
  sidebarOpen: true,
  setWsConnected: (connected) => set({ wsConnected: connected }),
  setActiveTab: (tab) => set({ activeTab: tab }),
  toggleSidebar: () => set(state => ({ sidebarOpen: !state.sidebarOpen })),
}));