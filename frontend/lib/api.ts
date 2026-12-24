const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("twiggy_token");
}

export function setStoredToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem("twiggy_token", token);
  else localStorage.removeItem("twiggy_token");
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

export const api = {
  signup: (body: Record<string, unknown>) =>
    apiFetch<{ token: string; user: import("@/types").UserProfile }>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (body: { email: string; password: string }) =>
    apiFetch<{ token: string; user: import("@/types").UserProfile }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  logout: () => apiFetch<{ message: string }>("/api/auth/logout", { method: "POST" }),
  quickDemoToken: (body: { diet: string; allergens: string[]; city: string; budget?: number }) =>
    apiFetch<{ token: string }>("/api/eval/token", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getProfile: () => apiFetch<import("@/types").UserProfile>("/api/profile"),
  updateProfile: (body: Record<string, unknown>) =>
    apiFetch<import("@/types").UserProfile>("/api/profile", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  getRestaurants: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const query = qs.toString();
    return apiFetch<{
      restaurants: import("@/components/RestaurantCards").RestaurantSummary[];
      count: number;
    }>(`/api/restaurants${query ? `?${query}` : ""}`);
  },
  getCart: () => apiFetch<import("@/types").Cart>("/api/cart"),
  addToCart: (dishId: string, quantity = 1, replaceCart = false) =>
    apiFetch<import("@/types").Cart>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity, replace_cart: replaceCart }),
    }),
  updateCartItem: (itemId: string, quantity: number) =>
    apiFetch<import("@/types").Cart>(`/api/cart/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),
  removeCartItem: (itemId: string) =>
    apiFetch<import("@/types").Cart>(`/api/cart/items/${itemId}`, { method: "DELETE" }),
  clearCart: () => apiFetch<import("@/types").Cart>("/api/cart", { method: "DELETE" }),
  previewOrder: (highValueApproved = false) =>
    apiFetch<import("@/types").OrderPreview>("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify({ high_value_approved: highValueApproved }),
    }),
  placeOrder: (confirmationId: string, highValueApproved = false) =>
    apiFetch<import("@/types").Order>("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmationId,
        high_value_approved: highValueApproved,
      }),
    }),
  listOrders: () => apiFetch<{ orders: import("@/types").Order[] }>("/api/orders"),
  trackOrder: (orderId: string) => apiFetch<import("@/types").Order>(`/api/orders/${orderId}`),
  cancelOrder: (orderId: string) =>
    apiFetch<import("@/types").Order>(`/api/orders/${orderId}/cancel`, { method: "POST" }),
  listConversations: () => apiFetch<import("@/types").Conversation[]>("/api/conversations"),
  createConversation: () =>
    apiFetch<import("@/types").Conversation>("/api/conversations", { method: "POST" }),
  getMessages: (convId: string) =>
    apiFetch<import("@/types").ChatMessage[]>(`/api/conversations/${convId}/messages`),
  deleteConversation: (convId: string) =>
    apiFetch<{ deleted: boolean }>(`/api/conversations/${convId}`, { method: "DELETE" }),
  streamChatUrl: `${API_BASE}/api/chat/stream`,
};
