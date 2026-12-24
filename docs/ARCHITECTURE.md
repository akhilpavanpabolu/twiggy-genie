# Twiggy Genie — Architecture

## System Overview

Twiggy Genie is a full-stack AI food ordering platform powered by a shared commerce core, deterministic safety guardrails, an authenticated MCP Streamable HTTP server, and a Gemini-powered conversational agent.

```mermaid
flowchart LR
    UI["Next.js Web App (SSE + REST)"] --> API["FastAPI Backend"]
    Ext["Claude Desktop / Cursor / MCP Clients"] -->|Streamable HTTP + Bearer| MCP["/mcp Official MCP Server"]
    API --> Agent["Genie AI Agent (Gemini Tool Calling)"]
    Agent --> Core["Shared Commerce Service"]
    MCP --> Core
    Core --> Guard["Code-Level Safety Guardrails"]
    Core --> ETA["Deterministic ETA Engine"]
    Core --> DB[("PostgreSQL / SQLite")]
    Sim["Background Order Simulator"] --> DB
```

## Key Architectural Decisions

1. **Shared Commerce Core**: Both REST endpoints (`/api/*`) and MCP tools (`/mcp`) call `backend/app/commerce/service.py`. Business rules, diet/allergen checks, and confirmation validation cannot be bypassed regardless of entry point.
2. **Code-Level Guardrails (`backend/app/guardrails/safety.py`)**:
   - **Allergen Normalization**: Maps synonyms (`peanuts` → `peanut`, `milk`/`lactose` → `dairy`, `prawns` → `shellfish`, etc.) and blocks any matching allergen or unknown allergen metadata when the user has allergies.
   - **Diet Enforcement**: Strictly validates `veg`, `jain`, `eggetarian`, and `nonveg` on every search, cart addition, and order placement.
   - **Budget & High-Value Gate**: Enforces `user.default_budget` and requires explicit re-confirmation for orders above ₹2,000.
   - **Prompt Injection Isolation**: Restaurant and dish descriptions are sanitized (`sanitize_untrusted_text`) and treated strictly as untrusted data.
3. **Order Confirmation Security**:
   - `preview_order` computes a SHA-256 hash of `{user_id, restaurant_id, sorted items, total}` and issues a short-lived, single-use `confirmation_id`.
   - `place_order` re-validates user ownership, expiration, single-use status, cart hash, price, safety guardrails, and restaurant `is_open` status transactionally.
4. **Deterministic ETA**: `ETA = prep_minutes + travel_minutes`, using Haversine distance when user coordinates are available, or a documented city-center / 15-minute deterministic fallback when coordinates are omitted.
