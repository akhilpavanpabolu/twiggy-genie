"use client";

import React, { useState } from "react";
import { Star, Clock, Flame, Plus, Check, ShieldAlert, Leaf } from "lucide-react";
import { api } from "@/lib/api";
import { getFoodImage } from "@/lib/foodImages";
import type { Cart } from "@/types";

export interface DishSummary {
  id: string;
  name: string;
  price: number;
  cuisine?: string;
  veg_type: string;
  is_jain_friendly?: boolean;
  spice_level: number;
  allergens?: string[];
  preparation_time: number;
  rating: number;
}

export interface RestaurantSummary {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  estimated_delivery_minutes: number;
  is_open: boolean;
  matching_dishes: DishSummary[];
}

interface RestaurantCardsProps {
  restaurants: RestaurantSummary[];
  onCartUpdated: (cart: Cart) => void;
  onToast?: (type: "success" | "error", text: string) => void;
}

export function RestaurantCards({
  restaurants,
  onCartUpdated,
  onToast,
}: RestaurantCardsProps) {
  const [addingId, setAddingId] = useState<string | null>(null);
  const [addedId, setAddedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!restaurants || restaurants.length === 0) return null;

  const handleAdd = async (dish: DishSummary) => {
    setAddingId(dish.id);
    setError(null);
    try {
      const updated = await api.addToCart(dish.id, 1, true);
      onCartUpdated(updated);
      setAddedId(dish.id);
      onToast?.("success", `Added ${dish.name} to cart`);
      setTimeout(() => setAddedId(null), 1500);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not add dish";
      setError(msg);
      onToast?.("error", msg);
    } finally {
      setAddingId(null);
    }
  };

  return (
    <div className="mt-3.5 space-y-2.5">
      {error && (
        <div className="rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
          {error}
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {restaurants.slice(0, 4).map((rest) => {
          const restImg = getFoodImage(rest.matching_dishes[0]?.name, rest.cuisine);
          return (
            <div
              key={rest.id}
              className="group rounded-2xl border border-slate-200/90 bg-white overflow-hidden shadow-xs hover:shadow-md hover:border-orange-300 transition-all duration-200"
            >
              {/* Restaurant Banner Image */}
              <div className="relative h-28 w-full overflow-hidden bg-orange-50">
                <img
                  src={restImg}
                  alt={rest.name}
                  className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-300"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-slate-900/75 via-slate-900/20 to-transparent" />
                <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[11px] font-bold shadow-xs">
                    <Star className="h-3 w-3 fill-white" />
                    {rest.rating.toFixed(1)}
                  </span>
                  <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full bg-white/95 text-slate-800 text-[11px] font-semibold shadow-xs">
                    <Clock className="h-3 w-3 text-orange-500" />
                    {rest.estimated_delivery_minutes}m
                  </span>
                </div>
                <div className="absolute bottom-2.5 left-3 right-3 text-white">
                  <div className="font-bold text-sm truncate leading-tight">{rest.name}</div>
                  <div className="text-[11px] text-orange-100">{rest.cuisine}</div>
                </div>
              </div>

              {/* Matching Dishes */}
              <div className="p-2.5 space-y-2">
                {rest.matching_dishes.slice(0, 2).map((dish) => {
                  const isVeg = dish.veg_type === "veg";
                  const isAdded = addedId === dish.id;
                  const dishImg = getFoodImage(dish.name, rest.cuisine);
                  return (
                    <div
                      key={dish.id}
                      className="flex items-center gap-2.5 rounded-xl p-2 bg-slate-50/80 hover:bg-orange-50/40 border border-slate-100 transition"
                    >
                      <img
                        src={dishImg}
                        alt={dish.name}
                        className="h-12 w-12 rounded-lg object-cover shrink-0 border border-slate-200/60"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          <span
                            title={isVeg ? "Vegetarian" : "Non-Veg"}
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
                          <span className="text-xs font-semibold text-slate-800 truncate">
                            {dish.name}
                          </span>
                          {dish.is_jain_friendly && (
                            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.2 rounded bg-emerald-50 text-emerald-700 text-[10px] font-semibold">
                              <Leaf className="h-2.5 w-2.5" />
                              Jain
                            </span>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 mt-0.5">
                          <span className="font-bold text-slate-900">₹{dish.price}</span>
                          {dish.spice_level >= 3 && (
                            <span className="inline-flex items-center gap-0.5 text-orange-600 font-medium">
                              <Flame className="h-3 w-3" />
                              {dish.spice_level}/5
                            </span>
                          )}
                          {dish.allergens && dish.allergens.length > 0 && (
                            <span className="inline-flex items-center gap-0.5 text-amber-700 text-[10px]">
                              <ShieldAlert className="h-2.5 w-2.5" />
                              {dish.allergens.join(", ")}
                            </span>
                          )}
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={addingId === dish.id}
                        onClick={() => handleAdd(dish)}
                        className={`px-2.5 py-1.5 rounded-xl text-xs font-semibold transition-all active:scale-95 flex items-center gap-1 shrink-0 shadow-xs ${
                          isAdded
                            ? "bg-emerald-500 text-white"
                            : "bg-white hover:bg-orange-500 text-orange-600 hover:text-white border border-orange-200"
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
            </div>
          );
        })}
      </div>
    </div>
  );
}
