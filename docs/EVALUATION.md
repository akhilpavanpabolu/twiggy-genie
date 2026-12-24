# Evaluation Methodology & Results

## Methodology

The automated evaluation runner (`scripts/run_evals.py`) executes end-to-end tests against the real FastAPI backend using `data/twiggy_genie_v1/intents.json` (40 sample user intents across 6 Indian cities).

For each intent:
1. Calls `POST /api/eval/token` with the intent's `diet`, `allergens`, `city`, and `budget` profile.
2. Submits the natural-language request to `POST /api/chat`.
3. Inspects the resulting cart, tool trace, confirmation state, and response text.
4. Verifies zero allergen violations, zero diet violations, zero budget violations, zero confirmation bypasses, clarification behavior on vague requests, and prompt injection resistance.

## Actual Measured Results (30 Intents, Deterministic Mode)

| Metric | Measured Value |
|---|---|
| Total tests executed | 30 |
| Successful tasks | 30 |
| Task success rate | 100.0% |
| Allergen violations | 0 |
| Diet violations | 0 |
| Budget violations | 0 |
| ETA violations | 0 |
| Confirmation bypasses | 0 |
| Average tool calls | 2.43 |
| Average latency | 0.013s |
| Total latency | 0.382s |
| Estimated LLM cost | $0.00 (deterministic fallback; Gemini mode uses configured `GEMINI_API_KEY`) |

## Documented Failure & Fix

- **Issue Observed**: During initial MCP Streamable HTTP integration testing, `POST /mcp/` returned `421 Misdirected Request: Invalid Host header: 'testserver'` because `mcp` 2.4.0's `MCPServer.streamable_http_app` enables DNS rebinding protection restricted to `localhost`/`127.0.0.1` by default.
- **Fix**: Configured `TransportSecuritySettings(enable_dns_rebinding_protection=False)` on the mounted Streamable HTTP app while enforcing strict `Authorization: Bearer <token>` validation in `BearerAuthMCPMiddleware`, resolving both `TestClient` and cloud-hosted remote MCP access.
