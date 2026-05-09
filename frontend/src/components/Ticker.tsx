import React, { useState } from 'react';
import { useMarketData } from '../../hooks/useWebSocket';
import { formatPrice, formatQty, formatPct, getChangeColor, abbreviateVolume } from '../../utils/format';

const SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT', 'DOGEUSDT', 'AVAXUSDT'];

export function TickerTape() {
  const { tickers } = useMarketData();
  return (
    <div className="h-8 bg-gray-900 border-b border-gray-800 overflow-hidden flex items-center">
      <div className="flex gap-4 px-4 animate-scroll">
        {SYMBOLS.map(sym => {
          const t = tickers[sym];
          if (!t) return null;
          return (
            <div key={sym} className="flex items-center gap-2 text-xs whitespace-nowrap">
              <span className="text-gray-400 font-medium">{sym.replace('USDT', '')}</span>
              <span className="text-white font-semibold">{formatPrice(t.lastPrice)}</span>
              <span className={getChangeColor(t.priceChgPct)}>{formatPct(t.priceChgPct)}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function SymbolSelector({ selected, onSelect }: { selected: string; onSelect: (s: string) => void }) {
  const { tickers } = useMarketData();
  const [search, setSearch] = useState('');

  const filtered = SYMBOLS.filter(s => s.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="flex flex-col">
      <input
        type="text"
        placeholder="Search symbol..."
        value={search}
        onChange={e => setSearch(e.target.value)}
        className="bg-gray-800 text-xs text-gray-300 px-3 py-1.5 rounded mb-2 border border-gray-700 focus:outline-none focus:border-blue-500"
      />
      <div className="flex-1 overflow-y-auto">
        {filtered.map(sym => {
          const t = tickers[sym];
          return (
            <div
              key={sym}
              onClick={() => onSelect(sym)}
              className={`p-2 cursor-pointer rounded mb-1 ${selected === sym ? 'bg-blue-600' : 'bg-gray-800 hover:bg-gray-700'}`}
            >
              <div className="flex justify-between items-center">
                <span className="text-white font-medium text-sm">{sym.replace('USDT', '')}</span>
                <span className="text-green-400 text-xs">{t ? formatPrice(t.lastPrice) : '—'}</span>
              </div>
              {t && (
                <div className="flex justify-between mt-1 text-xs">
                  <span className={getChangeColor(t.priceChgPct)}>{formatPct(t.priceChgPct)}</span>
                  <span className="text-gray-400">Vol: {abbreviateVolume(t.quoteVolume)}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function MarketOverview() {
  const { tickers } = useMarketData();
  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-gray-400 text-xs font-medium mb-3 uppercase">Market Overview</h3>
      <div className="grid grid-cols-2 gap-2">
        {SYMBOLS.slice(0, 4).map(sym => {
          const t = tickers[sym];
          if (!t) return null;
          return (
            <div key={sym} className="bg-gray-800 rounded p-3">
              <div className="flex justify-between mb-1">
                <span className="text-white font-semibold text-sm">{sym.replace('USDT', '')}</span>
                <span className={getChangeColor(t.priceChgPct) + ' text-xs font-medium'}>{formatPct(t.priceChgPct)}</span>
              </div>
              <div className="text-white font-bold">{formatPrice(t.lastPrice)}</div>
              <div className="flex justify-between mt-1 text-xs text-gray-500">
                <span>H: {formatPrice(t.high24h)}</span>
                <span>L: {formatPrice(t.low24h)}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}