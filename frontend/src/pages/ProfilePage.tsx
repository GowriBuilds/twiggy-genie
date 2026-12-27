import { FormEvent, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { ALLERGENS, CITIES, DIETS } from '../types';

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [name, setName] = useState(user?.name || '');
  const [city, setCity] = useState(user?.city || 'Bengaluru');
  const [diet, setDiet] = useState(user?.diet || 'nonveg');
  const [allergens, setAllergens] = useState<string[]>(user?.allergens || []);
  const [budget, setBudget] = useState(user?.default_budget ? String(user.default_budget) : '');
  const [address, setAddress] = useState(user?.address_text || '');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      await api.updateMe({
        name: name || undefined,
        city,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
        address_text: address || undefined,
      });
      await refreshUser();
      setNotice({ type: 'success', text: 'Profile updated.' });
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Update failed' });
    } finally {
      setBusy(false);
    }
  };

  const handleRotate = async () => {
    setNotice(null);
    try {
      await api.rotateMcpToken();
      await refreshUser();
      setNotice({ type: 'success', text: 'MCP bearer token rotated.' });
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Rotation failed' });
    }
  };

  const copyToken = async () => {
    if (!user?.mcp_token) return;
    await navigator.clipboard.writeText(user.mcp_token);
    setNotice({ type: 'success', text: 'MCP bearer token copied.' });
  };

  return (
    <section className="grid" style={{ gap: '1rem', maxWidth: 680 }}>
      <div className="card">
        <h2 style={{ marginTop: 0 }}>Profile &amp; Safety Guardrails</h2>
        <p className="muted" style={{ marginTop: 0 }}>{user?.email}</p>
        {notice && <div className={`alert alert-${notice.type}`} style={{ marginBottom: '0.85rem' }}>{notice.text}</div>}

        <form onSubmit={handleSave} className="grid">
          <div className="field">
            <label htmlFor="p-name">Name</label>
            <input id="p-name" className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="row">
            <div className="field" style={{ flex: 1 }}>
              <label htmlFor="p-city">City</label>
              <select id="p-city" className="select" value={city} onChange={(e) => setCity(e.target.value)}>
                {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field" style={{ flex: 1 }}>
              <label htmlFor="p-diet">Diet</label>
              <select id="p-diet" className="select" value={diet} onChange={(e) => setDiet(e.target.value)}>
                {DIETS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
          </div>
          <div className="field">
            <label>Blocked Allergens</label>
            <div className="row">
              {ALLERGENS.map((a) => (
                <button
                  type="button"
                  key={a}
                  className={`chip ${allergens.includes(a) ? 'selected' : ''}`}
                  onClick={() => toggleAllergen(a)}
                >
                  {a}
                </button>
              ))}
            </div>
          </div>
          <div className="field">
            <label htmlFor="p-budget">Default Budget (₹)</label>
            <input id="p-budget" className="input" type="number" min={50} value={budget} onChange={(e) => setBudget(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="p-addr">Delivery Address</label>
            <input id="p-addr" className="input" value={address} onChange={(e) => setAddress(e.target.value)} />
          </div>
          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? 'Saving...' : 'Save Preferences'}
          </button>
        </form>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>MCP Bearer Token</h3>
        <p className="muted" style={{ marginTop: 0 }}>
          Connect external MCP clients to <code>POST /mcp</code> using <code>Authorization: Bearer &lt;token&gt;</code>.
        </p>
        <div className="card mono" style={{ background: 'var(--surface-alt)', marginBottom: '0.75rem' }}>
          {user?.mcp_token || 'No token issued'}
        </div>
        <div className="row">
          <button className="btn btn-sm" onClick={copyToken}>Copy Token</button>
          <button className="btn btn-danger btn-sm" onClick={handleRotate}>Rotate Token</button>
        </div>
      </div>
    </section>
  );
}
