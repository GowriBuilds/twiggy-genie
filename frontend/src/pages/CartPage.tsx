import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import type { OrderPreview } from '../types';

export function CartPage({ onOrderPlaced }: { onOrderPlaced: () => void }) {
  const { cart, setCart, user } = useAuth();
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [address, setAddress] = useState(user?.address_text || '');
  const [highValueAck, setHighValueAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const items = cart?.items || [];

  const updateQty = async (itemId: number, qty: number) => {
    setNotice(null);
    setPreview(null);
    setHighValueAck(false);
    try {
      setCart(await api.updateCartItem(itemId, qty));
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Failed to update cart' });
    }
  };

  const remove = async (itemId: number) => {
    setNotice(null);
    setPreview(null);
    setHighValueAck(false);
    try {
      setCart(await api.removeCartItem(itemId));
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Failed to remove item' });
    }
  };

  const handleClear = async () => {
    setPreview(null);
    setHighValueAck(false);
    setCart(await api.clearCart());
  };

  const handlePreview = async () => {
    setBusy(true);
    setNotice(null);
    setHighValueAck(false);
    try {
      setPreview(await api.previewOrder());
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Preview failed' });
    } finally {
      setBusy(false);
    }
  };

  const handlePlace = async () => {
    if (!preview) return;
    setBusy(true);
    setNotice(null);
    try {
      const order = await api.placeOrder(
        preview.confirmation_id,
        address || undefined,
        preview.requires_extra_confirmation ? highValueAck : false,
      );
      setPreview(null);
      setCart(await api.getCart());
      setNotice({ type: 'success', text: `Order #${order.id} placed! ETA ~${order.estimated_eta_minutes} min.` });
      onOrderPlaced();
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Order placement failed' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <div className="between" style={{ marginBottom: '1rem' }}>
        <h2 style={{ margin: 0 }}>Your Cart</h2>
        {items.length > 0 && (
          <button className="btn btn-sm" onClick={handleClear}>Clear Cart</button>
        )}
      </div>

      {notice && <div className={`alert alert-${notice.type}`} style={{ marginBottom: '1rem' }}>{notice.text}</div>}

      {items.length === 0 ? (
        <div className="card muted">Your cart is empty. Browse restaurants or ask Twiggy Genie to build an order.</div>
      ) : (
        <div className="grid" style={{ gap: '1rem' }}>
          <div className="card">
            <p className="muted" style={{ marginTop: 0 }}>
              Restaurant: <strong>{cart?.restaurant_name || cart?.restaurant_id}</strong>
            </p>
            {items.map((item) => (
              <div key={item.id} className="between" style={{ padding: '0.6rem 0', borderTop: '1px solid var(--border)' }}>
                <div>
                  <strong>{item.dish_name}</strong>
                  <div className="muted">₹{item.unit_price} each</div>
                </div>
                <div className="row">
                  <button className="btn btn-sm" onClick={() => updateQty(item.id, item.quantity - 1)}>-</button>
                  <span><strong>{item.quantity}</strong></span>
                  <button className="btn btn-sm" onClick={() => updateQty(item.id, item.quantity + 1)}>+</button>
                  <span style={{ minWidth: 64, textAlign: 'right' }}><strong>₹{item.line_total}</strong></span>
                  <button className="btn btn-danger btn-sm" onClick={() => remove(item.id)}>Remove</button>
                </div>
              </div>
            ))}
            <hr className="divider" />
            <div className="between">
              <strong>Total</strong>
              <strong style={{ fontSize: '1.15rem' }}>₹{cart?.total || 0}</strong>
            </div>
            {!preview && (
              <div style={{ marginTop: '1rem' }}>
                <button className="btn btn-primary" disabled={busy} onClick={handlePreview}>
                  {busy ? 'Generating preview...' : 'Preview Order & ETA'}
                </button>
              </div>
            )}
          </div>

          {preview && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Confirm Your Order</h3>
              <p className="muted" style={{ margin: '0.25rem 0' }}>
                ETA: <strong>{preview.estimated_eta_minutes} min</strong> ({preview.estimated_prep_minutes}m prep + {preview.estimated_travel_minutes}m travel, {preview.estimated_distance_km} km)
              </p>
              <p className="muted mono" style={{ margin: '0.25rem 0 0.75rem' }}>
                Confirmation ID: {preview.confirmation_id}
              </p>

              {preview.warning && (
                <div className="alert alert-warning" style={{ marginBottom: '0.85rem' }}>{preview.warning}</div>
              )}

              <div className="field" style={{ marginBottom: '0.85rem' }}>
                <label htmlFor="del-addr">Delivery Address (optional)</label>
                <input id="del-addr" className="input" placeholder={`${user?.city || 'Bengaluru'} city centre fallback`} value={address} onChange={(e) => setAddress(e.target.value)} />
              </div>

              {preview.requires_extra_confirmation && (
                <label className="row" style={{ marginBottom: '0.85rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={highValueAck} onChange={(e) => setHighValueAck(e.target.checked)} />
                  <span><strong>I explicitly confirm this high-value order of ₹{preview.total} (&gt; ₹2,000).</strong></span>
                </label>
              )}

              <div className="row">
                <button
                  className="btn btn-primary"
                  disabled={busy || (preview.requires_extra_confirmation && !highValueAck)}
                  onClick={handlePlace}
                >
                  {busy ? 'Placing order...' : `Place Order (₹${preview.total})`}
                </button>
                <button className="btn" onClick={() => setPreview(null)}>Cancel Preview</button>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
