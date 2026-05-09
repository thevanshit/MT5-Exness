export interface WSTickerPayload {
  symbol: string;
  bidPrice: number;
  bidQty: number;
  askPrice: number;
  askQty: number;
  lastPrice: number;
  volume24h: number;
  quoteVolume: number;
  high24h: number;
  low24h: number;
  priceChgPct: number;
  serverTime: number;
}

export interface WSOrderbookPayload {
  symbol: string;
  bids: number[][];
  asks: number[][];
  lastUpdate: number;
  serverTime: number;
}

export interface WSCandlePayload {
  symbol: string;
  tf: string;
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  closeTime: number;
  isClosed: boolean;
}

export interface WSOrderPayload {
  orderId: number;
  clientOrderId: string;
  symbol: string;
  side: string;
  type: string;
  status: string;
  price: number;
  stopPrice: number;
  qty: number;
  executedQty: number;
  avgPrice: number;
  createTime: number;
  updateTime: number;
}

export interface WSPositionPayload {
  symbol: string;
  side: string;
  qty: number;
  entryPrice: number;
  markPrice: number;
  pnl: number;
  pnlPct: number;
  leverage: number;
}

export interface WSStrategyPayload {
  id: string;
  name: string;
  status: string;
  symbol: string;
  params: Record<string, number>;
  pnl: number;
  trades: number;
  winRate: number;
}

export type WSMessageType =
  | 'ticker'
  | 'orderbook'
  | 'trade'
  | 'candle'
  | 'position'
  | 'order'
  | 'fill'
  | 'account'
  | 'strategy'
  | 'signal'
  | 'error';

export interface WSMessage {
  type: WSMessageType;
  symbol?: string;
  data?: unknown;
  time: number;
}

export type OrderSide = 'BUY' | 'SELL';
export type OrderType = 'MARKET' | 'LIMIT' | 'STOP' | 'STOP_LIMIT';
export type OrderStatus = 'NEW' | 'PARTIALLY_FILLED' | 'FILLED' | 'CANCELED' | 'REJECTED';
export type StrategyStatus = 'PENDING' | 'RUNNING' | 'PAUSED' | 'STOPPED' | 'ERROR';

export interface WSTradePayload {
  symbol: string;
  id: number;
  price: number;
  qty: number;
  time: number;
  isBuyerMaker: boolean;
}

export interface NewOrderRequest {
  symbol: string;
  side: OrderSide;
  type: OrderType;
  qty: number;
  price?: number;
  stopPrice?: number;
  strategyId?: string;
}

export interface OrderDisplay {
  clientOrderId?: string;
  orderId?: number;
  symbol: string;
  side: string;
  type: string;
  status: string;
  price: number;
  stopPrice?: number;
  qty: number;
  executedQty: number;
  avgPrice?: number;
  createTime: number;
  updateTime?: number;
  strategyId?: string;
}

export interface NewStrategyRequest {
  name: string;
  strategyType: string;
  symbol: string;
  params: Record<string, number>;
}