import { useAuth } from '../contexts/AuthContext';

export type Page = 'restaurants' | 'chat' | 'cart' | 'orders' | 'profile';

export function Navbar({ page, onNavigate }: { page: Page; onNavigate: (p: Page) => void }) {
  const { user, cart, logout } = useAuth();
  const count = cart?.item_count || 0;

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button className="brand" onClick={() => onNavigate('restaurants')}>
          <span aria-hidden="true">🍛</span> Twiggy Genie
        </button>

        <nav className="nav-links" aria-label="Main navigation">
          <button
            className={`nav-btn ${page === 'restaurants' ? 'active' : ''}`}
            onClick={() => onNavigate('restaurants')}
          >
            Discover
          </button>
          <button
            className={`nav-btn ${page === 'chat' ? 'active' : ''}`}
            onClick={() => onNavigate('chat')}
          >
            Genie AI
          </button>
          <button
            className={`nav-btn ${page === 'cart' ? 'active' : ''}`}
            onClick={() => onNavigate('cart')}
          >
            Cart {count > 0 && <span className="badge badge-accent">{count}</span>}
          </button>
          <button
            className={`nav-btn ${page === 'orders' ? 'active' : ''}`}
            onClick={() => onNavigate('orders')}
          >
            Orders
          </button>
          <button
            className={`nav-btn ${page === 'profile' ? 'active' : ''}`}
            onClick={() => onNavigate('profile')}
          >
            {user?.city || 'Profile'} ({user?.diet || 'nonveg'})
          </button>
          <button className="nav-btn" onClick={logout}>
            Logout
          </button>
        </nav>
      </div>
    </header>
  );
}
