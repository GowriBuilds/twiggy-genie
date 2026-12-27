import type {
  Cart,
  Dish,
  Order,
  OrderPreview,
  Restaurant,
  TokenResponse,
  UserProfile,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const TOKEN_KEY = 'twiggy_genie_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || data.error || data.message || msg;
    } catch {
      // ignore parse failure
    }
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; ai_configured: boolean }>('/health'),

  signup: (payload: {
    email: string;
    password: string;
    name?: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget?: number;
  }) =>
    request<TokenResponse>('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    request<TokenResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  getMe: () => request<UserProfile>('/api/auth/me'),

  updateMe: (payload: Partial<UserProfile>) =>
    request<UserProfile>('/api/auth/me', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  rotateMcpToken: () =>
    request<{ mcp_token: string }>('/api/auth/mcp-token/rotate', { method: 'POST' }),

  listRestaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v));
    });
    return request<Restaurant[]>(`/api/restaurants?${qs.toString()}`);
  },

  getMenu: (
    restaurantId: string,
    params: { max_price?: string; spice_min?: string; q?: string; apply_profile?: boolean } = {},
  ) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v));
    });
    return request<Dish[]>(`/api/restaurants/${restaurantId}/menu?${qs.toString()}`);
  },

  getCart: () => request<Cart>('/api/cart'),

  addToCart: (dish_id: string, quantity = 1) =>
    request<Cart>('/api/cart/items', {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity }),
    }),

  updateCartItem: (itemId: number, quantity: number) =>
    request<Cart>(`/api/cart/items/${itemId}`, {
      method: 'PUT',
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (itemId: number) =>
    request<Cart>(`/api/cart/items/${itemId}`, { method: 'DELETE' }),

  clearCart: () => request<Cart>('/api/cart', { method: 'DELETE' }),

  previewOrder: () => request<OrderPreview>('/api/orders/preview', { method: 'POST' }),

  placeOrder: (confirmation_id: string, delivery_address?: string, confirm_high_value = false) =>
    request<Order>('/api/orders', {
      method: 'POST',
      body: JSON.stringify({ confirmation_id, delivery_address, confirm_high_value }),
    }),

  listOrders: () => request<Order[]>('/api/orders'),

  getOrder: (orderId: number) => request<Order>(`/api/orders/${orderId}`),

  cancelOrder: (orderId: number) =>
    request<Order>(`/api/orders/${orderId}/cancel`, { method: 'POST' }),

  clearConversation: () =>
    request<{ status: string }>('/api/agent/conversation', { method: 'DELETE' }),

  async streamChat(
    message: string,
    onEvent: (event: string, data: Record<string, unknown>) => void,
  ): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/api/agent/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Chat request failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let currentEvent = 'message';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const raw of lines) {
        const line = raw.trim();
        if (!line) continue;
        if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          try {
            const payload = JSON.parse(line.slice(5).trim());
            onEvent(currentEvent, payload);
          } catch {
            // skip malformed event
          }
        }
      }
    }
  },
};
