export interface UserProfile {
  user_id: number;
  email: string;
  name?: string | null;
  city?: string | null;
  diet?: string | null;
  allergens: string[];
  default_budget?: number | null;
  address_text?: string | null;
  address_lat?: number | null;
  address_lng?: number | null;
  mcp_token?: string | null;
}

export interface TokenResponse {
  user_id: number;
  email: string;
  access_token: string;
  token_type: string;
  mcp_token?: string | null;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description?: string | null;
  lat?: number | null;
  lng?: number | null;
  rating?: number | null;
  open_hours?: string | null;
  is_open: boolean;
  price_band?: number | null;
  estimated_distance_km?: number | null;
  estimated_travel_minutes?: number | null;
  estimated_eta_minutes?: number | null;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg' | string;
  jain_friendly: boolean;
  spice_level?: number | null;
  allergens: string[];
  price: number;
  prep_minutes?: number | null;
  rating?: number | null;
}

export interface CartItem {
  id: number;
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Cart {
  id: number;
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  items: CartItem[];
  total: number;
  item_count: number;
}

export interface OrderPreview {
  confirmation_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  total: number;
  estimated_prep_minutes: number;
  estimated_distance_km: number;
  estimated_travel_minutes: number;
  estimated_eta_minutes: number;
  delivery_address?: string | null;
  requires_extra_confirmation: boolean;
  warning?: string | null;
  expires_at: string;
}

export interface OrderStatusHistoryItem {
  status: string;
  changed_at: string;
  note?: string | null;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Order {
  id: number;
  user_id: number;
  restaurant_id: string;
  restaurant_name?: string | null;
  status: string;
  total_amount: number;
  delivery_address?: string | null;
  estimated_prep_minutes?: number | null;
  estimated_distance_km?: number | null;
  estimated_travel_minutes?: number | null;
  estimated_eta_minutes?: number | null;
  placed_at: string;
  updated_at: string;
  items: OrderItem[];
  status_history: OrderStatusHistoryItem[];
}

export interface ToolActivity {
  tool: string;
  arguments?: Record<string, unknown>;
  result?: unknown;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'error';
  content: string;
  tools?: ToolActivity[];
}

export const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'] as const;
export const DIETS = ['veg', 'jain', 'eggetarian', 'nonveg'] as const;
export const ALLERGENS = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut'] as const;
