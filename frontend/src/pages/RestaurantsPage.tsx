import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { CITIES } from '../types';
import type { Dish, Restaurant } from '../types';

export function RestaurantsPage() {
  const { user, setCart } = useAuth();
  const [city, setCity] = useState(user?.city || 'Bengaluru');
  const [cuisine, setCuisine] = useState('');
  const [openOnly, setOpenOnly] = useState(false);
  const [query, setQuery] = useState('');
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [selected, setSelected] = useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Dish[]>([]);
  const [applyProfile, setApplyProfile] = useState(true);
  const [maxPrice, setMaxPrice] = useState('');
  const [dishQuery, setDishQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadRestaurants = useCallback(async () => {
    setLoading(true);
    setNotice(null);
    try {
      const data = await api.listRestaurants({
        city,
        cuisine: cuisine || undefined,
        is_open: openOnly ? true : undefined,
        q: query || undefined,
        limit: 50,
      });
      setRestaurants(data);
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load restaurants' });
    } finally {
      setLoading(false);
    }
  }, [city, cuisine, openOnly, query]);

  const loadMenu = useCallback(async (rest: Restaurant) => {
    setSelected(rest);
    setLoading(true);
    setNotice(null);
    try {
      const data = await api.getMenu(rest.id, {
        apply_profile: applyProfile,
        max_price: maxPrice || undefined,
        q: dishQuery || undefined,
      });
      setMenu(data);
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Failed to load menu' });
    } finally {
      setLoading(false);
    }
  }, [applyProfile, maxPrice, dishQuery]);

  useEffect(() => {
    if (!selected) loadRestaurants();
  }, [loadRestaurants, selected]);

  useEffect(() => {
    if (selected) loadMenu(selected);
  }, [selected, applyProfile, maxPrice, dishQuery, loadMenu]);

  const handleAdd = async (dish: Dish) => {
    setNotice(null);
    try {
      const updated = await api.addToCart(dish.id, 1);
      setCart(updated);
      setNotice({ type: 'success', text: `Added ${dish.name} (₹${dish.price}) to cart.` });
    } catch (err) {
      setNotice({ type: 'error', text: err instanceof Error ? err.message : 'Could not add item' });
    }
  };

  if (selected) {
    return (
      <section>
        <div className="between" style={{ marginBottom: '1rem' }}>
          <button className="btn" onClick={() => { setSelected(null); setNotice(null); }}>
            ← Back to restaurants
          </button>
          <span className={`badge ${selected.is_open ? 'badge-open' : 'badge-closed'}`}>
            {selected.is_open ? `Open • ${selected.open_hours || ''}` : 'Closed'}
          </span>
        </div>

        <div className="card" style={{ marginBottom: '1rem' }}>
          <div className="between">
            <div>
              <h2 style={{ margin: 0 }}>{selected.name}</h2>
              <p className="muted" style={{ margin: '0.2rem 0' }}>
                {selected.cuisine} • {selected.city} • ★ {selected.rating ?? '-'} • Est. {selected.estimated_eta_minutes ?? '-'} min ({selected.estimated_distance_km ?? '-'} km)
              </p>
              {selected.description && (
                <p className="muted" style={{ margin: '0.4rem 0 0', fontSize: '0.82rem' }}>
                  <em>Listed description (untrusted restaurant data):</em> {selected.description}
                </p>
              )}
            </div>
            <span className="mono muted">{selected.id}</span>
          </div>
        </div>

        <div className="filters-bar">
          <div className="field">
            <label htmlFor="dish-q">Search dish</label>
            <input id="dish-q" className="input" placeholder="Dosa, Biryani..." value={dishQuery} onChange={(e) => setDishQuery(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="max-price">Max price (₹)</label>
            <input id="max-price" className="input" type="number" min={50} placeholder="e.g. 350" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} />
          </div>
          <label className="row" style={{ cursor: 'pointer', paddingBottom: '0.5rem' }}>
            <input type="checkbox" checked={applyProfile} onChange={(e) => setApplyProfile(e.target.checked)} />
            <span>Filter by my diet ({user?.diet}) &amp; allergens</span>
          </label>
        </div>

        {notice && <div className={`alert alert-${notice.type}`} style={{ marginBottom: '1rem' }}>{notice.text}</div>}

        {loading ? (
          <p className="muted">Loading menu...</p>
        ) : menu.length === 0 ? (
          <div className="card muted">No dishes match these filters.</div>
        ) : (
          <div className="grid grid-2">
            {menu.map((d) => (
              <div key={d.id} className="card between">
                <div>
                  <div className="row">
                    <strong>{d.name}</strong>
                    <span className={`badge badge-${d.veg_type}`}>{d.veg_type}</span>
                    {d.jain_friendly && <span className="badge badge-jain">jain</span>}
                  </div>
                  <p className="muted" style={{ margin: '0.35rem 0' }}>
                    ₹{d.price} • {d.prep_minutes ?? 15} min prep • Spice {d.spice_level ?? 0}/5 • ★ {d.rating ?? '-'}
                  </p>
                  {d.allergens.length > 0 && (
                    <div className="row">
                      {d.allergens.map((a) => (
                        <span key={a} className="badge badge-allergen">contains {a}</span>
                      ))}
                    </div>
                  )}
                </div>
                <button
                  className="btn btn-primary btn-sm"
                  disabled={!selected.is_open}
                  onClick={() => handleAdd(d)}
                  title={!selected.is_open ? 'Restaurant is closed' : 'Add to cart'}
                >
                  {selected.is_open ? '+ Add' : 'Closed'}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    );
  }

  return (
    <section>
      <div className="between" style={{ marginBottom: '0.5rem' }}>
        <h2 style={{ margin: 0 }}>Discover Restaurants</h2>
        <span className="muted">{restaurants.length} found</span>
      </div>

      <div className="filters-bar">
        <div className="field">
          <label htmlFor="f-city">City</label>
          <select id="f-city" className="select" value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">All cities</option>
            {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="f-cuisine">Cuisine</label>
          <input id="f-cuisine" className="input" placeholder="South Indian, Biryani..." value={cuisine} onChange={(e) => setCuisine(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="f-q">Search</label>
          <input id="f-q" className="input" placeholder="Restaurant name..." value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <label className="row" style={{ cursor: 'pointer', paddingBottom: '0.5rem' }}>
          <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />
          <span>Open only</span>
        </label>
      </div>

      {notice && <div className={`alert alert-${notice.type}`} style={{ marginBottom: '1rem' }}>{notice.text}</div>}

      {loading ? (
        <p className="muted">Loading restaurants...</p>
      ) : (
        <div className="grid grid-3">
          {restaurants.map((r) => (
            <button
              key={r.id}
              className="card"
              style={{ textAlign: 'left', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}
              onClick={() => loadMenu(r)}
            >
              <div className="between" style={{ width: '100%' }}>
                <strong>{r.name}</strong>
                <span className={`badge ${r.is_open ? 'badge-open' : 'badge-closed'}`}>
                  {r.is_open ? 'Open' : 'Closed'}
                </span>
              </div>
              <span className="muted">{r.cuisine} • {r.city}</span>
              <div className="row muted" style={{ fontSize: '0.85rem' }}>
                <span>★ {r.rating ?? '-'}</span>
                <span>•</span>
                <span>{'₹'.repeat(r.price_band || 2)}</span>
                <span>•</span>
                <span>{r.estimated_eta_minutes ?? '-'} min</span>
                <span>•</span>
                <span>{r.id}</span>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
