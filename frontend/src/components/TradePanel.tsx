import React, { useState } from 'react';
import { useMarketData } from '../hooks/useWebSocket';
import { formatPrice, formatQty } from '../utils/format';
import { useOrderStore } from '../store';
import type { WSPositionPayload, NewOrderRequest } from '../types';

const ORDER_TYPES = [
  { value: 'MARKET', label: 'Market' },
  { value: 'LIMIT', label: 'Limit' },
  { value: 'STOP', label: 'Stop' },
  { value: 'STOP_LIMIT', label: 'Stop Limit' },
  { value: 'OCO', label: 'OCO' },
  { value: 'TWAP', label: 'TWAP' },
];

export function TradePanel({ symbol }: OrderFormProps) {
  const [side, setSide] = useState<OrderSide>('BUY');
  const [orderType, setOrderType] = useState<OrderType>('LIMIT');
  const [qty, setQty] = useState('');
  const [price, setPrice] = useState('');
  const [stopPrice, setStopPrice] = useState('');
  const [ocoAbove, setOcoAbove] = useState('');
  const [ocoBelow, setOcoBelow] = useState('');
  const [twapDuration, setTwapDuration] = useState('60');
  const [twapQty, setTwapQty] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const { orderbook } = useMarketData();

  const midPrice = orderbook?.bids?.[0] && orderbook?.asks?.[0]
    ? (orderbook.bids[0][0] + orderbook.asks[0][0]) / 2
    : 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const order: NewOrderRequest = { symbol, side, type: orderType as OrderType, qty: parseFloat(qty) };
    if (price) order.price = parseFloat(price);
    if (stopPrice) order.stopPrice = parseFloat(stopPrice);
    try {
      const res = await fetch('/api/orders/place', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(order),
      });
      if (!res.ok) throw new Error(await res.text());
      setQty('');
      setPrice('');
      setStopPrice('');
    } catch (err) {
      console.error('Order failed:', err);
    }
  };

  const setPercentage = (pct: number) => {
    if (!midPrice) return;
    const qtyValue = (1000 / midPrice) * pct;
    setQty(qtyValue.toFixed(6));
  };

  return (
    <div className="bg-gray-900 rounded-lg">
      <div className="flex border-b border-gray-800">
        <button
          onClick={() => setSide('BUY')}
          className={`flex-1 py-2 text-sm font-semibold rounded-tl ${side === 'BUY' ? 'bg-green-600 text-white' : 'bg-gray-800 text-gray-400'}`}
        >
          Buy
        </button>
        <button
          onClick={() => setSide('SELL')}
          className={`flex-1 py-2 text-sm font-semibold rounded-tr ${side === 'SELL' ? 'bg-red-600 text-white' : 'bg-gray-800 text-gray-400'}`}
        >
          Sell
        </button>
      </div>

      <div className="p-4">
        <div className="flex gap-2 mb-3 flex-wrap">
          {ORDER_TYPES.map(t => (
            <button
              key={t.value}
              onClick={() => setOrderType(t.value as OrderType)}
              className={`px-2 py-1 text-xs rounded ${orderType === t.value ? 'bg-blue-600 text-white' : 'bg-gray-800 text-gray-400'}`}
            >
              {t.label}
            </button>
          ))}
          <button
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="px-2 py-1 text-xs rounded bg-gray-800 text-gray-400 hover:text-gray-300"
          >
            {showAdvanced ? 'Hide' : 'Advanced'}
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {orderType !== 'MARKET' && orderType !== 'TWAP' && (
            <div>
              <label className="text-xs text-gray-400 mb-1 block">Price</label>
              <input
                type="number"
                value={price || (orderType === 'STOP' ? '' : midPrice.toFixed(2))}
                onChange={e => setPrice(e.target.value)}
                placeholder={midPrice.toFixed(2)}
                className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700 focus:outline-none focus:border-blue-500"
              />
            </div>
          )}

          {(orderType === 'STOP' || orderType === 'STOP_LIMIT') && (
            <div>
              <label className="text-xs text-gray-400 mb-1 block">Stop Price</label>
              <input
                type="number"
                value={stopPrice}
                onChange={e => setStopPrice(e.target.value)}
                placeholder="Trigger price"
                className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700 focus:outline-none focus:border-blue-500"
              />
            </div>
          )}

          {orderType === 'OCO' && (
            <>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Take Profit Price</label>
                <input type="number" value={ocoAbove} onChange={e => setOcoAbove(e.target.value)} className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" placeholder="Take profit" />
              </div>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Stop Loss Price</label>
                <input type="number" value={ocoBelow} onChange={e => setOcoBelow(e.target.value)} className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" placeholder="Stop loss" />
              </div>
            </>
          )}

          {orderType === 'TWAP' && (
            <>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Duration (seconds)</label>
                <input type="number" value={twapDuration} onChange={e => setTwapDuration(e.target.value)} className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" placeholder="60" />
              </div>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Total Quantity</label>
                <input type="number" value={twapQty} onChange={e => setTwapQty(e.target.value)} className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" placeholder="Total qty" />
              </div>
            </>
          )}

          {showAdvanced && (
            <>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Trailing Delta (bps)</label>
                <input type="number" placeholder="e.g. 100" className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" />
              </div>
              <div>
                <label className="text-xs text-gray-400 mb-1 block">Strategy ID</label>
                <input type="text" placeholder="optional" className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700" />
              </div>
            </>
          )}

          <div>
            <label className="text-xs text-gray-400 mb-1 block">Quantity</label>
            <input
              type="number"
              value={qty}
              onChange={e => setQty(e.target.value)}
              placeholder="0.00"
              className="w-full bg-gray-800 text-white text-sm px-3 py-2 rounded border border-gray-700 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex gap-2">
            {[25, 50, 75, 100].map(pct => (
              <button
                key={pct}
                type="button"
                onClick={() => setPercentage(pct / 100)}
                className="flex-1 bg-gray-800 text-gray-400 text-xs py-1 rounded hover:bg-gray-700"
              >
                {pct}%
              </button>
            ))}
          </div>

          <div className="flex justify-between text-xs text-gray-400 py-2 border-t border-gray-800">
            <span>Total</span>
            <span>{qty && price ? formatPrice(parseFloat(qty) * parseFloat(price)) : '0.00'} USDT</span>
          </div>

          <button
            type="submit"
            className={`w-full py-3 rounded font-semibold text-sm transition-colors ${
              side === 'BUY'
                ? 'bg-green-600 hover:bg-green-700 text-white'
                : 'bg-red-600 hover:bg-red-700 text-white'
            }`}
          >
            {side === 'BUY' ? 'Buy' : 'Sell'} {symbol.replace('USDT', '')}
          </button>
        </form>
      </div>
    </div>
  );
}

