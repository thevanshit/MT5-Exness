import React, { useEffect, useRef, useCallback } from 'react';
import { useMarketStore, useOrderStore, useStrategyStore, useAppStore } from '../store';
import type { WSMessage, WSTickerPayload, WSOrderbookPayload, WSCandlePayload, WSPositionPayload, WSStrategyPayload, WSOrderPayload, WSTradePayload } from '../types';

const WS_URL = `ws://${window.location.host}/ws`;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>();
  const reconnectDelay = useRef(1000);

  const setTicker = useMarketStore(state => state.setTicker);
  const setOrderbook = useMarketStore(state => state.setOrderbook);
  const addCandle = useMarketStore(state => state.addCandle);
  const addTrade = useMarketStore(state => state.addTrade);
  const setPosition = useOrderStore(state => state.setPosition);
  const addOrder = useOrderStore(state => state.addOrder);
  const updateOrder = useOrderStore(state => state.updateOrder);
  const addFill = useOrderStore(state => state.addFill);
  const updateStrategy = useStrategyStore(state => state.updateStrategy);
  const setActiveSignal = useStrategyStore(state => state.setActiveSignal);
  const setWsConnected = useAppStore(state => state.setWsConnected);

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

    ws.onmessage = (event: MessageEvent) => {
      try {
        const msg: WSMessage = JSON.parse(event.data);
        handleMessage(msg);
      } catch { /* ignore */ }
    };
  }, [setTicker, setOrderbook, addCandle, addTrade, setPosition, addOrder, updateOrder, addFill, updateStrategy, setActiveSignal, setWsConnected]);

  const handleMessage = (msg: WSMessage) => {
    switch (msg.type) {
      case 'ticker':
        setTicker(msg.data as WSTickerPayload);
        break;
      case 'orderbook':
        setOrderbook(msg.data as WSOrderbookPayload);
        break;
      case 'candle':
        {
          const candle = msg.data as WSCandlePayload;
          addCandle(msg.symbol || candle.symbol, candle.tf, candle);
        }
        break;
      case 'trade':
        addTrade(msg.data as WSTradePayload);
        break;
      case 'position':
        setPosition(msg.data as WSPositionPayload);
        break;
      case 'order':
        {
          const order = msg.data as WSOrderPayload;
          updateOrder(order);
          addOrder(order);
        }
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

  const subscribe = useCallback((symbols: string[]) => {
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
  const tickers = useMarketStore(state => state.tickers);
  const orderbooks = useMarketStore(state => state.orderbooks);
  const candles = useMarketStore(state => state.candles);
  const trades = useMarketStore(state => state.trades);
  const selectedSymbol = useMarketStore(state => state.selectedSymbol);
  const selectedTimeframe = useMarketStore(state => state.selectedTimeframe);
  const ticker = tickers[selectedSymbol];
  const orderbook = orderbooks[selectedSymbol];
  const symbolCandles = candles[selectedSymbol]?.[selectedTimeframe] || [];
  const symbolTrades = trades[selectedSymbol] || [];
  return { ticker, orderbook, candles: symbolCandles, trades: symbolTrades, tickers, orderbooks };
}

export function usePositions() {
  return useOrderStore(state => state.positions);
}

export function useBalance() {
  return useOrderStore(state => state.balance);
}