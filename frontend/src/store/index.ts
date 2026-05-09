import { create } from 'zustand';
import type { WSTickerPayload, WSOrderbookPayload, WSCandlePayload, WSPositionPayload, WSStrategyPayload } from '../types';

interface MarketState {
  tickers: Record<string, WSTickerPayload>;
  orderbooks: Record<string, WSOrderbookPayload>;
  candles: Record<string, Record<string, WSCandlePayload[]>>;
  selectedSymbol: string;
  selectedTimeframe: string;
}

export const useMarketStore = create<MarketState>((set, get) => ({
  tickers: {},
  orderbooks: {},
  candles: {},
  selectedSymbol: 'BTCUSDT',
  selectedTimeframe: '1m',

  setTicker: (ticker: WSTickerPayload) =>
    set(state => ({
      tickers: { ...state.tickers, [ticker.symbol]: ticker },
    })),

  setOrderbook: (ob: WSOrderbookPayload) =>
    set(state => ({
      orderbooks: { ...state.orderbooks, [ob.symbol]: ob },
    })),

  addCandle: (symbol: string, tf: string, candle: WSCandlePayload) =>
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
        candles: {
          ...state.candles,
          [symbol]: { ...symCandles, [tf]: updated },
        },
      };
    }),

  setCandles: (symbol: string, tf: string, candles: WSCandlePayload[]) =>
    set(state => ({
      candles: {
        ...state.candles,
        [symbol]: { ...(state.candles[symbol] || {}), [tf]: candles },
      },
    })),

  setSelectedSymbol: (symbol: string) => set({ selectedSymbol: symbol }),
  setSelectedTimeframe: (tf: string) => set({ selectedTimeframe: tf }),
}));

interface OrderState {
  orders: Record<string, unknown>[];
  positions: Record<string, WSPositionPayload>;
  recentFills: unknown[];
  balance: Record<string, { free: number; locked: number }>;
}

export const useOrderStore = create<OrderState>((set) => ({
  orders: [],
  positions: {},
  recentFills: [],
  balance: {},

  addOrder: (order: unknown) =>
    set(state => ({ orders: [order, ...state.orders].slice(0, 100) })),

  updateOrder: (order: unknown) =>
    set(state => ({
      orders: state.orders.map(o =>
        (o as { clientOrderId?: string }).clientOrderId === (order as { clientOrderId?: string }).clientOrderId
          ? order : o
      ),
    })),

  setPosition: (pos: WSPositionPayload) =>
    set(state => ({
      positions: { ...state.positions, [pos.symbol]: pos },
    })),

  removePosition: (symbol: string) =>
    set(state => {
      const { [symbol]: _, ...rest } = state.positions;
      return { positions: rest };
    }),

  addFill: (fill: unknown) =>
    set(state => ({ recentFills: [fill, ...state.recentFills].slice(0, 50) })),

  setBalance: (asset: string, data: { free: number; locked: number }) =>
    set(state => ({
      balance: { ...state.balance, [asset]: data },
    })),
}));

interface StrategyState {
  strategies: WSStrategyPayload[];
  activeSignal: unknown | null;
}

export const useStrategyStore = create<StrategyState>((set) => ({
  strategies: [],
  activeSignal: null,

  setStrategies: (strategies: WSStrategyPayload[]) => set({ strategies }),
  addStrategy: (s: WSStrategyPayload) =>
    set(state => ({ strategies: [...state.strategies, s] })),
  updateStrategy: (s: WSStrategyPayload) =>
    set(state => ({
      strategies: state.strategies.map(str => str.id === s.id ? s : str),
    })),
  removeStrategy: (id: string) =>
    set(state => ({ strategies: state.strategies.filter(s => s.id !== id) })),
  setActiveSignal: (signal: unknown) => set({ activeSignal: signal }),
}));

interface AppState {
  wsConnected: boolean;
  activeTab: string;
  sidebarOpen: boolean;
}

export const useAppStore = create<AppState>((set) => ({
  wsConnected: false,
  activeTab: 'trade',
  sidebarOpen: true,

  setWsConnected: (connected: boolean) => set({ wsConnected: connected }),
  setActiveTab: (tab: string) => set({ activeTab: tab }),
  toggleSidebar: () => set(state => ({ sidebarOpen: !state.sidebarOpen })),
}));