"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  Plus,
  MessageSquare,
  User,
  Package,
  LogOut,
  Send,
  ShoppingBag,
  Menu,
  X,
  ShieldCheck,
  Loader2,
  Trash2,
  Compass,
} from "lucide-react";
import { api, getStoredToken, setStoredToken } from "@/lib/api";
import { AuthScreen } from "@/components/AuthScreen";
import { CartPanel } from "@/components/CartPanel";
import { DiscoveryHome } from "@/components/DiscoveryHome";
import { MessageContent } from "@/components/MessageContent";
import { RestaurantCards, type RestaurantSummary } from "@/components/RestaurantCards";
import { ToastContainer, type ToastMessage } from "@/components/Toast";
import { ThemeToggleButton } from "@/components/ThemeProvider";
import { ToolTrace } from "@/components/ToolTrace";
import { TwiggyLogo } from "@/components/TwiggyLogo";
import { ProfileOrdersModal } from "@/components/ProfileOrdersModal";
import type {
  Cart,
  ChatMessage,
  Conversation,
  Order,
  OrderPreview,
  ToolTraceStep,
  UserProfile,
} from "@/types";

export default function HomePage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [liveStatus, setLiveStatus] = useState<string | null>(null);
  const [liveTrace, setLiveTrace] = useState<ToolTraceStep[]>([]);

  const [cart, setCart] = useState<Cart | null>(null);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [latestOrder, setLatestOrder] = useState<Order | null>(null);

  const [modalTab, setModalTab] = useState<"profile" | "orders" | null>(null);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [mobileCartOpen, setMobileCartOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const pushToast = (type: "success" | "error", text: string) => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3200);
  };

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, liveStatus, liveTrace]);

  const loadWorkspace = async () => {
    try {
      const [profile, cartData, convs] = await Promise.all([
        api.getProfile(),
        api.getCart(),
        api.listConversations(),
      ]);
      setUser(profile);
      setCart(cartData);
      setConversations(convs);
      if (convs.length > 0) {
        setActiveConvId(convs[0].id);
        const msgs = await api.getMessages(convs[0].id);
        setMessages(msgs);
      }
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setBooting(false);
    }
  };

  useEffect(() => {
    const boot = async () => {
      if (getStoredToken()) {
        await loadWorkspace();
      } else {
        setBooting(false);
      }
    };
    void boot();
  }, []);

  const handleSelectConversation = async (convId: string) => {
    setActiveConvId(convId);
    setMobileSidebarOpen(false);
    const msgs = await api.getMessages(convId);
    setMessages(msgs);
  };

  const handleNewConversation = async () => {
    const conv = await api.createConversation();
    setConversations((prev) => [conv, ...prev]);
    setActiveConvId(conv.id);
    setMessages([]);
    setMobileSidebarOpen(false);
  };

  const handleDeleteConversation = async (convId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await api.deleteConversation(convId);
    const remaining = conversations.filter((c) => c.id !== convId);
    setConversations(remaining);
    if (activeConvId === convId) {
      if (remaining.length > 0) {
        handleSelectConversation(remaining[0].id);
      } else {
        setActiveConvId(null);
        setMessages([]);
      }
    }
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    setStoredToken(null);
    setUser(null);
    setConversations([]);
    setMessages([]);
    setCart(null);
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || streaming) return;

    setInput("");
    setStreaming(true);
    setLiveStatus("Understanding your preferences...");
    setLiveTrace([]);

    const tempUserMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const token = getStoredToken();
      const response = await fetch(api.streamChatUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          message: text,
          conversation_id: activeConvId,
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error("Failed to stream response from Genie");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let resolvedConvId = activeConvId;
      let finalReply = "";
      let finalTrace: ToolTraceStep[] = [];
      let turnPreview: OrderPreview | null = null;
      let turnOrder: Order | null = null;
      let turnRestaurants: RestaurantSummary[] | null = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split("\n");
          let evName = "message";
          let evData = "";
          for (const line of lines) {
            if (line.startsWith("event:")) evName = line.slice(6).trim();
            else if (line.startsWith("data:")) evData += line.slice(5).trim();
          }
          if (!evData) continue;

          const parsed = JSON.parse(evData);
          if (evName === "conversation") {
            resolvedConvId = parsed.conversation_id;
            setActiveConvId(parsed.conversation_id);
          } else if (evName === "status") {
            setLiveStatus(parsed.message);
          } else if (evName === "tool_call") {
            setLiveStatus(`Running ${parsed.tool}...`);
          } else if (evName === "tool_result") {
            setLiveTrace((prev) => [
              ...prev,
              { tool: parsed.tool, summary: parsed.summary },
            ]);
            if (parsed.tool === "search_restaurants" && parsed.result?.restaurants) {
              turnRestaurants = parsed.result.restaurants;
            }
          } else if (evName === "cart_update") {
            setCart(parsed);
          } else if (evName === "preview") {
            turnPreview = parsed;
            setPreview(parsed);
          } else if (evName === "order_placed") {
            turnOrder = parsed;
            setLatestOrder(parsed);
            setPreview(null);
            pushToast("success", `Order #${parsed.id.slice(0, 8)} placed!`);
          } else if (evName === "token") {
            if (parsed.text) finalReply = parsed.text;
          } else if (evName === "done") {
            finalReply = parsed.reply || finalReply;
            finalTrace = parsed.tool_trace || [];
          }
        }
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: finalReply,
          tool_trace: finalTrace,
          preview: turnPreview,
          order_placed: turnOrder,
          restaurants: turnRestaurants,
        },
      ]);

      if (resolvedConvId) {
        const convs = await api.listConversations();
        setConversations(convs);
      }
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Something went wrong. Please try again.";
      pushToast("error", msg);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: msg,
        },
      ]);
    } finally {
      setStreaming(false);
      setLiveStatus(null);
      setLiveTrace([]);
    }
  };

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-orange-50/40">
        <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
      </div>
    );
  }

  if (!user) {
    return (
      <AuthScreen
        onAuthenticated={(u) => {
          setUser(u);
          loadWorkspace();
        }}
      />
    );
  }

  const cartCount = cart?.items.reduce((acc, i) => acc + i.quantity, 0) || 0;

  const sidebarContent = (
    <div className="flex flex-col h-full bg-white border-r border-slate-200/80">
      <div className="p-4 border-b border-slate-100 flex items-center justify-between">
        <TwiggyLogo size="md" subtitle={user.city} />
        <button
          type="button"
          onClick={() => setMobileSidebarOpen(false)}
          className="lg:hidden p-1 text-slate-400"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="p-3 space-y-2">
        <button
          type="button"
          onClick={handleNewConversation}
          className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-sm transition active:scale-[0.98]"
        >
          <Plus className="h-4 w-4" />
          New Order Chat
        </button>
      </div>

      <div className="px-3 pb-2">
        <div className="rounded-2xl bg-emerald-50/70 border border-emerald-100 p-3 text-xs space-y-1">
          <div className="font-semibold text-emerald-800 flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            Active Guardrails
          </div>
          <div className="text-slate-600">
            Diet: <span className="font-bold text-slate-900 uppercase">{user.diet}</span>
            {user.default_budget ? ` · Budget ≤ ₹${user.default_budget}` : ""}
          </div>
          {user.allergens.length > 0 && (
            <div className="text-slate-600">
              No:{" "}
              <span className="font-semibold text-rose-600">
                {user.allergens.join(", ")}
              </span>
            </div>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-1 space-y-1">
        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 px-2 py-1">
          Conversations
        </div>
        {conversations.map((conv) => (
          <div
            key={conv.id}
            onClick={() => handleSelectConversation(conv.id)}
            className={`group flex items-center justify-between px-3 py-2 rounded-xl text-sm cursor-pointer transition ${
              activeConvId === conv.id
                ? "bg-orange-50 text-orange-700 font-semibold"
                : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            <span className="flex items-center gap-2 truncate">
              <MessageSquare className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{conv.title}</span>
            </span>
            <button
              type="button"
              onClick={(e) => handleDeleteConversation(conv.id, e)}
              className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-500 p-0.5"
              aria-label="Delete conversation"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>

      <div className="p-3 border-t border-slate-100 space-y-1">
        <button
          type="button"
          onClick={() => setModalTab("orders")}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-slate-700 hover:bg-orange-50 hover:text-orange-700 transition"
        >
          <Package className="h-4 w-4 text-orange-500" />
          Orders & Tracking
        </button>
        <button
          type="button"
          onClick={() => setModalTab("profile")}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-slate-700 hover:bg-slate-50 transition"
        >
          <User className="h-4 w-4 text-slate-500" />
          Profile & Preferences
        </button>
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-red-600 hover:bg-red-50 transition"
        >
          <LogOut className="h-4 w-4" />
          Logout
        </button>
      </div>
    </div>
  );

  return (
    <div className="h-screen flex overflow-hidden bg-[#FAFAFB]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-68 shrink-0">{sidebarContent}</aside>

      {/* Mobile Sidebar Drawer */}
      {mobileSidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-72 h-full shadow-2xl">{sidebarContent}</div>
          <div
            className="flex-1 bg-slate-900/30"
            onClick={() => setMobileSidebarOpen(false)}
          />
        </div>
      )}

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="h-14 px-4 sm:px-6 border-b border-slate-200/80 bg-white/95 backdrop-blur-xs flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              className="lg:hidden p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="font-bold text-slate-900 text-sm">AI Food Concierge</span>
            <button
              type="button"
              onClick={() => setModalTab("profile")}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-orange-50 hover:bg-orange-100 text-orange-700 text-xs font-semibold transition"
            >
              <span>{user.city}</span>
              <span className="text-orange-300">·</span>
              <span className="uppercase">{user.diet}</span>
            </button>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggleButton />
            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleNewConversation}
                className="text-xs font-medium text-slate-500 hover:text-slate-900 px-2.5 py-1.5 rounded-lg hover:bg-slate-100 transition"
              >
                Clear Chat
              </button>
            )}
            {latestOrder && (
              <button
                type="button"
                onClick={() => setModalTab("orders")}
                className="text-xs bg-emerald-50 text-emerald-700 border border-emerald-200 px-3 py-1 rounded-full font-semibold"
              >
                Order #{latestOrder.id.slice(0, 6)} · {latestOrder.status}
              </button>
            )}
            <button
              type="button"
              onClick={() => setMobileCartOpen(true)}
              className="xl:hidden relative p-2 rounded-xl bg-orange-50 text-orange-600"
              aria-label="Open cart"
            >
              <ShoppingBag className="h-5 w-5" />
              {cartCount > 0 && (
                <span className="absolute -top-1 -right-1 h-4 w-4 rounded-full bg-orange-500 text-white text-[10px] flex items-center justify-center font-bold animate-bounce">
                  {cartCount}
                </span>
              )}
            </button>
          </div>
        </header>

        {/* Scrollable Discovery Home or Chat Feed */}
        <div className="flex-1 overflow-y-auto pb-20 lg:pb-6">
          {messages.length === 0 ? (
            <DiscoveryHome
              user={user}
              onAskGenie={(prompt) => sendMessage(prompt)}
              onCartUpdated={(c) => setCart(c)}
              onToast={pushToast}
            />
          ) : (
            <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 space-y-5">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex items-start gap-3 ${
                    m.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {m.role === "assistant" && (
                    <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-orange-500 to-rose-500 text-white flex items-center justify-center shrink-0 shadow-sm mt-0.5">
                      <Sparkles className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-xs ${
                      m.role === "user"
                        ? "bg-gradient-to-r from-orange-500 to-rose-500 text-white rounded-tr-sm"
                        : "bg-white border border-slate-200/80 text-slate-800 rounded-tl-sm"
                    }`}
                  >
                    {m.role === "assistant" ? (
                      <MessageContent content={m.content} />
                    ) : (
                      <div className="whitespace-pre-wrap">{m.content}</div>
                    )}
                    {m.role === "assistant" && m.restaurants && m.restaurants.length > 0 && (
                      <RestaurantCards
                        restaurants={m.restaurants}
                        onCartUpdated={(c) => setCart(c)}
                        onToast={pushToast}
                      />
                    )}
                    {m.role === "assistant" && m.tool_trace && (
                      <ToolTrace steps={m.tool_trace} />
                    )}
                    {m.role === "assistant" && m.preview && !m.order_placed && (
                      <div className="mt-3 pt-3 border-t border-slate-100 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => sendMessage("Yes, order it")}
                          className="px-4 py-2 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 text-white text-xs font-bold shadow-sm transition active:scale-95"
                        >
                          Yes, Place Order (₹{m.preview.cart.total.toFixed(0)})
                        </button>
                      </div>
                    )}
                  </div>

                  {m.role === "user" && (
                    <div className="h-8 w-8 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))}

              {streaming && (
                <div className="flex items-start gap-3 justify-start">
                  <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-orange-500 to-rose-500 text-white flex items-center justify-center shrink-0 shadow-sm">
                    <Sparkles className="h-4 w-4 animate-pulse" />
                  </div>
                  <div className="max-w-[85%] rounded-2xl rounded-tl-sm px-4 py-3 bg-white border border-orange-100 text-sm text-slate-700 shadow-xs space-y-2">
                    <div className="flex items-center gap-2 text-orange-600 font-semibold">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span>{liveStatus || "Thinking..."}</span>
                    </div>
                    {liveTrace.length > 0 && <ToolTrace steps={liveTrace} />}
                  </div>
                </div>
              )}
              <div ref={chatEndRef} />
            </div>
          )}
        </div>

        {/* Chat Input Bar */}
        <div className="p-3 sm:p-4 bg-white border-t border-slate-200/80 shrink-0 mb-14 lg:mb-0">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="max-w-3xl mx-auto flex items-center gap-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Genie: e.g., Spicy veg dinner under ₹300 within 30 mins..."
              className="flex-1 rounded-2xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-orange-500 focus:bg-white transition"
            />
            <button
              type="submit"
              disabled={!input.trim() || streaming}
              className="h-11 w-11 rounded-2xl bg-gradient-to-r from-orange-500 to-rose-500 hover:from-orange-600 hover:to-rose-600 text-white flex items-center justify-center shadow-sm transition active:scale-95 disabled:opacity-50"
              aria-label="Send message"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>

        {/* Mobile Bottom Navigation */}
        <nav className="lg:hidden fixed bottom-0 inset-x-0 h-14 bg-white border-t border-slate-200 flex items-center justify-around z-30">
          <button
            type="button"
            onClick={handleNewConversation}
            className="flex flex-col items-center gap-0.5 text-[11px] font-medium text-orange-600"
          >
            <Compass className="h-4 w-4" />
            <span>Discover</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileCartOpen(true)}
            className="relative flex flex-col items-center gap-0.5 text-[11px] font-medium text-slate-600"
          >
            <ShoppingBag className="h-4 w-4" />
            <span>Cart ({cartCount})</span>
          </button>
          <button
            type="button"
            onClick={() => setModalTab("orders")}
            className="flex flex-col items-center gap-0.5 text-[11px] font-medium text-slate-600"
          >
            <Package className="h-4 w-4" />
            <span>Orders</span>
          </button>
          <button
            type="button"
            onClick={() => setModalTab("profile")}
            className="flex flex-col items-center gap-0.5 text-[11px] font-medium text-slate-600"
          >
            <User className="h-4 w-4" />
            <span>Profile</span>
          </button>
        </nav>
      </main>

      {/* Right Cart Panel (Desktop) */}
      <aside className="hidden xl:block w-88 border-l border-slate-200/80 shrink-0">
        <CartPanel
          cart={cart}
          preview={preview}
          onCartUpdated={setCart}
          onPreviewCreated={setPreview}
          onOrderPlaced={(o) => setLatestOrder(o)}
          onToast={pushToast}
        />
      </aside>

      {/* Mobile Cart Drawer */}
      {mobileCartOpen && (
        <div className="fixed inset-0 z-40 xl:hidden flex justify-end">
          <div
            className="flex-1 bg-slate-900/30"
            onClick={() => setMobileCartOpen(false)}
          />
          <div className="w-88 max-w-full h-full bg-white shadow-2xl flex flex-col">
            <div className="p-3 border-b border-slate-100 flex justify-end">
              <button
                type="button"
                onClick={() => setMobileCartOpen(false)}
                className="p-1 text-slate-400"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-hidden">
              <CartPanel
                cart={cart}
                preview={preview}
                onCartUpdated={setCart}
                onPreviewCreated={setPreview}
                onOrderPlaced={(o) => {
                  setLatestOrder(o);
                  setMobileCartOpen(false);
                }}
                onToast={pushToast}
              />
            </div>
          </div>
        </div>
      )}

      {modalTab && (
        <ProfileOrdersModal
          tab={modalTab}
          user={user}
          onClose={() => setModalTab(null)}
          onUserUpdated={(u) => setUser(u)}
        />
      )}

      <ToastContainer
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}
