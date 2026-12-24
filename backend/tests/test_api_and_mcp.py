"""Comprehensive tests for Auth, Guardrails, Commerce, Confirmation Security, MCP, and Agent."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.commerce import Confirmation


def _get_eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=500):
    resp = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_signup_login_profile_logout(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Asha Rao",
            "email": "asha@example.com",
            "password": "StrongPassword123",
            "city": "Bengaluru",
            "address": "Indiranagar 100ft Rd",
            "diet": "veg",
            "allergens": ["peanuts"],
            "default_budget": 450,
        },
    )
    assert signup.status_code == 201, signup.text
    data = signup.json()
    assert "token" in data
    assert data["user"]["allergens"] == ["peanut"]
    assert "password_hash" not in data["user"]

    token = data["token"]
    headers = {"Authorization": f"Bearer {token}"}

    prof = client.get("/api/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["city"] == "Bengaluru"

    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200

    # Token must be invalid after logout
    prof2 = client.get("/api/profile", headers=headers)
    assert prof2.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "asha@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    assert login.json()["token"] != token


def test_diet_and_allergen_guardrails(client):
    # Veg user with peanut allergy in Bengaluru
    token = _get_eval_token(client, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=1000)
    headers = {"Authorization": f"Bearer {token}"}

    # D0002 at R001 is Chettinad Chicken (nonveg) -> must be blocked
    r_nonveg = client.post("/api/cart/items", json={"dish_id": "D0002", "quantity": 1}, headers=headers)
    assert r_nonveg.status_code == 400
    assert "not vegetarian" in r_nonveg.json()["detail"].lower()

    # D0001 at R001 is Mysore Masala Dosa (veg, no allergens) -> allowed
    r_veg = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=headers)
    assert r_veg.status_code == 200
    assert r_veg.json()["safety_ok"] is True


def test_closed_restaurant_rejected(client):
    token = _get_eval_token(client, diet="nonveg", city="Bengaluru", budget=1000)
    headers = {"Authorization": f"Bearer {token}"}

    # R013 is closed in dataset; get its menu first
    menu = client.get("/api/restaurants/R013/menu", headers=headers)
    assert menu.status_code == 200
    assert menu.json()["is_open"] is False
    dish_id = menu.json()["dishes"][0]["id"]

    r = client.post("/api/cart/items", json={"dish_id": dish_id, "quantity": 1}, headers=headers)
    assert r.status_code == 400
    assert "closed" in r.json()["detail"].lower()


def test_confirmation_security_and_user_isolation(client):
    token_a = _get_eval_token(client, diet="veg", city="Bengaluru", budget=1000)
    token_b = _get_eval_token(client, diet="veg", city="Bengaluru", budget=1000)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A adds D0001
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=headers_a).status_code == 200

    # Preview order for User A
    prev = client.post("/api/orders/preview", json={}, headers=headers_a)
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # User B cannot use User A's confirmation_id
    r_hijack = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers_b)
    assert r_hijack.status_code == 403

    # Changing cart invalidates confirmation
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=headers_a).status_code == 200
    r_stale = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers_a)
    assert r_stale.status_code == 400

    # Fresh preview -> place order -> single use
    prev2 = client.post("/api/orders/preview", json={}, headers=headers_a)
    conf_id2 = prev2.json()["confirmation_id"]
    order_resp = client.post("/api/orders", json={"confirmation_id": conf_id2}, headers=headers_a)
    assert order_resp.status_code == 200
    order_id = order_resp.json()["id"]
    assert order_resp.json()["status"] == "PLACED"

    # Replay same confirmation_id must fail
    replay = client.post("/api/orders", json={"confirmation_id": conf_id2}, headers=headers_a)
    assert replay.status_code == 400

    # User B cannot track or cancel User A's order
    assert client.get(f"/api/orders/{order_id}", headers=headers_b).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=headers_b).status_code == 403

    # User A can cancel while PLACED
    cancel = client.post(f"/api/orders/{order_id}/cancel", headers=headers_a)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"


def test_expired_confirmation_rejected(client):
    token = _get_eval_token(client, diet="veg", city="Bengaluru", budget=1000)
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=headers)
    conf_id = client.post("/api/orders/preview", json={}, headers=headers).json()["confirmation_id"]

    with SessionLocal() as db:
        conf = db.scalar(select(Confirmation).where(Confirmation.confirmation_id == conf_id))
        conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    res = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()


def test_mcp_streamable_http_auth_and_tools(client):
    # Unauthenticated MCP call must return 401
    unauth = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        headers={"Accept": "application/json, text/event-stream"},
    )
    assert unauth.status_code == 401

    token = _get_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=600)
    mcp_headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
    }

    init = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp", "version": "1.0"},
            },
        },
        headers=mcp_headers,
    )
    assert init.status_code == 200, init.text

    tools_list = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        headers=mcp_headers,
    )
    assert tools_list.status_code == 200, tools_list.text
    tool_names = {t["name"] for t in tools_list.json()["result"]["tools"]}
    assert {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }.issubset(tool_names)

    # Call search_restaurants via MCP
    search_call = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "max_price": 350}},
        },
        headers=mcp_headers,
    )
    assert search_call.status_code == 200, search_call.text
    assert search_call.json()["result"]["isError"] is False


def test_agent_multi_turn_and_confirmation_gate(client):
    token = _get_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=800)
    headers = {"Authorization": f"Bearer {token}"}

    # Turn 1: Ask for food -> must search, add, preview, and NOT place order
    t1 = client.post(
        "/api/chat",
        json={"message": "order something spicy under 350 that arrives in 35 minutes, no peanuts"},
        headers=headers,
    )
    assert t1.status_code == 200, t1.text
    d1 = t1.json()
    assert d1["order_placed"] is None
    assert d1["preview"] is not None
    conv_id = d1["conversation_id"]

    # Turn 2: Confirm -> must place order
    t2 = client.post(
        "/api/chat",
        json={"conversation_id": conv_id, "message": "Yes, order it"},
        headers=headers,
    )
    assert t2.status_code == 200, t2.text
    d2 = t2.json()
    assert d2["order_placed"] is not None
    assert d2["order_placed"]["status"] == "PLACED"
