import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { api, getStoredToken, setStoredToken } from '../services/api';
import type { Cart, UserProfile } from '../types';

interface AuthContextValue {
  user: UserProfile | null;
  cart: Cart | null;
  aiConfigured: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (payload: {
    email: string;
    password: string;
    name?: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget?: number;
  }) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  refreshCart: () => Promise<void>;
  setCart: (cart: Cart | null) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [aiConfigured, setAiConfigured] = useState(false);
  const [loading, setLoading] = useState(true);

  const refreshCart = useCallback(async () => {
    if (!getStoredToken()) {
      setCart(null);
      return;
    }
    try {
      setCart(await api.getCart());
    } catch {
      setCart(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!getStoredToken()) {
      setUser(null);
      setCart(null);
      return;
    }
    try {
      const me = await api.getMe();
      setUser(me);
      await refreshCart();
    } catch {
      setStoredToken(null);
      setUser(null);
      setCart(null);
    }
  }, [refreshCart]);

  useEffect(() => {
    (async () => {
      try {
        const h = await api.health();
        setAiConfigured(Boolean(h.ai_configured));
      } catch {
        setAiConfigured(false);
      }
      await refreshUser();
      setLoading(false);
    })();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    setStoredToken(res.access_token);
    await refreshUser();
  };

  const signup = async (payload: {
    email: string;
    password: string;
    name?: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget?: number;
  }) => {
    const res = await api.signup(payload);
    setStoredToken(res.access_token);
    await refreshUser();
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setCart(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        cart,
        aiConfigured,
        loading,
        login,
        signup,
        logout,
        refreshUser,
        refreshCart,
        setCart,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
