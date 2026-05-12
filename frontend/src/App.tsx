import React from 'react';

type Instrument = {
  symbol: string;
  signal: 'up' | 'down' | 'flat';
  bid: string;
  ask: string;
};

const instruments: Instrument[] = [
  { symbol: 'BTC', signal: 'up', bid: '111,242.56', ask: '111,247.12' },
  { symbol: 'XAU/USD', signal: 'up', bid: '4,242.418', ask: '4,242.578' },
  { symbol: 'AAPL', signal: 'down', bid: '249.76', ask: '249.89' },
  { symbol: 'EUR/USD', signal: 'up', bid: '1.16544', ask: '1.16562' },
  { symbol: 'GBP/USD', signal: 'down', bid: '1.34363', ask: '1.34382' },
  { symbol: 'USD/JPY', signal: 'down', bid: '151.243', ask: '151.251' },
  { symbol: 'USTEC', signal: 'flat', bid: '24,912.89', ask: '24,915.21' },
  { symbol: 'USOIL', signal: 'down', bid: '58.292', ask: '58.318' },
];

const candles = [
  34, 35, 31, 36, 33, 40, 38, 46, 44, 52, 58, 69, 77, 83, 66, 61, 70, 57,
  65, 62, 60, 58, 61, 59, 64, 62, 68, 75, 71, 79, 70, 73, 81, 77, 83, 85,
  78, 87, 91, 83, 80, 88, 93, 90, 75,
];

function ChartGrid() {
  const width = 720;
  const height = 310;
  const step = width / (candles.length - 1);
  const points = candles
    .map((value, index) => {
      const y = height - ((value - 25) / 75) * height;
      return `${index * step},${y}`;
    })
    .join(' ');

  return (
    <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="XAU/USD rising candlestick chart">
      <defs>
        <linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#3380ff" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#3380ff" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 10 }).map((_, index) => (
        <line key={`v-${index}`} x1={index * 80} x2={index * 80} y1="0" y2={height} className="grid-line" />
      ))}
      {Array.from({ length: 8 }).map((_, index) => (
        <line key={`h-${index}`} x1="0" x2={width} y1={index * 44} y2={index * 44} className="grid-line" />
      ))}
      <polygon points={`0,${height} ${points} ${width},${height}`} fill="url(#chartFill)" />
      {candles.map((value, index) => {
        const x = index * step;
        const y = height - ((value - 25) / 75) * height;
        const previous = candles[Math.max(index - 1, 0)];
        const isUp = value >= previous;
        const bodyHeight = 16 + Math.abs(value - previous) * 0.35;
        return (
          <g key={index}>
            <line x1={x} x2={x} y1={y - 15} y2={y + 22} className={isUp ? 'candle-wick up' : 'candle-wick down'} />
            <rect
              x={x - 4}
              y={isUp ? y : y - bodyHeight}
              width="8"
              height={bodyHeight}
              rx="1"
              className={isUp ? 'candle-body up' : 'candle-body down'}
            />
          </g>
        );
      })}
      <polyline points={points} className="chart-line" />
      <text x="676" y="70" className="price-label">4,250.000</text>
      <text x="676" y="188" className="price-label hot">4,242.418</text>
      <line x1="0" x2={width} y1="186" y2="186" className="live-price-line" />
    </svg>
  );
}

function InstrumentRows() {
  return (
    <div className="instrument-list">
      {instruments.map((item) => (
        <div className="instrument-row" key={item.symbol}>
          <span className="drag-handle">::</span>
          <span className="instrument-symbol">{item.symbol}</span>
          <span className={`signal ${item.signal}`}>{item.signal === 'flat' ? '-' : item.signal === 'up' ? '+' : '-'}</span>
          <span className={item.signal === 'down' ? 'number down' : 'number'}>{item.bid}</span>
          <span className={item.signal === 'down' ? 'number down' : 'number'}>{item.ask}</span>
        </div>
      ))}
    </div>
  );
}

function TerminalMockup() {
  return (
    <section className="terminal" aria-label="Trading terminal mockup">
      <div className="terminal-top">
        <div className="brand">exness</div>
        <div className="asset-tabs">
          {['XAU/USD', 'US500', 'BTC', 'EUR/USD'].map((asset, index) => (
            <div className={`asset-tab ${index === 0 ? 'active' : ''}`} key={asset}>
              <span className="asset-dot" />
              {asset}
            </div>
          ))}
          <span className="add-tab">+</span>
        </div>
        <div className="top-actions">
          <span><b>Real</b> Standard</span>
          <strong>0.00 USD</strong>
          <button type="button">Deposit</button>
        </div>
      </div>

      <div className="terminal-main">
        <aside className="instruments">
          <div className="panel-header">
            <span>INSTRUMENTS</span>
            <strong>...</strong>
          </div>
          <div className="search">Search</div>
          <div className="notice">General and chart settings have been moved here</div>
          <div className="table-head">
            <span>Symbol</span>
            <span>Signal</span>
            <span>Bid</span>
            <span>Ask</span>
          </div>
          <InstrumentRows />
        </aside>

        <main className="chart-panel">
          <div className="chart-toolbar">
            <span>+ 1m</span>
            <span>Indicators</span>
            <span>Save</span>
          </div>
          <div className="quote-strip">
            XAUUSD, minutes, 10&nbsp;&nbsp; <b>4,243.300</b> <span>+0.014 (+0.00%)</span>
          </div>
          <div className="compare-toast">
            <span>Add overlay symbol for comparison</span>
            <button type="button">Ok</button>
          </div>
          <ChartGrid />
          <div className="time-axis">
            <span>09:30</span>
            <span>09:45</span>
            <span>10:00</span>
            <span>10:15</span>
            <span>10:30</span>
            <span>10:45</span>
            <span>11:00</span>
            <span>11:15</span>
            <span>11:30</span>
            <span>11:45</span>
          </div>
        </main>

        <aside className="trade-ticket">
          <div className="ticket-title">XAU/USD <span>x</span></div>
          <div className="select-row">Regular form <span>⌄</span></div>
          <div className="sell-buy">
            <div className="sell">
              <small>Sell</small>
              <strong>4,242.<sup>418</sup></strong>
            </div>
            <div className="buy">
              <small>Buy</small>
              <strong>4,242.<sup>578</sup></strong>
            </div>
          </div>
          <div className="split-bar"><span>55%</span><i /><span>45%</span></div>
          <div className="mode-tabs"><button type="button">Market</button><button type="button">Pending</button></div>
          {['Volume', 'Take Profit', 'Stop Loss'].map((label, index) => (
            <label className="field" key={label}>
              <span>{label}</span>
              <div>{index === 0 ? '0.01 Lots' : 'Not set Price'} <b>-</b> <b>+</b></div>
            </label>
          ))}
        </aside>
      </div>

      <div className="terminal-bottom">
        <div className="bottom-tabs"><b>Open</b><span>Pending</span><span>Closed</span></div>
        <div className="empty-state">
          <div className="briefcase">▣</div>
          <span>No open positions</span>
        </div>
      </div>
    </section>
  );
}

export default function App() {
  return (
    <main className="page">
      <div className="top-band" />
      <section className="hero">
        <h1>MT-5 / Exness - Largest trading app</h1>
        <div className="content-grid">
          <ol className="talking-points">
            <li>Lowest layer of APIs</li>
            <li>Backend heavy</li>
            <li>Speed/Latency matters</li>
          </ol>
          <div className="stage">
            <TerminalMockup />
            <div className="speaker-card" aria-label="Presenter video window">
              <div className="speaker-face">
                <span />
              </div>
              <div className="mic-arm" />
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
