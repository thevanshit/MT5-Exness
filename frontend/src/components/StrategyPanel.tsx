import React, { useState } from 'react';
import { useStrategyStore } from '../store';
import { formatPnl, formatPct } from '../utils/format';
import type { WSStrategyPayload, NewStrategyRequest } from '../types';

const STRATEGY_TYPES = [
  { type: 'grid', name: 'Grid Trading', description: 'Place buy/sell orders at price intervals', params: ['levels', 'spacing', 'qty'] },
  { type: 'dca', name: 'DCA', description: 'Dollar-cost average into positions', params: ['amount', 'interval'] },
  { type: 'momentum', name: 'Momentum', description: 'Trend-following with RSI signals', params: ['entryRSI', 'exitRSI', 'period'] },
];

export function StrategyPanel() {
  const { strategies } = useStrategyStore();
  const [showCreate, setShowCreate] = useState(false);
  const [newStrategy, setNewStrategy] = useState({ name: '', type: 'grid', symbol: 'BTCUSDT', params: {} as Record<string, number> });

  return (
    <div className="bg-gray-900 rounded-lg h-full flex flex-col">
      <div className="p-3 border-b border-gray-800 flex justify-between items-center">
        <h3 className="text-gray-400 text-xs font-medium uppercase">Strategies</h3>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="px-3 py-1 bg-blue-600 text-white text-xs rounded hover:bg-blue-700"
        >
          + New
        </button>
      </div>

      {showCreate && (
        <div className="p-3 border-b border-gray-800 bg-gray-950/50">
          <div className="space-y-2">
            <input
              type="text"
              placeholder="Strategy name"
              value={newStrategy.name}
              onChange={e => setNewStrategy({ ...newStrategy, name: e.target.value })}
              className="w-full bg-gray-800 text-white text-xs px-3 py-2 rounded border border-gray-700"
            />
            <div className="flex gap-2">
              <select
                value={newStrategy.type}
                onChange={e => setNewStrategy({ ...newStrategy, type: e.target.value })}
                className="flex-1 bg-gray-800 text-white text-xs px-3 py-2 rounded border border-gray-700"
              >
                {STRATEGY_TYPES.map(s => (
                  <option key={s.type} value={s.type}>{s.name}</option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Symbol"
                value={newStrategy.symbol}
                onChange={e => setNewStrategy({ ...newStrategy, symbol: e.target.value.toUpperCase() })}
                className="flex-1 bg-gray-800 text-white text-xs px-3 py-2 rounded border border-gray-700"
              />
            </div>
            {STRATEGY_TYPES.find(s => s.type === newStrategy.type)?.params.map(p => (
              <div key={p} className="flex gap-2">
                <span className="text-gray-400 text-xs w-20 py-2">{p}</span>
                <input
                  type="number"
                  placeholder={p}
                  value={newStrategy.params[p] || ''}
                  onChange={e => setNewStrategy({
                    ...newStrategy,
                    params: { ...newStrategy.params, [p]: parseFloat(e.target.value) }
                  })}
                  className="flex-1 bg-gray-800 text-white text-xs px-3 py-2 rounded border border-gray-700"
                />
              </div>
            ))}
            <button
              onClick={async () => {
                const req: NewStrategyRequest = {
                  name: newStrategy.name,
                  strategyType: newStrategy.type,
                  symbol: newStrategy.symbol,
                  params: newStrategy.params,
                };
                try {
                  const res = await fetch('/api/strategies/create', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(req),
                  });
                  if (res.ok) setShowCreate(false);
                } catch (err) {
                  console.error('Strategy creation failed:', err);
                }
              }}
              className="w-full bg-green-600 text-white text-xs py-2 rounded font-medium hover:bg-green-700"
            >
              Launch Strategy
            </button>
          </div>
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {strategies.length === 0 ? (
          <div className="text-gray-500 text-sm text-center py-8">
            No strategies running.<br />Create one to get started.
          </div>
        ) : (
          strategies.map((s: WSStrategyPayload) => (
            <div key={s.id} className="bg-gray-800 rounded-lg p-3">
              <div className="flex justify-between items-start mb-2">
                <div>
                  <div className="text-white font-medium text-sm">{s.name}</div>
                  <div className="text-gray-400 text-xs">{s.symbol} · {s.id}</div>
                </div>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                  s.status === 'RUNNING' ? 'bg-green-900 text-green-400' :
                  s.status === 'PAUSED' ? 'bg-yellow-900 text-yellow-400' :
                  'bg-gray-700 text-gray-400'
                }`}>
                  {s.status}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="text-center bg-gray-900 rounded p-1.5">
                  <div className="text-gray-500">PnL</div>
                  <div className={s.pnl >= 0 ? 'text-green-400 font-medium' : 'text-red-400 font-medium'}>
                    {formatPnl(s.pnl)}
                  </div>
                </div>
                <div className="text-center bg-gray-900 rounded p-1.5">
                  <div className="text-gray-500">Trades</div>
                  <div className="text-white font-medium">{s.trades}</div>
                </div>
                <div className="text-center bg-gray-900 rounded p-1.5">
                  <div className="text-gray-500">Win Rate</div>
                  <div className="text-white font-medium">{formatPct(s.winRate * 100)}</div>
                </div>
              </div>
              <div className="flex gap-2 mt-2">
                <button
                  className="flex-1 bg-gray-700 text-white text-xs py-1 rounded hover:bg-gray-600"
                  onClick={async () => {
                    await fetch(`/api/strategies/${s.id}`, {
                      method: 'PUT',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ action: s.status === 'RUNNING' ? 'pause' : 'resume' }),
                    });
                  }}
                >
                  {s.status === 'RUNNING' ? 'Pause' : 'Resume'}
                </button>
                <button
                  className="flex-1 bg-red-900 text-red-400 text-xs py-1 rounded hover:bg-red-800"
                  onClick={async () => {
                    await fetch(`/api/strategies/${s.id}`, {
                      method: 'PUT',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ action: 'stop' }),
                    });
                  }}
                >
                  Stop
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export function PerformancePanel() {
  const { strategies } = useStrategyStore();
  const totalPnL = strategies.reduce((sum: number, s: WSStrategyPayload) => sum + s.pnl, 0);
  const totalTrades = strategies.reduce((sum: number, s: WSStrategyPayload) => sum + s.trades, 0);
  const avgWinRate = strategies.length > 0
    ? strategies.reduce((sum: number, s: WSStrategyPayload) => sum + s.winRate, 0) / strategies.length
    : 0;

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-gray-400 text-xs font-medium uppercase mb-3">Performance</h3>
      <div className="grid grid-cols-3 gap-3">
        <div className="bg-gray-800 rounded p-3 text-center">
          <div className="text-gray-500 text-xs mb-1">Total PnL</div>
          <div className={`text-lg font-bold ${totalPnL >= 0 ? 'text-green-400' : 'text-red-400'}`}>
            {formatPnl(totalPnL)}
          </div>
        </div>
        <div className="bg-gray-800 rounded p-3 text-center">
          <div className="text-gray-500 text-xs mb-1">Total Trades</div>
          <div className="text-lg font-bold text-white">{totalTrades}</div>
        </div>
        <div className="bg-gray-800 rounded p-3 text-center">
          <div className="text-gray-500 text-xs mb-1">Avg Win Rate</div>
          <div className="text-lg font-bold text-white">{formatPct(avgWinRate * 100)}</div>
        </div>
      </div>
    </div>
  );
}