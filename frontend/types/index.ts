export interface UserProfile {
  id: string;
  name: string;
  email: string;
  city: string;
  address: string;
  latitude?: number | null;
  longitude?: number | null;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  default_budget?: number | null;
  created_at: string;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  veg_type: string;
  is_jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  preparation_time: number;
  safety_ok: boolean;
  safety_reasons: string[];
}

export interface Cart {
  cart_id: string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_is_open: boolean | null;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  total: number;
  estimated_delivery_minutes: number | null;
  safety_ok: boolean;
  safety_issues: string[];
  within_budget: boolean;
  requires_high_value_approval: boolean;
  budget_message?: string | null;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  cart: Cart;
  delivery_address: string;
  validation_status: string;
  requires_high_value_approval: boolean;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  subtotal: number;
  delivery_fee: number;
  total: number;
  delivery_address: string;
  estimated_delivery_minutes: number;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
}

export interface ToolTraceStep {
  tool: string;
  args?: Record<string, unknown>;
  summary: string;
  result?: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_trace?: ToolTraceStep[] | null;
  preview?: OrderPreview | null;
  order_placed?: Order | null;
  restaurants?: import("@/components/RestaurantCards").RestaurantSummary[] | null;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}
