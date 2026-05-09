import React from 'react';
import { useWebSocket, useMarketData } from './hooks/useWebSocket';
import { useMarketStore, useAppStore } from './store';
import { TopBar, StatusBar, Sidebar } from './components/Layout';
import { TickerTape, SymbolSelector, MarketOverview } from './components/Ticker';
import { OrderBook, RecentTrades } from './components/OrderBook';
import { Chart } from './components/Chart';
import { TradePanel, PositionsList, OrderBlotter } from './components/TradePanel';
import { StrategyPanel, PerformancePanel } from './components/StrategyPanel';
import { formatPrice, formatQty } from './utils/format';

export default function App() {
  useWebSocket();
  const { activeTab } = useAppStore();
  const { selectedSymbol, setSelectedSymbol } = useMarketStore();
  const { ticker, orderbook } = useMarketData();

  return (
    <div className="h-screen flex flex-col bg-gray-950 text-white font-sans overflow-hidden">
      <TopBar />
      <TickerTape />

      <div className="flex-1 flex overflow-hidden">
        <Sidebar />

        <div className="flex-1 flex overflow-hidden">
          {activeTab === 'trade' && (
            <>
              <div className="w-48 p-2 border-r border-gray-800 overflow-y-auto bg-gray-900/50">
                <SymbolSelector selected={selectedSymbol} onSelect={setSelectedSymbol} />
                <div className="mt-4">
                  <MarketOverview />
                </div>
              </div>

              <div className="flex-1 flex flex-col p-2 gap-2 overflow-hidden">
                <div className="flex-1 min-h-0">
                  <Chart />
                </div>

                <div className="h-64 flex gap-2">
                  <div className="flex-1 min-w-0">
                    <OrderBook />
                  </div>
                  <div className="w-72 flex flex-col gap-2">
                    <TradePanel symbol={selectedSymbol} />
                  </div>
                </div>

                <div className="h-40">
                  <PositionsList />
                </div>
              </div>

              <div className="w-72 p-2 border-l border-gray-800 overflow-y-auto">
                <div className="mb-2">
                  <RecentTrades />
                </div>
                <div className="mb-2">
                  <PerformancePanel />
                </div>
                <div className="h-64">
                  <StrategyPanel />
                </div>
              </div>
            </>
          )}

          {activeTab === 'chart' && (
            <div className="flex-1 p-2">
              <div className="h-full">
                <Chart />
              </div>
            </div>
          )}

          {activeTab === 'strategies' && (
            <div className="flex-1 flex gap-4 p-4 overflow-y-auto">
              <div className="flex-1">
                <StrategyPanel />
              </div>
              <div className="w-96">
                <PerformancePanel />
                <div className="mt-4">
                  <div className="bg-gray-900 rounded-lg p-4">
                    <h3 className="text-gray-400 text-xs font-medium uppercase mb-3">Quick Stats</h3>
                    <div className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <span className="text-gray-500">Active Strategies</span>
                        <span className="text-white">0</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-500">Total Signals</span>
                        <span className="text-white">0</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-500">Win Rate</span>
                        <span className="text-white">0%</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'orders' && (
            <div className="flex-1 p-4 overflow-y-auto space-y-4">
              <OrderBlotter />
              <PositionsList />
            </div>
          )}
        </div>
      </div>

      <StatusBar />
    </div>
  );
}