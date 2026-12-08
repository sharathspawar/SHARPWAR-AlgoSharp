/**
 * The one way the UI sends an order. Every order is shown to the user and must be
 * confirmed; nothing is sent with a made-up price or quantity.
 */
import { API_BASE, fmtPrice } from './nse';

export type Side = 'BUY' | 'SELL';

export interface OrderRequest {
  symbol: string;
  side: Side;
  qty: number;
  type: 'MARKET' | 'LIMIT' | 'SL' | 'BRACKET';
  product: string;
  price: number | null; // null for MARKET
  sl: number | null;
  target?: number | null;
}

export type OrderResult = { ok: true; orderId: string } | { ok: false; message: string; cancelled?: boolean };

/** Returns a problem to show the user, or null if the order is well formed. */
export function validateOrder(o: OrderRequest): string | null {
  if (!o.symbol) return 'No symbol selected';
  if (!Number.isInteger(o.qty) || o.qty <= 0) return 'Quantity must be a whole number above 0';
  if (o.type !== 'MARKET' && !(o.price != null && o.price > 0)) return 'Enter a price';
  if (o.sl != null && o.price != null) {
    if (o.side === 'BUY' && o.sl >= o.price) return 'Stop loss must be below the price for a buy';
    if (o.side === 'SELL' && o.sl <= o.price) return 'Stop loss must be above the price for a sell';
  }
  return null;
}

export function describeOrder(o: OrderRequest): string {
  const lines = [
    `${o.side} ${o.qty} × ${o.symbol}`,
    `${o.type} · ${o.product}${o.price != null && o.type !== 'MARKET' ? ` @ ₹${fmtPrice(o.price)}` : ''}`,
  ];
  if (o.sl != null) lines.push(`Stop loss ₹${fmtPrice(o.sl)}`);
  if (o.target != null) lines.push(`Target ₹${fmtPrice(o.target)}`);
  return lines.join('\n');
}

export async function placeOrder(o: OrderRequest, confirmFn: (msg: string) => boolean = window.confirm): Promise<OrderResult> {
  const problem = validateOrder(o);
  if (problem) return { ok: false, message: problem };
  if (!confirmFn(`Send this order?\n\n${describeOrder(o)}`)) return { ok: false, message: 'Cancelled', cancelled: true };
  try {
    const res = await fetch(`${API_BASE}/order/place`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(o),
    });
    const body = await res.json().catch(() => ({}));
    if (res.ok && body.status === 'success') return { ok: true, orderId: body.order_id };
    return { ok: false, message: body.message ?? body.detail ?? `HTTP ${res.status}` };
  } catch {
    return { ok: false, message: 'Could not reach the backend' };
  }
}
