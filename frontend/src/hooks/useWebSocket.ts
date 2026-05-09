import { useEffect, useRef, useCallback } from 'react';
import { useMarketStore, useOrderStore, useStrategyStore, useAppStore } from '../store';
import type { WSMessage, WSTickerPayload, WSOrderbookPayload, WSCandlePayload, WSPositionPayload, WSStrategyPayload, WSOrderPayload } from '../types';

const WS_URL = `ws://${window.location.host}/ws`;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>();
  const reconnectDelay = useRef(1000);

  const { setTicker, setOrderbook, addCandle } = useMarketStore();
  const { setPosition, addOrder, updateOrder, addFill } = useOrderStore();
  const { updateStrategy, setActiveSignal } = useStrategyStore();
  const { setWsConnected } = useAppStore();

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
      reconnectDelay.current = 1000;
      const subs = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT'];
      ws.send(JSON.stringify({ type: 'subscribe', symbols: subs }));
    };

    ws.onclose = () => {
      setWsConnected(false);
      reconnectTimer.current = setTimeout(() => {
        reconnectDelay.current = Math.min(reconnectDelay.current * 2, 30000);
        connect();
      }, reconnectDelay.current);
    };

    ws.onerror = () => {};

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data);
        handleMessage(msg);
      } catch {}
    };
  }, []);

  const handleMessage = (msg: WSMessage) => {
    switch (msg.type) {
      case 'ticker':
        setTicker(msg.data as WSTickerPayload);
        break;
      case 'orderbook':
        setOrderbook(msg.data as WSOrderbookPayload);
        break;
      case 'candle':
        const candle = msg.data as WSCandlePayload;
        addCandle(msg.symbol || candle.symbol, candle.tf, candle);
        break;
      case 'position':
        setPosition(msg.data as WSPositionPayload);
        break;
      case 'order':
        const order = msg.data as WSOrderPayload;
        updateOrder(order);
        addOrder(order);
        break;
      case 'fill':
        addFill(msg.data);
        break;
      case 'strategy':
        updateStrategy(msg.data as WSStrategyPayload);
        break;
      case 'signal':
        setActiveSignal(msg.data);
        break;
    }
  };

  const subscribe = useCallback((symbols: string[]) {
    wsRef.current?.send(JSON.stringify({ type: 'subscribe', symbols }));
  }, []);

  const unsubscribe = useCallback((symbols: string[]) => {
    wsRef.current?.send(JSON.stringify({ type: 'unsubscribe', symbols }));
  }, []);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  return { subscribe, unsubscribe };
}

export function useMarketData() {
  const { tickers, orderbooks, candles, selectedSymbol, selectedTimeframe } = useMarketStore();
  const ticker = tickers[selectedSymbol];
  const orderbook = orderbooks[selectedSymbol];
  const symbolCandles = candles[selectedSymbol]?.[selectedTimeframe] || [];
  return { ticker, orderbook, candles: symbolCandles };
}

export function usePositions() {
  return useOrderStore(state => state.positions);
}

export function useBalance() {
  return useOrderStore(state => state.balance);
}