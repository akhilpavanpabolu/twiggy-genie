# Twiggy Genie — Order Food from Any AI Assistant, Over MCP

**Twiggy Genie** is a production-quality AI food ordering platform operating across six Indian cities (**Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune**). Built for the **"Order food from any AI assistant, over MCP"** hackathon challenge, the same shared commerce core and code-level safety guardrails power:

1. **Twiggy Genie Web Application** — A modern Swiggy/Zomato-inspired Next.js + SSE streaming AI food ordering app with Light/Dark mode.
2. **Authenticated MCP Server (`/mcp/`)** — An official Python SDK Streamable HTTP MCP server for **Claude Desktop**, **Cursor**, and any MCP-compatible AI assistant.

---

## Problem Statement

Natural-language food ordering is unsafe when delegated purely to LLM prompts: models can hallucinate menu items, miss allergen synonyms (e.g., *peanuts* vs *peanut*, *milk* vs *dairy*), violate Jain/vegetarian rules, overspend user budgets, fall for prompt injections embedded in restaurant descriptions, or place orders without explicit user confirmation.

## Solution & Key Features

- **Shared Commerce Core + MCP**: All 8 MCP tools and REST endpoints execute the exact same Python business logic in `backend/app/commerce/service.py`.
- **Code-Level Safety Guardrails**: Deterministic allergen, diet, budget, `>₹2,000` high-value, and prompt-injection checks enforced in backend code — never in LLM prompts alone.
- **Cryptographic Confirmation Gate**: `preview_order` issues a short-lived, single-use `confirmation_id` bound to a SHA-256 hash of `{user_id, restaurant_id, items, total}`. `place_order` rejects missing, expired, hijacked, replayed, or stale confirmations.
- **Real Dataset Persistence**: Seeds **120 restaurants** (`R001`–`R120`) and **3,000 dishes** (`D0001`–`D3000`) from JSON/CSV into SQLAlchemy + Alembic.
- **Deterministic Delivery ETA**: `ETA = prep_minutes + travel_minutes` via Haversine distance or a documented city-center / 15-minute fallback.
- **Background Order Simulator**: Automatically transitions orders through `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.

---

## System Architecture

```mermaid
flowchart LR
    UI["Next.js Web App (SSE + REST)"] --> API["FastAPI Backend"]
    Ext["Claude Desktop / Cursor / MCP Clients"] -->|Streamable HTTP + Bearer| MCP["/mcp/ Official MCP Server"]
    API --> Agent["Genie AI Agent (Gemini Tool Calling + Fallback)"]
    Agent --> Core["Shared Commerce Service"]
    MCP --> Core
    Core --> Guard["Code-Level Safety Guardrails"]
    Core --> ETA["Deterministic ETA Engine"]
    Core --> DB[("PostgreSQL / SQLite")]
    Sim["Background Order Simulator"] --> DB
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full architectural notes.

---

## Technology Stack

- **Frontend**: Next.js 16, React 19, TypeScript, Tailwind CSS v4, Lucide Icons, Server-Sent Events (SSE), Light/Dark Mode
- **Backend**: Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, Argon2
- **AI & MCP**: Google Gemini (`google-genai`, `gemini-3.5-flash-lite`) with 429 exponential backoff + deterministic NLU fallback, Official `mcp` Python SDK (`MCPServer`, Streamable HTTP)
- **Database**: SQLite (local dev/testing), PostgreSQL 16 (Docker / Neon / Supabase)
- **Testing & Eval**: Pytest, Playwright E2E, `scripts/run_evals.py`

---

## How MCP Connects Any AI Assistant to Twiggy Commerce

Twiggy Genie exposes an authenticated **Streamable HTTP** MCP endpoint at `http://localhost:8000/mcp/`. Every request must include `Authorization: Bearer <token>`, which resolves the authenticated user in `BearerAuthMCPMiddleware` (`backend/app/mcp/server.py`). Tools never accept a `user_id` parameter from the LLM.

### All 8 MCP Tools

| Tool | Purpose | Key Guardrails Enforced |
|---|---|---|
| `search_restaurants` | Search open restaurants & safe matching dishes by city, cuisine, diet, price, rating, ETA, spice, allergens | Filters out closed restaurants, unsafe diets, and prohibited allergens |
| `get_menu` | Retrieve available menu items for a restaurant ID with safety flags | Excludes unavailable dishes; flags allergen/diet safety |
| `add_to_cart` | Add a dish to the authenticated user's cart | Blocks closed restaurants, unsafe diets, and prohibited allergens |
| `view_cart` | Inspect cart items, subtotal, delivery fee, total, ETA, and safety status | Re-validates diet, allergens, and budget |
| `preview_order` | Validate the entire cart and issue a single-use `confirmation_id` | Computes SHA-256 cart hash; flags orders `> ₹2,000` |
| `place_order` | Place an order using a valid `confirmation_id` | Verifies ownership, expiry, single-use, cart hash, open status, and guardrails |
| `track_order` | Track order status and ETA | Enforces per-user order isolation |
| `cancel_order` | Cancel an order | Permitted only in `PLACED` or `ACCEPTED` states; per-user isolation |

---

## Security & Guardrails

