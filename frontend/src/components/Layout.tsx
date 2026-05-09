import React from 'react';
import { useAppStore, useOrderStore, useStrategyStore } from '../store';
import { useBalance } from '../hooks/useWebSocket';
import { formatPrice } from '../utils/format';

export function TopBar() {
  const { wsConnected } = useAppStore();
  const balance = useBalance();

  const totalEquity = Object.values(balance).reduce((sum, b) => {
    return sum + (b.free || 0) + (b.locked || 0);
  }, 0);

  return (
    <div className="h-12 bg-gray-900 border-b border-gray-800 flex items-center justify-between px-4">
      <div className="flex items-center gap-3">
        <div className="text-blue-400 font-bold text-lg tracking-tight">EXNESS</div>
        <div className="text-xs text-gray-500">Trading Terminal v1.0</div>
      </div>

      <div className="flex items-center gap-6">
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-green-500' : 'bg-red-500'}`} />
          <span className="text-xs text-gray-400">{wsConnected ? 'Connected' : 'Disconnected'}</span>
        </div>

        <div className="text-xs">
          <span className="text-gray-500">Equity: </span>
          <span className="text-white font-medium">{formatPrice(totalEquity)} USDT</span>
        </div>

        <div className="text-xs">
          <span className="text-gray-500">Time: </span>
          <span className="text-gray-300">{new Date().toLocaleTimeString()}</span>
        </div>
      </div>
    </div>
  );
}

export function StatusBar() {
  const orders = useOrderStore(state => state.orders);
  const positions = useOrderStore(state => state.positions);
  const strategies = useStrategyStore(state => state.strategies);
  const openOrders = orders.filter(o => o.status === 'NEW' || o.status === 'PARTIALLY_FILLED').length;
  const openPositions = Object.keys(positions).length;
  const activeStrategies = strategies.filter(s => s.status === 'RUNNING').length;

  return (
    <div className="h-6 bg-gray-950 border-t border-gray-800 flex items-center justify-between px-4 text-xs text-gray-500">
      <div className="flex gap-4">
        <span>Binance Spot</span>
        <span>Orders: {openOrders}</span>
        <span>Positions: {openPositions}</span>
        <span>Strategies: {activeStrategies}</span>
      </div>
      <div className="flex gap-4">
        <span>MT5-Exness Terminal</span>
        <span>Go + React</span>
      </div>
    </div>
  );
}

export function Sidebar() {
  const { activeTab, setActiveTab } = useAppStore();

  const tabs = [
    { id: 'trade', label: 'Trade', icon: 'T' },
    { id: 'chart', label: 'Chart', icon: 'C' },
    { id: 'strategies', label: 'Strategies', icon: 'S' },
    { id: 'orders', label: 'Orders', icon: 'O' },
  ];

  return (
    <div className="w-14 bg-gray-900 border-r border-gray-800 flex flex-col items-center py-3 gap-2">
      {tabs.map(tab => (
        <button
          key={tab.id}
          onClick={() => setActiveTab(tab.id)}
          className={`w-10 h-10 rounded-lg flex flex-col items-center justify-center text-xs transition-colors ${
            activeTab === tab.id
              ? 'bg-blue-600 text-white'
              : 'text-gray-500 hover:bg-gray-800 hover:text-gray-300'
          }`}
        >
          <span className="text-sm font-bold">{tab.icon}</span>
          <span>{tab.label}</span>
        </button>
      ))}
    </div>
  );
}