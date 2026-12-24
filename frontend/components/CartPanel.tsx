"use client";

import React, { useState } from "react";
import {
  ShoppingBag,
  Plus,
  Minus,
  Trash2,
  Clock,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Sparkles,
} from "lucide-react";
import { api } from "@/lib/api";
import { getFoodImage } from "@/lib/foodImages";
import type { Cart, Order, OrderPreview } from "@/types";

interface CartPanelProps {
  cart: Cart | null;
  preview: OrderPreview | null;
  onCartUpdated: (cart: Cart) => void;
  onPreviewCreated: (preview: OrderPreview | null) => void;
  onOrderPlaced: (order: Order) => void;
  onToast?: (type: "success" | "error", text: string) => void;
}

export function CartPanel({
  cart,
  preview,
  onCartUpdated,
  onPreviewCreated,
  onOrderPlaced,
  onToast,
}: CartPanelProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleQty = async (itemId: string, nextQty: number) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.updateCartItem(itemId, nextQty);
      onCartUpdated(updated);
      onPreviewCreated(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to update cart";
      setError(msg);
      onToast?.("error", msg);
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.clearCart();
      onCartUpdated(updated);
      onPreviewCreated(null);
      onToast?.("success", "Cart cleared");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear cart");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setError(null);
    try {
      const p = await api.previewOrder(Boolean(cart?.requires_high_value_approval));
      onPreviewCreated(p);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Preview failed";
      setError(msg);
      onToast?.("error", msg);
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmPlace = async () => {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      const order = await api.placeOrder(
        preview.confirmation_id,
        Boolean(cart?.requires_high_value_approval)
      );
      onOrderPlaced(order);
      onPreviewCreated(null);
      onToast?.("success", `Order #${order.id.slice(0, 8)} placed!`);
      const refreshed = await api.getCart();
      onCartUpdated(refreshed);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Order placement failed";
      setError(msg);
      onToast?.("error", msg);
    } finally {
      setBusy(false);
    }
  };

  const items = cart?.items || [];

  return (
    <div className="flex flex-col h-full bg-white">
      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-xl bg-orange-50 text-orange-500 flex items-center justify-center">
            <ShoppingBag className="h-4 w-4" />
          </div>
          <div>
            <h2 className="font-bold text-slate-900 text-sm">Your Cart</h2>
            {items.length > 0 && (
              <p className="text-[11px] text-slate-400">
                {items.reduce((acc, i) => acc + i.quantity, 0)} item(s)
              </p>
            )}
          </div>
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            disabled={busy}
            className="text-xs font-medium text-slate-400 hover:text-red-500 transition"
          >
            Clear
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {error && (
          <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {items.length === 0 ? (
          <div className="text-center py-12 px-4 space-y-4">
            <div className="relative h-28 w-28 mx-auto rounded-3xl overflow-hidden shadow-sm border border-orange-100">
              <img
                src="/images/food/hero-feast.jpg"
                alt="Delicious Indian food"
                className="h-full w-full object-cover opacity-90"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-orange-950/50 to-transparent flex items-end justify-center p-2">
                <Sparkles className="h-5 w-5 text-white" />
              </div>
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-800">Your cart is empty</p>
              <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                Explore featured restaurants or ask Genie for personalized dishes matching your diet & budget.
              </p>
            </div>
          </div>
        ) : (
          <>
            {cart?.restaurant_name && (
              <div className="rounded-2xl bg-gradient-to-r from-orange-50/80 to-rose-50/60 border border-orange-100 px-3.5 py-3 flex items-center justify-between">
                <div className="min-w-0">
                  <div className="text-sm font-bold text-slate-900 truncate">
                    {cart.restaurant_name}
                  </div>
                  <div className="text-xs text-slate-600 flex items-center gap-1 mt-0.5">
                    <Clock className="h-3.5 w-3.5 text-orange-500" />
                    ETA {cart.estimated_delivery_minutes ?? "--"} mins
                  </div>
                </div>
                <span
                  className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full shrink-0 ${
                    cart.restaurant_is_open
                      ? "bg-emerald-100 text-emerald-700"
                      : "bg-red-100 text-red-700"
                  }`}
                >
                  {cart.restaurant_is_open ? "Open" : "Closed"}
                </span>
              </div>
            )}

            <div className="space-y-2.5">
              {items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-2xl border border-slate-100 p-2.5 flex items-center gap-2.5 bg-white shadow-xs"
                >
                  <img
                    src={getFoodImage(item.dish_name)}
                    alt={item.dish_name}
                    className="h-12 w-12 rounded-xl object-cover shrink-0 border border-slate-100"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-semibold text-slate-900 truncate">
                      {item.dish_name}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      ₹{item.unit_price.toFixed(0)} × {item.quantity} ={" "}
                      <span className="font-bold text-slate-900">
                        ₹{item.line_total.toFixed(0)}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.id, item.quantity - 1)}
                      className="h-7 w-7 rounded-lg border border-slate-200 flex items-center justify-center hover:bg-slate-50 active:scale-95 transition"
                      aria-label="Decrease quantity"
                    >
                      <Minus className="h-3 w-3" />
                    </button>
                    <span className="w-5 text-center text-xs font-bold text-slate-800">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.id, item.quantity + 1)}
                      className="h-7 w-7 rounded-lg border border-slate-200 flex items-center justify-center hover:bg-slate-50 active:scale-95 transition"
                      aria-label="Increase quantity"
                    >
                      <Plus className="h-3 w-3" />
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.id, 0)}
                      className="h-7 w-7 rounded-lg text-slate-400 hover:text-red-500 flex items-center justify-center transition"
                      aria-label="Remove item"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div
              className={`rounded-2xl p-3 text-xs flex items-start gap-2 border ${
                cart?.safety_ok
                  ? "bg-emerald-50/70 border-emerald-200 text-emerald-800"
                  : "bg-amber-50 border-amber-200 text-amber-800"
              }`}
            >
              {cart?.safety_ok ? (
                <ShieldCheck className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
              )}
              <div className="leading-relaxed">
                {cart?.safety_ok
                  ? "All items verified safe for your diet, allergens, and budget."
                  : cart?.safety_issues.join(" ")}
              </div>
            </div>
          </>
        )}
      </div>

      {items.length > 0 && cart && (
        <div className="p-5 border-t border-slate-100 bg-slate-50/80 space-y-3">
          <div className="space-y-1.5 text-sm">
            <div className="flex justify-between text-slate-600">
              <span>Subtotal</span>
              <span>₹{cart.subtotal.toFixed(0)}</span>
            </div>
            <div className="flex justify-between text-slate-600">
              <span>Delivery Fee</span>
              <span>₹{cart.delivery_fee.toFixed(0)}</span>
            </div>
            <div className="flex justify-between font-bold text-slate-900 pt-2 border-t border-slate-200 text-base">
              <span>Total</span>
              <span>₹{cart.total.toFixed(0)}</span>
            </div>
          </div>

          {!preview ? (
            <button
              type="button"
              disabled={busy || !cart.safety_ok}
              onClick={handlePreview}
              className="w-full py-3 rounded-2xl bg-slate-900 hover:bg-slate-800 active:scale-[0.99] text-white text-sm font-semibold shadow-sm transition disabled:opacity-50"
            >
              {busy ? "Validating..." : "Preview & Verify Order"}
            </button>
          ) : (
            <div className="space-y-2.5">
              <div className="rounded-xl bg-orange-50 border border-orange-200 p-3 text-xs text-orange-900 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-orange-600 shrink-0" />
                <span>
                  Confirmation ready for <strong>{preview.delivery_address}</strong>
                </span>
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmPlace}
                className="w-full py-3 rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 active:scale-[0.99] text-white text-sm font-bold shadow-md transition disabled:opacity-50"
              >
                {busy
                  ? "Placing Order..."
                  : `Confirm & Place Order (₹${cart.total.toFixed(0)})`}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