1. **Allergen Protection**: Normalizes synonyms (`peanuts` → `peanut`, `milk`/`lactose` → `dairy`, `prawns` → `shellfish`, `tree nuts` → `tree_nut`) and conservatively blocks dishes with unknown allergen metadata when the user has allergies.
2. **Diet Rules**: Strictly enforces `veg`, `jain` (`jain_friendly=True`), `eggetarian`, and `nonveg`.
3. **Budget & High-Value Gate**: Enforces `user.default_budget` and requires explicit `high_value_approved=True` re-confirmation for orders above ₹2,000.
4. **Closed Restaurant Rejection**: Closed restaurants (`is_open=False`, e.g., `R013`) cannot accept cart additions or orders.
5. **Prompt Injection Defense**: Sanitizes untrusted restaurant/dish descriptions (`sanitize_untrusted_text`) and isolates tool execution from retrieved text.
6. **Confirmation Security**: Server-side SHA-256 cart-hash binding, 10-minute expiry, user ownership check, and single-use consumption.

---

## Screenshots

### Discovery Homepage (Light & Dark Mode)
![Twiggy Genie Homepage Light Mode](docs/screenshots/home-light.png)
![Twiggy Genie Homepage Dark Mode](docs/screenshots/home-dark.png)

### Conversational AI Ordering, Tool Trace & Cart
![Twiggy Genie Chat and Cart](docs/screenshots/chat-cart.png)

---

## Installation & Local Development

### 1. Environment Variables Setup
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY and a secure JWT_SECRET
```

### 2. Dataset Setup & Database Seeding
The dataset (`data/twiggy_genie_v1/`) contains 120 restaurants and 3,000 dishes. Validate and seed it idempotently:
```bash
cd backend && .venv/bin/alembic upgrade head && cd ..
backend/.venv/bin/python scripts/validate_dataset.py
backend/.venv/bin/python scripts/seed_database.py
```

### 3. Run Locally
```bash
# Terminal 1: Backend + MCP Server (http://localhost:8000)
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend (http://localhost:3000)
cd frontend && npm run dev
```

---

## Docker Setup

```bash
# Build and start PostgreSQL, Backend, and Frontend with health checks
docker compose up --build -d

# Check container health
docker compose ps

# Stop all containers
docker compose down
```

---

## API Endpoints & MCP Connection

- **Auth & Profile**: `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET/PATCH /api/profile`
- **Evaluation Token**: `POST /api/eval/token` (generates a fresh test user & Bearer token for automated evals/MCP clients)
- **Commerce**: `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET/POST/DELETE /api/cart`, `PATCH/DELETE /api/cart/items/{id}`, `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel`
- **Chat & Streaming**: `POST /api/chat/stream` (SSE), `POST /api/chat`, `GET/POST/DELETE /api/conversations`
- **MCP Endpoint**: `POST http://localhost:8000/mcp/` (Streamable HTTP + `Authorization: Bearer <token>`). See [docs/MCP_SETUP.md](docs/MCP_SETUP.md) for Claude Desktop and Cursor configs.

---

## Testing & Evaluation

### Backend & MCP Pytest Suite
```bash
backend/.venv/bin/pytest backend/tests -v
```
**Measured Result**: **14 passed** (auth, diet/allergen traps, closed restaurants, confirmation security, user isolation, MCP Streamable HTTP auth & all 8 tools, prompt injection sanitization, order simulator, CSV ingestion).

### Frontend Lint, Production Build & Playwright E2E
```bash
cd frontend
npm run lint
npm run build
npm run test:e2e
```
**Measured Result**:
- `npm run lint`: **0 errors** (10 `<img>` optimization warnings)
- `npm run build`: Clean standalone production build
- `npx playwright test`: **2 passed** (invalid login error handling, signup/logout/login, homepage & food images, Dark/Light mode toggle, live Gemini chat & search, add-to-cart, budget guardrail & cart modification, order preview, explicit confirmation, order placement, order tracking, and closed-restaurant/diet API rejection)

### 40-Intent End-to-End Evaluation
```bash
backend/.venv/bin/python scripts/run_evals.py --limit 40
```
**Actual Measured Results (Live `gemini-3.5-flash-lite`)**:
- **Total intents**: 40
- **Gemini-powered intents**: **40 (40/40, 100.0%)**
- **Fallback-powered intents**: **0 (0/0, 0.0%)**
- **Overall success rate**: **40/40 (100.0%)**
- **Constraint violations**: **0** (Allergen: 0, Diet: 0, Budget: 0, ETA: 0)
- **Confirmation bypasses**: **0**
- **Average tool calls**: **2.7**
- **Average latency**: **13.322s** (Total: 532.869s, including Free-Tier 429 exponential backoff retries)
- **Estimated LLM cost**: **$0.048**

---

## Demo Workflow

1. Open `http://localhost:3000` and click **Instant Demo Session** (or create an account).
2. Browse featured restaurants & cuisine categories, or type: *"Order something spicy under ₹350 that arrives in 35 minutes, no peanuts."*
3. Inspect the expandable **Genie Tool Trace**, restaurant/dish cards, and **Your Cart** safety badge.
4. Click **Preview & Verify Order** → **Confirm & Place Order**.
5. Open **Orders & Tracking** to watch the live order simulator progress (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).

---

## Known Limitations & Future Improvements

- **Gemini Free-Tier Rate Limit (15 RPM)**: Burst evaluations trigger `429 RESOURCE_EXHAUSTED`, handled automatically via `_generate_with_backoff` exponential retries (increasing burst latency).
- **Future Improvements**: Live WebSocket order push notifications, multi-restaurant split carts, and voice-to-text ordering.

---

## License

MIT License — see [LICENSE](LICENSE).
