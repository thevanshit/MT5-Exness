import React, { useMemo } from 'react';
import { useMarketData } from '../hooks/useWebSocket';
import { formatPrice, formatQty } from '../utils/format';

export function OrderBook() {
  const { orderbook, ticker } = useMarketData();

  if (!orderbook) {
    return <div className="text-gray-500 text-sm p-4">Loading order book...</div>;
  }

  const bids = orderbook.bids.slice(0, 15);
  const asks = orderbook.asks.slice(0, 15);

  const maxQty = useMemo(() => {
    const all = [...bids, ...asks].map(l => l[1]);
    return Math.max(...all, 0.001);
  }, [bids, asks]);

  const spread = bids.length > 0 && asks.length > 0
    ? asks[0][0] - bids[0][0]
    : 0;

  return (
    <div className="bg-gray-900 rounded-lg h-full flex flex-col">
      <div className="p-3 border-b border-gray-800">
        <h3 className="text-gray-400 text-xs font-medium uppercase">Order Book</h3>
        {ticker && (
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-white text-xl font-bold">{formatPrice(ticker.lastPrice)}</span>
            <span className={ticker.priceChgPct >= 0 ? 'text-green-400 text-xs' : 'text-red-400 text-xs'}>
              {ticker.priceChgPct >= 0 ? '+' : ''}{ticker.priceChgPct.toFixed(2)}%
            </span>
          </div>
        )}
      </div>

      <div className="flex text-xs text-gray-500 px-3 py-1 border-b border-gray-800">
        <span className="flex-1">Price</span>
        <span className="flex-1 text-right">Qty</span>
        <span className="w-16 text-right">Total</span>
      </div>

      <div className="flex-1 overflow-hidden flex flex-col">
        <div className="flex-1 overflow-y-auto flex flex-col-reverse">
          {asks.slice().reverse().map((level, i) => {
            const total = level[0] * level[1];
            const width = (level[1] / maxQty) * 100;
            return (
              <div key={`ask-${i}`} className="relative px-3 py-0.5 flex items-center">
                <div className="absolute inset-y-0 right-0 bg-red-900/30" style={{ width: `${width}%` }} />
                <span className="flex-1 text-red-400 text-xs">{formatPrice(level[0])}</span>
                <span className="flex-1 text-right text-gray-300 text-xs">{formatQty(level[1])}</span>
                <span className="w-16 text-right text-gray-500 text-xs">{formatPrice(total, 0)}</span>
              </div>
            );
          })}
        </div>

        <div className="px-3 py-2 border-y border-gray-800 flex justify-between items-center bg-gray-950/50">
          <span className="text-xs text-gray-500">Spread</span>
          <span className="text-white text-sm font-medium">{formatPrice(spread)}</span>
          <span className="text-xs text-gray-500">{((spread / (asks[0]?.[0] || 1)) * 100).toFixed(3)}%</span>
        </div>

        <div className="flex-1 overflow-y-auto">
          {bids.map((level, i) => {
            const total = level[0] * level[1];
            const width = (level[1] / maxQty) * 100;
            return (
              <div key={`bid-${i}`} className="relative px-3 py-0.5 flex items-center">
                <div className="absolute inset-y-0 right-0 bg-green-900/30" style={{ width: `${width}%` }} />
                <span className="flex-1 text-green-400 text-xs">{formatPrice(level[0])}</span>
                <span className="flex-1 text-right text-gray-300 text-xs">{formatQty(level[1])}</span>
                <span className="w-16 text-right text-gray-500 text-xs">{formatPrice(total, 0)}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export function RecentTrades() {
  const { trades } = useMarketData();
  const items = trades.length > 0 ? trades.slice(0, 20) : [];
  return (
    <div className="bg-gray-900 rounded-lg h-full flex flex-col">
      <div className="p-3 border-b border-gray-800">
        <h3 className="text-gray-400 text-xs font-medium uppercase">Recent Trades</h3>
      </div>
      <div className="flex-1 overflow-y-auto p-3 space-y-1">
        {items.length === 0 ? (
          <div className="text-gray-500 text-xs text-center py-4">Waiting for trades...</div>
        ) : (
          items.map((t, i) => (
            <div key={t.id || i} className="flex justify-between text-xs py-0.5">
              <span className={t.isBuyerMaker ? 'text-red-400' : 'text-green-400'}>
                {formatPrice(t.price)}
              </span>
              <span className="text-gray-400">{formatQty(t.qty)}</span>
              <span className="text-gray-500">{new Date(t.time).toLocaleTimeString()}</span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}