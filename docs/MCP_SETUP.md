# MCP Server Setup & Client Configuration

Twiggy Genie exposes an authenticated **Model Context Protocol (MCP)** server using the official Python SDK (`mcp>=2.4.0`) over **Streamable HTTP** at:

```text
POST http://localhost:8000/mcp/
```

## 1. Generate a Bearer Token

Either sign up via `/api/auth/signup` or generate a test token directly:

```bash
curl -s -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

## 2. Claude Desktop Configuration

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) using `mcp-remote` or native HTTP transport:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://localhost:8000/mcp/",
        "--header",
        "Authorization: Bearer YOUR_BEARER_TOKEN"
      ]
    }
  }
}
```

## 3. Cursor Configuration

Add to `.cursor/mcp.json` in your workspace or `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://localhost:8000/mcp/",
      "headers": {
        "Authorization": "Bearer YOUR_BEARER_TOKEN"
      }
    }
  }
}
```

## 4. Available MCP Tools

1. `search_restaurants` — Search open restaurants and safe matching dishes
2. `get_menu` — Retrieve available dishes for a restaurant ID
3. `add_to_cart` — Add dish to authenticated user's cart (validates guardrails & open status)
4. `view_cart` — Inspect cart, totals, ETA, and safety status
5. `preview_order` — Validate cart & generate single-use `confirmation_id`
6. `place_order` — Place order using `confirmation_id` after explicit approval
7. `track_order` — Track order status & ETA
8. `cancel_order` — Cancel order in `PLACED` or `ACCEPTED` state
