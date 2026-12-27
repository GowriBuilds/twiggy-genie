import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import type { Order } from '../types';

const FLOW = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED'];

export function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const load = useCallback(async () => {
    try {
      setOrders(await api.listOrders());
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load orders' });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 8000);
    return () => window.clearInterval(timer);
  }, [load]);

  const handleCancel = async (orderId: number) => {
    setNotice(null);
    try {
      await api.cancelOrder(orderId);
      setNotice({ type: 'success', text: `Order #${orderId} cancelled.` });
      await load();
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Could not cancel order' });
    }
  };

  return (
    <section>
      <div className="between" style={{ marginBottom: '1rem' }}>
        <h2 style={{ margin: 0 }}>Your Orders</h2>
        <button className="btn btn-sm" onClick={load}>Refresh</button>
      </div>

      {notice && <div className={`alert alert-${notice.type}`} style={{ marginBottom: '1rem' }}>{notice.text}</div>}

      {loading ? (
        <p className="muted">Loading orders...</p>
      ) : orders.length === 0 ? (
        <div className="card muted">No orders yet.</div>
      ) : (
        <div className="grid" style={{ gap: '1rem' }}>
          {orders.map((o) => {
            const curIdx = FLOW.indexOf(o.status);
            const canCancel = !['OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'].includes(o.status);
            return (
              <div key={o.id} className="card">
                <div className="between">
                  <div>
                    <strong>Order #{o.id} — {o.restaurant_name || o.restaurant_id}</strong>
                    <div className="muted">
                      ₹{o.total_amount} • ETA {o.estimated_eta_minutes ?? '-'} min • {o.delivery_address || 'City centre'}
                    </div>
                  </div>
                  <div className="row">
                    <span className={`badge ${o.status === 'CANCELLED' ? 'badge-nonveg' : 'badge-open'}`}>
                      {o.status}
                    </span>
                    {canCancel && (
                      <button className="btn btn-danger btn-sm" onClick={() => handleCancel(o.id)}>Cancel</button>
                    )}
                  </div>
                </div>

                <div className="timeline">
                  {o.status === 'CANCELLED' ? (
                    <span className="step cancelled">CANCELLED</span>
                  ) : (
                    FLOW.map((step, idx) => (
                      <span
                        key={step}
                        className={`step ${idx < curIdx ? 'done' : idx === curIdx ? 'current' : ''}`}
                      >
                        {step.replace(/_/g, ' ')}
                      </span>
                    ))
                  )}
                </div>

                <div className="muted" style={{ fontSize: '0.88rem' }}>
                  {o.items.map((i) => `${i.quantity}× ${i.dish_name} (₹${i.line_total})`).join(' • ')}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
