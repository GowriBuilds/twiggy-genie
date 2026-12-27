import { FormEvent, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { ALLERGENS, CITIES, DIETS } from '../types';

export function AuthPage() {
  const { login, signup } = useAuth();
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [city, setCity] = useState<string>('Bengaluru');
  const [diet, setDiet] = useState<string>('veg');
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState<string>('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await signup({
          email,
          password,
          name: name || undefined,
          city,
          diet,
          allergens,
          default_budget: budget ? Number(budget) : undefined,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-wrap">
      <div className="card auth-card">
        <h1 style={{ margin: '0 0 0.25rem', color: 'var(--accent)' }}>Twiggy Genie</h1>
        <p className="muted" style={{ marginTop: 0 }}>
          AI-powered food ordering with MCP safety guardrails.
        </p>

        <div className="row" style={{ marginBottom: '1rem' }}>
          <button
            type="button"
            className={`btn ${mode === 'login' ? 'btn-primary' : ''}`}
            onClick={() => { setMode('login'); setError(''); }}
          >
            Login
          </button>
          <button
            type="button"
            className={`btn ${mode === 'signup' ? 'btn-primary' : ''}`}
            onClick={() => { setMode('signup'); setError(''); }}
          >
            Create Account
          </button>
        </div>

        {error && <div className="alert alert-error" style={{ marginBottom: '0.85rem' }}>{error}</div>}

        <form onSubmit={handleSubmit} className="grid">
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="password">Password</label>
            <input id="password" className="input" type="password" required minLength={mode === 'signup' ? 8 : 1} value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>

          {mode === 'signup' && (
            <>
              <div className="field">
                <label htmlFor="name">Name (optional)</label>
                <input id="name" className="input" value={name} onChange={(e) => setName(e.target.value)} />
              </div>
              <div className="row">
                <div className="field" style={{ flex: 1 }}>
                  <label htmlFor="city">City</label>
                  <select id="city" className="select" value={city} onChange={(e) => setCity(e.target.value)}>
                    {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div className="field" style={{ flex: 1 }}>
                  <label htmlFor="diet">Diet</label>
                  <select id="diet" className="select" value={diet} onChange={(e) => setDiet(e.target.value)}>
                    {DIETS.map((d) => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>
              </div>
              <div className="field">
                <label>Allergens to block</label>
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
                <label htmlFor="budget">Default budget ₹ (optional)</label>
                <input id="budget" className="input" type="number" min={50} value={budget} onChange={(e) => setBudget(e.target.value)} />
              </div>
            </>
          )}

          <button className="btn btn-primary" disabled={busy} type="submit">
            {busy ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Sign Up'}
          </button>
        </form>
      </div>
    </div>
  );
}
