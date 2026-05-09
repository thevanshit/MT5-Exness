import React from 'react';
import { useAppStore } from '../store';
import { useBalance } from '../hooks/useWebSocket';
import { formatPrice } from '../utils/format';

export function TopBar() {
  const { wsConnected } = useAppStore();
  const balance = useBalance();

  const totalEquity = Object.entries(balance).reduce((sum, [_, b]) => {
    if (['USDT', 'BUSD', 'BTC'].includes(_)) {
      return sum + b.free + b.locked;
    }
    return sum;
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
  return (
    <div className="h-6 bg-gray-950 border-t border-gray-800 flex items-center justify-between px-4 text-xs text-gray-500">
      <div className="flex gap-4">
        <span>Binance Spot</span>
        <span>Latency: 12ms</span>
        <span>Orders: 0</span>
        <span>Strategies: 0</span>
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
    { id: 'trade', label: 'Trade', icon: '📈' },
    { id: 'chart', label: 'Chart', icon: '📊' },
    { id: 'strategies', label: 'Strategies', icon: '⚡' },
    { id: 'orders', label: 'Orders', icon: '📋' },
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
          <span className="text-base">{tab.icon}</span>
          <span>{tab.label}</span>
        </button>
      ))}
    </div>
  );
}