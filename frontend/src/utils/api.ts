const API_BASE = '';

export async function apiGetBalance() {
  const res = await fetch(`${API_BASE}/api/balance`);
  return res.json();
}

export async function apiGetPositions() {
  const res = await fetch(`${API_BASE}/api/positions`);
  return res.json();
}

export async function apiListOrders() {
  const res = await fetch(`${API_BASE}/api/orders`);
  return res.json();
}

export async function apiPlaceOrder(order: {
  symbol: string;
  side: string;
  type: string;
  qty: number;
  price: number;
  stopPrice: number;
}) {
  const res = await fetch(`${API_BASE}/api/orders/place`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(order),
  });
  return res.json();
}

export async function apiCancelOrder(symbol: string, clientOrderId: string) {
  const res = await fetch(`${API_BASE}/api/orders/cancel`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ symbol, clientOrderId }),
  });
  return res.json();
}

export async function apiListStrategies() {
  const res = await fetch(`${API_BASE}/api/strategies`);
  return res.json();
}

export async function apiCreateStrategy(strategy: {
  name: string;
  type: string;
  symbol: string;
  params: Record<string, number>;
}) {
  const res = await fetch(`${API_BASE}/api/strategies/create`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(strategy),
  });
  return res.json();
}

export async function apiStrategyAction(id: string, action: string) {
  const res = await fetch(`${API_BASE}/api/strategies/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action }),
  });
  return res.json();
}

export async function apiGetKlines(symbol: string, tf: string, limit: number = 500) {
  const res = await fetch(`${API_BASE}/api/klines?symbol=${symbol}&tf=${tf}&limit=${limit}`);
  return res.json();
}