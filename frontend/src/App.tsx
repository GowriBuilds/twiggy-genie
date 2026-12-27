import { useState } from 'react';
import { Navbar } from './components/Navbar';
import type { Page } from './components/Navbar';
import { useAuth } from './contexts/AuthContext';
import { AuthPage } from './pages/AuthPage';
import { CartPage } from './pages/CartPage';
import { ChatPage } from './pages/ChatPage';
import { OrdersPage } from './pages/OrdersPage';
import { ProfilePage } from './pages/ProfilePage';
import { RestaurantsPage } from './pages/RestaurantsPage';

export default function App() {
  const { user, loading } = useAuth();
  const [page, setPage] = useState<Page>('restaurants');

  if (loading) {
    return (
      <div className="auth-wrap">
        <p className="muted">Loading Twiggy Genie...</p>
      </div>
    );
  }

  if (!user) return <AuthPage />;

  return (
    <div className="app-shell">
      <Navbar page={page} onNavigate={setPage} />
      <main className="container">
        {page === 'restaurants' && <RestaurantsPage />}
        {page === 'chat' && <ChatPage />}
        {page === 'cart' && <CartPage onOrderPlaced={() => setPage('orders')} />}
        {page === 'orders' && <OrdersPage />}
        {page === 'profile' && <ProfilePage />}
      </main>
    </div>
  );
}
