import React, { useEffect, useRef } from 'react';
import { createChart, IChartApi, ISeriesApi, CandlestickData, Time } from 'lightweight-charts';
import { useMarketData } from '../hooks/useWebSocket';
import { useMarketStore } from '../store';
import { formatPrice, formatQty } from '../utils/format';

const TIMEFRAMES = ['1m', '5m', '15m', '1h', '4h', '1d', '1w'];

export function Chart() {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<'Histogram'> | null>(null);

  const { candles } = useMarketData();
  const { selectedSymbol, selectedTimeframe, setSelectedTimeframe } = useMarketStore();

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { color: '#1a1a1a' },
        textColor: '#9ca3af',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: '#1f2937' },
        horzLines: { color: '#1f2937' },
      },
      crosshair: {
        mode: 1,
        vertLine: { color: '#4b5563', style: 2 },
        horzLine: { color: '#4b5563', style: 2 },
      },
      rightPriceScale: {
        borderColor: '#374151',
        scaleMargins: { top: 0.1, bottom: 0.2 },
      },
      timeScale: {
        borderColor: '#374151',
        timeVisible: true,
        secondsVisible: false,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#22c55e',
      downColor: '#ef4444',
      borderUpColor: '#22c55e',
      borderDownColor: '#ef4444',
      wickUpColor: '#22c55e',
      wickDownColor: '#ef4444',
    });

    const volumeSeries = chart.addHistogramSeries({
      color: '#26a69a',
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
    });

    chart.priceScale('volume').applyOptions({
      scaleMargins: { top: 0.85, bottom: 0 },
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
        });
      }
    };

    window.addEventListener('resize', handleResize);
    handleResize();

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, []);

  useEffect(() => {
    const tfMap: Record<string, string> = {
      '1m': '1m', '5m': '5m', '15m': '15m', '1h': '1h', '4h': '4h', '1d': '1d', '1w': '1w',
    };
    fetch(`/api/klines?symbol=${selectedSymbol}&tf=${tfMap[selectedTimeframe] || '1m'}&limit=500`)
      .then(r => r.json())
      .then(data => {
        if (Array.isArray(data)) {
          const mapped = data.map((k: number[]) => ({
            time: Math.floor(k[0] / 1000) as Time,
            open: k[1],
            high: k[2],
            low: k[3],
            close: k[4],
            volume: k[5],
          }));
          candleSeriesRef.current?.setData(mapped);
          volumeSeriesRef.current?.setData(mapped.map(c => ({
            time: c.time,
            value: c.volume,
            color: c.close >= c.open ? 'rgba(34, 197, 94, 0.5)' : 'rgba(239, 68, 68, 0.5)',
          })));
        }
      })
      .catch(() => {});
  }, [selectedSymbol, selectedTimeframe]);

  useEffect(() => {
    if (!candleSeriesRef.current || !volumeSeriesRef.current || candles.length === 0) return;

    const candleData: CandlestickData[] = candles.map(c => ({
      time: (c.time / 1000) as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));

    const volumeData = candles.map(c => ({
      time: (c.time / 1000) as Time,
      value: c.volume,
      color: c.close >= c.open ? 'rgba(34, 197, 94, 0.5)' : 'rgba(239, 68, 68, 0.5)',
    }));

    candleSeriesRef.current.setData(candleData);
    volumeSeriesRef.current.setData(volumeData);
  }, [candles]);

  return (
    <div className="flex flex-col h-full bg-gray-900 rounded-lg overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2 border-b border-gray-800">
        <div className="flex items-center gap-3">
          <span className="text-white font-semibold">{selectedSymbol}</span>
          {candles.length > 0 && (
            <>
              <span className="text-white font-bold">{formatPrice(candles[candles.length - 1]?.close)}</span>
              <span className={candles[candles.length - 1]?.close >= candles[candles.length - 2]?.close ? 'text-green-400 text-xs' : 'text-red-400 text-xs'}>
                {candles.length > 1 ? (
                  ((candles[candles.length - 1].close - candles[candles.length - 2].close) / candles[candles.length - 2].close * 100).toFixed(2) + '%'
                ) : '0.00%'}
              </span>
            </>
          )}
        </div>

        <div className="flex gap-1">
          {TIMEFRAMES.map(tf => (
            <button
              key={tf}
              onClick={() => setSelectedTimeframe(tf)}
              className={`px-2 py-1 text-xs rounded ${
                selectedTimeframe === tf ? 'bg-blue-600 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>
      </div>

      <div ref={chartContainerRef} className="flex-1" />

      <div className="flex gap-4 px-4 py-2 border-t border-gray-800 text-xs">
        <span className="text-gray-500">O: <span className="text-gray-300">{formatPrice(candles[candles.length-1]?.open)}</span></span>
        <span className="text-gray-500">H: <span className="text-gray-300">{formatPrice(candles[candles.length-1]?.high)}</span></span>
        <span className="text-gray-500">L: <span className="text-gray-300">{formatPrice(candles[candles.length-1]?.low)}</span></span>
        <span className="text-gray-500">C: <span className="text-gray-300">{formatPrice(candles[candles.length-1]?.close)}</span></span>
        <span className="text-gray-500">Vol: <span className="text-gray-300">{formatQty(candles[candles.length-1]?.volume)}</span></span>
      </div>
    </div>
  );
}