"use client";

import React, { useEffect, useState } from "react";
import { X, Package, RefreshCw, MapPin, Shield } from "lucide-react";
import { api } from "@/lib/api";
import type { Order, UserProfile } from "@/types";

interface ProfileOrdersModalProps {
  tab: "profile" | "orders";
  user: UserProfile;
  onClose: () => void;
  onUserUpdated: (user: UserProfile) => void;
}

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS = ["veg", "jain", "eggetarian", "nonveg"];
const ALLERGENS = ["peanut", "dairy", "gluten", "soy", "tree_nut", "shellfish", "egg"];
const ORDER_STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"] as const;

function OrderStepper({ status }: { status: Order["status"] }) {
  if (status === "CANCELLED") {
    return (
      <div className="text-xs font-medium text-red-600 bg-red-50 border border-red-100 rounded-lg px-2.5 py-1.5">
        Order Cancelled
      </div>
    );
  }
  const activeIdx = ORDER_STEPS.indexOf(status as (typeof ORDER_STEPS)[number]);
  return (
    <div className="pt-1 pb-1">
      <div className="flex items-center justify-between gap-1">
        {ORDER_STEPS.map((step, idx) => {
          const done = idx <= activeIdx;
          return (
            <div key={step} className="flex-1 flex flex-col items-center gap-1">
              <div
                className={`h-1.5 w-full rounded-full transition-colors ${
                  done ? "bg-orange-500" : "bg-slate-200"
                }`}
              />
              <span
                className={`text-[9px] font-medium tracking-tight text-center ${
                  done ? "text-orange-700" : "text-slate-400"
                }`}
              >
                {step.replace(/_/g, " ")}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ProfileOrdersModal({
  tab: initialTab,
  user,
  onClose,
  onUserUpdated,
}: ProfileOrdersModalProps) {
  const [tab, setTab] = useState(initialTab);
  const [city, setCity] = useState(user.city);
  const [address, setAddress] = useState(user.address);
  const [diet, setDiet] = useState<string>(user.diet);
  const [allergens, setAllergens] = useState<string[]>(user.allergens || []);
  const [budget, setBudget] = useState(user.default_budget ? String(user.default_budget) : "");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [loadingOrders, setLoadingOrders] = useState(false);

  const fetchOrders = async () => {
    setLoadingOrders(true);
    try {
      const res = await api.listOrders();
      setOrders(res.orders);
    } finally {
      setLoadingOrders(false);
    }
  };

  useEffect(() => {
    if (tab !== "orders") return;
    let cancelled = false;
    const load = async () => {
      try {
        const res = await api.listOrders();
        if (!cancelled) setOrders(res.orders);
      } catch {
        // ignore transient poll errors
      }
    };
    void load();
    const timer = setInterval(() => void load(), 5000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [tab]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      const updated = await api.updateProfile({
        city,
        address,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
      });
      onUserUpdated(updated);
      setMsg("Preferences saved.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Failed to save");
    } finally {
      setSaving(false);
    }
  };

  const handleCancelOrder = async (orderId: string) => {
    try {
      await api.cancelOrder(orderId);
      fetchOrders();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Cannot cancel order");
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-slate-100 overflow-hidden max-h-[85vh] flex flex-col">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setTab("profile")}
              className={`px-3.5 py-1.5 rounded-lg text-sm font-medium transition ${
                tab === "profile"
                  ? "bg-orange-50 text-orange-600"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Profile & Guardrails
            </button>
            <button
              type="button"
              onClick={() => setTab("orders")}
              className={`px-3.5 py-1.5 rounded-lg text-sm font-medium transition ${
                tab === "orders"
                  ? "bg-orange-50 text-orange-600"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Orders & Live Tracking
            </button>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 overflow-y-auto flex-1">
          {msg && (
            <div className="mb-4 rounded-xl bg-orange-50 border border-orange-200 px-3.5 py-2 text-xs text-orange-800">
              {msg}
            </div>
          )}

          {tab === "profile" ? (
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">City</label>
                  <select
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
                  >
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Diet</label>
                  <select
                    value={diet}
                    onChange={(e) => setDiet(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
                  >
                    {DIETS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Delivery Address
                  </label>
                  <input
                    type="text"
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Default Budget (₹)
                  </label>
                  <input
                    type="number"
                    min={50}
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1.5 flex items-center gap-1">
                  <Shield className="h-3.5 w-3.5 text-orange-500" />
                  Allergens to Strictly Block
                </label>
                <div className="flex flex-wrap gap-2">
                  {ALLERGENS.map((a) => (
                    <button
                      key={a}
                      type="button"
                      onClick={() =>
                        setAllergens((prev) =>
                          prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
                        )
                      }
                      className={`px-3 py-1 rounded-full text-xs font-medium border transition ${
                        allergens.includes(a)
                          ? "bg-orange-500 text-white border-orange-500"
                          : "bg-slate-50 text-slate-600 border-slate-200"
                      }`}
                    >
                      {a.replace("_", " ")}
                    </button>
                  ))}
                </div>
              </div>

              <button
                type="submit"
                disabled={saving}
                className="px-5 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white text-sm font-semibold transition"
              >
                {saving ? "Saving..." : "Save Preferences"}
              </button>
            </form>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-500">
                  Live order status updates automatically every 5 seconds.
                </p>
                <button
                  type="button"
                  onClick={fetchOrders}
                  className="text-xs text-orange-600 flex items-center gap-1 hover:underline"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loadingOrders ? "animate-spin" : ""}`} />
                  Refresh
                </button>
              </div>

              {orders.length === 0 ? (
                <div className="text-center py-10 text-sm text-slate-500">
                  No orders placed yet.
                </div>
              ) : (
                orders.map((order) => (
                  <div
                    key={order.id}
                    className="rounded-xl border border-slate-200 p-4 space-y-2.5 bg-slate-50/40"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Package className="h-4 w-4 text-orange-500" />
                        <span className="font-semibold text-sm text-slate-900">
                          {order.restaurant_name}
                        </span>
                        <span className="text-xs text-slate-400 font-mono">
                          #{order.id.slice(0, 8)}
                        </span>
                      </div>
                      <span
                        className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                          order.status === "DELIVERED"
                            ? "bg-emerald-100 text-emerald-700"
                            : order.status === "CANCELLED"
                            ? "bg-red-100 text-red-700"
                            : "bg-orange-100 text-orange-700"
                        }`}
                      >
                        {order.status}
                      </span>
                    </div>

                    <OrderStepper status={order.status} />

                    <div className="text-xs text-slate-600 space-y-1">
                      {order.items.map((item, idx) => (
                        <div key={idx} className="flex justify-between">
                          <span>
                            {item.dish_name} × {item.quantity}
                          </span>
                          <span>₹{item.line_total.toFixed(0)}</span>
                        </div>
                      ))}
                    </div>

                    <div className="pt-2 border-t border-slate-200 flex items-center justify-between text-xs">
                      <span className="text-slate-500 flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" />
                        {order.delivery_address} · ETA {order.estimated_delivery_minutes}m
                      </span>
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-slate-900">
                          Total ₹{order.total.toFixed(0)}
                        </span>
                        {(order.status === "PLACED" || order.status === "ACCEPTED") && (
                          <button
                            type="button"
                            onClick={() => handleCancelOrder(order.id)}
                            className="text-red-600 hover:underline font-medium"
                          >
                            Cancel
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
