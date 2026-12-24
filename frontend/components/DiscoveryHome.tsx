"use client";

import React, { useEffect, useState } from "react";
import {
  Sparkles,
  Send,
  Star,
  Clock,
  Flame,
  Plus,
  Check,
  ShieldCheck,
  Tag,
  Zap,
  Leaf,
} from "lucide-react";
import { api } from "@/lib/api";
import { CUISINE_CATEGORIES, getFoodImage } from "@/lib/foodImages";
import type { Cart, UserProfile } from "@/types";
import type { DishSummary, RestaurantSummary } from "@/components/RestaurantCards";

const PROMPT_CHIPS = [
  "Find vegetarian food under ₹300",
  "I want something spicy",
  "Suggest dinner for two",
  "Find Jain food",
];

interface DiscoveryHomeProps {
  user: UserProfile;
  onAskGenie: (prompt: string) => void;
  onCartUpdated: (cart: Cart) => void;
  onToast: (type: "success" | "error", text: string) => void;
}

export function DiscoveryHome({
  user,
  onAskGenie,
  onCartUpdated,
  onToast,
}: DiscoveryHomeProps) {
  const [heroPrompt, setHeroPrompt] = useState("");
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedCuisine, setSelectedCuisine] = useState<string | null>(null);
  const [addingId, setAddingId] = useState<string | null>(null);
  const [addedId, setAddedId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.getRestaurants({
          city: user.city,
          cuisine: selectedCuisine || undefined,
          limit: 8,
        });
        if (!cancelled) setRestaurants(res.restaurants);
      } catch {
        // ignore transient errors
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [user.city, selectedCuisine]);

  const handleQuickAdd = async (dish: DishSummary) => {
    setAddingId(dish.id);
    try {
      const updated = await api.addToCart(dish.id, 1, true);
      onCartUpdated(updated);
      setAddedId(dish.id);
      onToast("success", `Added ${dish.name} to cart`);
      setTimeout(() => setAddedId(null), 1500);
    } catch (err) {
      onToast("error", err instanceof Error ? err.message : "Could not add dish");
    } finally {
      setAddingId(null);
    }
  };

  const trendingDishes = restaurants
    .flatMap((r) =>
      r.matching_dishes.slice(0, 2).map((d) => ({
        ...d,
        restaurantName: r.name,
        restaurantCuisine: r.cuisine,
        eta: r.estimated_delivery_minutes,
      }))
    )
    .slice(0, 6);

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 space-y-8">
      {/* Hero Banner */}
      <section className="relative rounded-3xl overflow-hidden shadow-lg border border-orange-100 bg-slate-900">
        <img
          src="/images/food/hero-feast.jpg"
          alt="Indian food feast"
          className="absolute inset-0 h-full w-full object-cover opacity-45"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-slate-950/90 via-slate-900/80 to-orange-950/60" />

        <div className="relative z-10 p-6 sm:p-10 space-y-5 max-w-2xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-orange-500/20 border border-orange-400/30 text-orange-200 text-xs font-semibold backdrop-blur-xs">
            <Sparkles className="h-3.5 w-3.5 text-orange-400" />
            Hi {user.name.split(" ")[0]}, what are you craving? · {user.city}
          </div>

          <div className="space-y-2">
            <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
              Your cravings. Your AI. Your food.
            </h1>
            <p className="text-sm sm:text-base text-slate-200">
              Tell Genie what you love. Let Genie find your perfect meal.
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (heroPrompt.trim()) onAskGenie(heroPrompt.trim());
            }}
            className="flex items-center gap-2 bg-white rounded-2xl p-1.5 shadow-xl"
          >
            <input
              type="text"
              value={heroPrompt}
              onChange={(e) => setHeroPrompt(e.target.value)}
              placeholder="e.g., Spicy veg dinner under ₹300 arriving in 30 mins..."
              className="flex-1 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none bg-transparent"
            />
            <button
              type="submit"
              disabled={!heroPrompt.trim()}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 text-white text-sm font-semibold flex items-center gap-1.5 shadow-sm transition active:scale-95 disabled:opacity-50"
            >
              <span>Ask Genie</span>
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>

          <div className="flex flex-wrap gap-2">
            {PROMPT_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => onAskGenie(chip)}
                className="px-3 py-1.5 rounded-full bg-white/15 hover:bg-white/25 border border-white/20 text-white text-xs font-medium backdrop-blur-xs transition"
              >
                {chip}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Offers & Guardrail Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 text-white p-4 flex items-center gap-3 shadow-sm">
          <div className="h-10 w-10 rounded-xl bg-white/20 flex items-center justify-center shrink-0">
            <Tag className="h-5 w-5" />
          </div>
          <div>
            <div className="text-xs font-bold uppercase tracking-wider opacity-90">FLAT ₹30 FEE</div>
            <div className="text-sm font-semibold">Zero hidden surge charges</div>
          </div>
        </div>
        <div className="rounded-2xl bg-white border border-slate-200/80 p-4 flex items-center gap-3 shadow-xs">
          <div className="h-10 w-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              {user.diet} Guardrail Active
            </div>
            <div className="text-sm font-medium text-slate-700">
              {user.allergens.length > 0
                ? `Blocking: ${user.allergens.join(", ")}`
                : "Diet & budget verified"}
            </div>
          </div>
        </div>
        <div className="rounded-2xl bg-white border border-slate-200/80 p-4 flex items-center gap-3 shadow-xs">
          <div className="h-10 w-10 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-amber-700">
              Express Delivery
            </div>
            <div className="text-sm font-medium text-slate-700">
              Real-time ETA across {user.city}
            </div>
          </div>
        </div>
      </section>

      {/* Popular Cuisines */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900">What&apos;s on your mind?</h2>
          {selectedCuisine && (
            <button
              type="button"
              onClick={() => setSelectedCuisine(null)}
              className="text-xs font-semibold text-orange-600 hover:underline"
            >
              Show all cuisines
            </button>
          )}
        </div>
        <div className="grid grid-cols-4 sm:grid-cols-8 gap-3">
          {CUISINE_CATEGORIES.map((cat) => {
            const active = selectedCuisine === cat.name;
            return (
              <button
                key={cat.name}
                type="button"
                onClick={() =>
                  setSelectedCuisine((prev) => (prev === cat.name ? null : cat.name))
                }
                className="group flex flex-col items-center text-center focus:outline-none"
              >
                <div
                  className={`h-16 w-16 sm:h-18 sm:w-18 rounded-full overflow-hidden mb-2 transition-all duration-200 shadow-sm ${
                    active
                      ? "ring-3 ring-[#FF5E1A] ring-offset-2 scale-105"
                      : "border border-slate-200 group-hover:scale-105 group-hover:shadow-md"
                  }`}
                >
                  <img
                    src={cat.image}
                    alt={cat.name}
                    className="h-full w-full object-cover"
                  />
                </div>
                <div
                  className={`text-xs font-bold truncate max-w-full ${
                    active ? "text-[#FF5E1A]" : "text-slate-800"
                  }`}
                >
                  {cat.name}
                </div>
                <div className="text-[10px] text-slate-400 truncate">{cat.tag}</div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Featured Restaurants */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900">
            Featured Restaurants in {user.city}
          </h2>
          <span className="text-xs text-slate-500">
            {restaurants.length} safe matches
          </span>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="rounded-2xl bg-white border border-slate-200/80 overflow-hidden animate-pulse"
              >
                <div className="h-36 bg-slate-200" />
                <div className="p-3.5 space-y-2">
                  <div className="h-4 bg-slate-200 rounded w-3/4" />
                  <div className="h-3 bg-slate-100 rounded w-1/2" />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {restaurants.slice(0, 4).map((rest) => {
              const img = getFoodImage(rest.matching_dishes[0]?.name, rest.cuisine);
              const minPrice = rest.matching_dishes.length
                ? Math.min(...rest.matching_dishes.map((d) => d.price))
                : null;
              return (
                <button
                  key={rest.id}
                  type="button"
                  onClick={() => onAskGenie(`Show me safe dishes from ${rest.name}`)}
                  className="group text-left rounded-2xl bg-white border border-slate-200/80 overflow-hidden shadow-xs hover:shadow-lg hover:-translate-y-0.5 transition-all duration-200"
                >
                  <div className="relative h-40 w-full overflow-hidden bg-orange-50">
                    <img
                      src={img}
                      alt={rest.name}
                      className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-slate-950/85 via-slate-900/15 to-transparent" />
                    <div className="absolute top-2.5 left-2.5">
                      <span className="px-2 py-0.5 rounded-md bg-white/95 text-[#FF5E1A] text-[10px] font-extrabold uppercase tracking-wide shadow-xs">
                        {minPrice ? `DISHES AT ₹${Math.round(minPrice)}+` : "FEATURED"}
                      </span>
                    </div>
                    <div className="absolute top-2.5 right-2.5">
                      <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-md bg-[#24963F] text-white text-[11px] font-bold shadow-xs">
                        {rest.rating.toFixed(1)}
                        <Star className="h-2.5 w-2.5 fill-white" />
                      </span>
                    </div>
                    <div className="absolute bottom-2.5 left-3 right-3 flex items-center justify-between text-white">
                      <span className="text-xs font-extrabold tracking-tight flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-orange-300" />
                        {rest.estimated_delivery_minutes} MINS
                      </span>
                      <span className="text-[11px] font-medium bg-black/35 backdrop-blur-xs px-2 py-0.5 rounded-full">
                        {rest.cuisine}
                      </span>
                    </div>
                  </div>
                  <div className="p-3.5">
                    <div className="font-extrabold text-slate-900 text-sm truncate">
                      {rest.name}
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5 truncate">
                      {rest.matching_dishes.length} safe dishes · {user.city}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Trending Dishes */}
      {trendingDishes.length > 0 && (
        <section className="space-y-3 pb-6">
          <h2 className="text-lg font-bold text-slate-900">
            Recommended Safe Dishes Near You
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
            {trendingDishes.map((dish) => {
              const isVeg = dish.veg_type === "veg";
              const isAdded = addedId === dish.id;
              return (
                <div
                  key={dish.id}
                  className="rounded-2xl bg-white border border-slate-200/90 p-3 flex items-center gap-3 shadow-xs hover:shadow-md hover:border-orange-300 transition-all"
                >
                  <img
                    src={getFoodImage(dish.name, dish.restaurantCuisine)}
                    alt={dish.name}
                    className="h-20 w-20 rounded-xl object-cover shrink-0 border border-slate-100"
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`h-2.5 w-2.5 rounded-xs border flex items-center justify-center shrink-0 ${
                          isVeg ? "border-emerald-600" : "border-rose-600"
                        }`}
                      >
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            isVeg ? "bg-emerald-600" : "bg-rose-600"
                          }`}
                        />
                      </span>
                      <span className="font-bold text-slate-900 text-sm truncate">
                        {dish.name}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 truncate">
                      {dish.restaurantName} · {dish.eta}m
                    </div>
                    <div className="flex items-center gap-2 pt-0.5">
                      <span className="font-extrabold text-slate-900 text-sm">
                        ₹{dish.price}
                      </span>
                      {dish.is_jain_friendly && (
                        <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-semibold">
                          <Leaf className="h-2.5 w-2.5" />
                          Jain
                        </span>
                      )}
                      {dish.spice_level >= 3 && (
                        <span className="inline-flex items-center gap-0.5 text-orange-600 text-[11px] font-medium">
                          <Flame className="h-3 w-3" />
                          {dish.spice_level}/5
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={addingId === dish.id}
                    onClick={() => handleQuickAdd(dish)}
                    className={`px-3 py-2 rounded-xl text-xs font-bold transition active:scale-95 flex items-center gap-1 shrink-0 ${
                      isAdded
                        ? "bg-emerald-500 text-white"
                        : "bg-orange-50 hover:bg-orange-500 text-orange-600 hover:text-white border border-orange-200"
                    }`}
                  >
                    {isAdded ? (
                      <>
                        <Check className="h-3.5 w-3.5" />
                        Added
                      </>
                    ) : (
                      <>
                        <Plus className="h-3.5 w-3.5" />
                        Add
                      </>
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