export function PositionsList() {
  const positions = useOrderStore(state => state.positions);
  const posArray = Object.values(positions);

  if (posArray.length === 0) {
    return (
      <div className="bg-gray-900 rounded-lg p-6 text-center text-gray-500 text-sm">
        No open positions
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-lg overflow-hidden">
      <div className="p-3 border-b border-gray-800">
        <h3 className="text-gray-400 text-xs font-medium uppercase">Positions</h3>
      </div>
      <table className="w-full text-xs">
        <thead>
          <tr className="text-gray-500 border-b border-gray-800">
            <th className="text-left px-3 py-2">Symbol</th>
            <th className="text-right px-3 py-2">Side</th>
            <th className="text-right px-3 py-2">Qty</th>
            <th className="text-right px-3 py-2">Entry</th>
            <th className="text-right px-3 py-2">Mark</th>
            <th className="text-right px-3 py-2">PnL</th>
          </tr>
        </thead>
        <tbody>
          {posArray.map((pos: WSPositionPayload) => {
            const pnlPct = pos.entryPrice > 0 ? ((pos.markPrice - pos.entryPrice) / pos.entryPrice) * 100 : 0;
            const isProfit = pnlPct >= 0;
            return (
              <tr key={pos.symbol} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="px-3 py-2 text-white font-medium">{pos.symbol.replace('USDT', '')}</td>
                <td className={`text-right px-3 py-2 font-medium ${pos.side === 'LONG' ? 'text-green-400' : 'text-red-400'}`}>
                  {pos.side}
                </td>
                <td className="text-right px-3 py-2 text-gray-300">{formatQty(pos.qty)}</td>
                <td className="text-right px-3 py-2 text-gray-300">{formatPrice(pos.entryPrice)}</td>
                <td className="text-right px-3 py-2 text-white">{formatPrice(pos.markPrice)}</td>
                <td className={`text-right px-3 py-2 font-medium ${isProfit ? 'text-green-400' : 'text-red-400'}`}>
                  {isProfit ? '+' : ''}{pos.pnl.toFixed(2)} ({pnlPct.toFixed(2)}%)
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function OrderBlotter() {
  const orders = useOrderStore(state => state.orders);

  return (
    <div className="bg-gray-900 rounded-lg overflow-hidden">
      <div className="p-3 border-b border-gray-800">
        <h3 className="text-gray-400 text-xs font-medium uppercase">Open Orders</h3>
      </div>
      {orders.length === 0 ? (
        <div className="p-6 text-center text-gray-500 text-sm">No open orders</div>
      ) : (
        <table className="w-full text-xs">
          <thead>
            <tr className="text-gray-500 border-b border-gray-800">
              <th className="text-left px-3 py-2">Time</th>
              <th className="text-left px-3 py-2">Symbol</th>
              <th className="text-right px-3 py-2">Side</th>
              <th className="text-right px-3 py-2">Type</th>
              <th className="text-right px-3 py-2">Price</th>
              <th className="text-right px-3 py-2">Qty</th>
              <th className="text-right px-3 py-2">Filled</th>
              <th className="text-right px-3 py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {orders.slice(0, 20).map((o, i) => (
              <tr key={i} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="px-3 py-2 text-gray-500">{new Date(o.createTime).toLocaleTimeString()}</td>
                <td className="px-3 py-2 text-white font-medium">{o.symbol}</td>
                <td className={`text-right px-3 py-2 font-medium ${o.side === 'BUY' ? 'text-green-400' : 'text-red-400'}`}>
                  {o.side}
                </td>
                <td className="text-right px-3 py-2 text-gray-300">{o.type}</td>
                <td className="text-right px-3 py-2 text-gray-300">{o.price ? formatPrice(o.price) : 'MKT'}</td>
                <td className="text-right px-3 py-2 text-gray-300">{formatQty(o.qty)}</td>
                <td className="text-right px-3 py-2 text-gray-300">{(o.executedQty / o.qty * 100).toFixed(0)}%</td>
                <td className="text-right px-3 py-2">
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    o.status === 'FILLED' ? 'bg-green-900 text-green-400' :
                    o.status === 'NEW' ? 'bg-blue-900 text-blue-400' :
                    o.status === 'CANCELED' ? 'bg-gray-800 text-gray-400' :
                    'bg-yellow-900 text-yellow-400'
                  }`}>
                    {o.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}