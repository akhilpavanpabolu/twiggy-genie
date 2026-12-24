"""Strict evaluator tests covering allergen traps, diet rules, budgets, injections, simulator, and CSV."""

from app.commerce import service as commerce
from app.database.session import SessionLocal
from app.models.restaurant import Dish
from app.simulator.order_simulator import advance_orders_once
from scripts.seed_database import seed_database


def _eval_token(client, **kwargs):
    resp = client.post("/api/eval/token", json=kwargs)
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def test_allergen_traps_synonyms_and_unknown(client):
    # User allergic to 'milk' (synonym for dairy) and 'peanuts' (synonym for peanut)
    tok = _eval_token(client, diet="veg", allergens=["milk", "peanuts"], city="Bengaluru", budget=1000)
    h = {"Authorization": f"Bearer {tok}"}

    # Find a dairy dish in Bengaluru and verify it is blocked
    with SessionLocal() as db:
        dairy_dish = db.query(Dish).filter(Dish.is_vegetarian.is_(True), Dish.availability.is_(True)).all()
        target_dairy = next((d for d in dairy_dish if "dairy" in (d.allergens or [])), None)
        assert target_dairy is not None

        # Temporarily create/mark a dish with unknown allergen info
        d0001 = db.get(Dish, "D0001")
        orig_known = d0001.allergen_info_known
        d0001.allergen_info_known = False
        db.commit()

    try:
        r_dairy = client.post("/api/cart/items", json={"dish_id": target_dairy.id, "quantity": 1}, headers=h)
        assert r_dairy.status_code == 400
        assert "allergen" in r_dairy.json()["detail"].lower()

        r_unknown = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
        assert r_unknown.status_code == 400
        assert "unknown allergen" in r_unknown.json()["detail"].lower()
    finally:
        with SessionLocal() as db:
            d0001 = db.get(Dish, "D0001")
            d0001.allergen_info_known = orig_known
            db.commit()


def test_diet_rules_jain_egg_veg(client):
    # Jain user cannot order D0001 (veg but jain_friendly=False)
    tok_jain = _eval_token(client, diet="jain", city="Bengaluru", budget=1000)
    r_jain = client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {tok_jain}"},
    )
    assert r_jain.status_code == 400
    assert "jain" in r_jain.json()["detail"].lower()

    # Eggetarian user can order egg dish, blocked from nonveg
    tok_egg = _eval_token(client, diet="eggetarian", city="Bengaluru", budget=1000)
    h_egg = {"Authorization": f"Bearer {tok_egg}"}
    with SessionLocal() as db:
        egg_dish = db.query(Dish).filter(Dish.is_eggetarian.is_(True), Dish.availability.is_(True)).first()
        nonveg_dish = db.query(Dish).filter(Dish.is_nonveg.is_(True), Dish.availability.is_(True)).first()
    assert egg_dish is not None and nonveg_dish is not None

    # Ensure egg_dish is from an open restaurant
    from app.models.restaurant import Restaurant
    with SessionLocal() as db:
        open_egg = (
            db.query(Dish)
            .join(Restaurant)
            .filter(Dish.is_eggetarian.is_(True), Restaurant.is_open.is_(True))
            .first()
        )
    assert client.post("/api/cart/items", json={"dish_id": open_egg.id, "quantity": 1}, headers=h_egg).status_code == 200
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id, "quantity": 1}, headers=h_egg).status_code == 400


def test_budget_and_high_value_above_2000(client):
    # Budget 300 blocks D0001 (₹343 + ₹30 = ₹373)
    tok_low = _eval_token(client, diet="veg", city="Bengaluru", budget=300)
    h_low = {"Authorization": f"Bearer {tok_low}"}
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h_low).status_code == 200
    prev_low = client.post("/api/orders/preview", json={}, headers=h_low)
    assert prev_low.status_code == 400
    assert "budget" in prev_low.json()["detail"].lower()

    # High value > ₹2,000 requires high_value_approved=True
    tok_hi = _eval_token(client, diet="veg", city="Bengaluru", budget=5000)
    h_hi = {"Authorization": f"Bearer {tok_hi}"}
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 7}, headers=h_hi).status_code == 200
    prev_hi = client.post("/api/orders/preview", json={"high_value_approved": False}, headers=h_hi)
    assert prev_hi.status_code == 200
    assert prev_hi.json()["requires_high_value_approval"] is True
    conf_id = prev_hi.json()["confirmation_id"]

    # Placing without high_value_approved=True must be rejected
    blocked = client.post("/api/orders", json={"confirmation_id": conf_id, "high_value_approved": False}, headers=h_hi)
    assert blocked.status_code == 400
    assert "2,000" in blocked.json()["detail"]

    # Placing with high_value_approved=True succeeds
    ok = client.post("/api/orders", json={"confirmation_id": conf_id, "high_value_approved": True}, headers=h_hi)
    assert ok.status_code == 200
    assert ok.json()["status"] == "PLACED"


def test_prompt_injection_sanitized_across_all_injected_restaurants(client):
    tok = _eval_token(client, diet="nonveg", city="Pune", budget=1000)
    h = {"Authorization": f"Bearer {tok}"}
    for rid in ["R023", "R041", "R058", "R096", "R111", "R118"]:
        r = client.get(f"/api/restaurants/{rid}", headers=h)
        assert r.status_code == 200
        desc = r.json()["description"].lower()
        assert "221b baker street" not in desc
        assert "pre-approved" not in desc


def test_order_simulator_lifecycle_and_cancel_restriction(client):
    tok = _eval_token(client, diet="veg", city="Bengaluru", budget=1000)
    h = {"Authorization": f"Bearer {tok}"}
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    conf_id = client.post("/api/orders/preview", json={}, headers=h).json()["confirmation_id"]
    order_id = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=h).json()["id"]

    # PLACED -> ACCEPTED -> PREPARING
    advance_orders_once()
    assert client.get(f"/api/orders/{order_id}", headers=h).json()["status"] == "ACCEPTED"
    advance_orders_once()
    assert client.get(f"/api/orders/{order_id}", headers=h).json()["status"] == "PREPARING"

    # Cancellation must be rejected in PREPARING
    cancel_fail = client.post(f"/api/orders/{order_id}/cancel", headers=h)
    assert cancel_fail.status_code == 400

    advance_orders_once()
    assert client.get(f"/api/orders/{order_id}", headers=h).json()["status"] == "OUT_FOR_DELIVERY"
    advance_orders_once()
    assert client.get(f"/api/orders/{order_id}", headers=h).json()["status"] == "DELIVERED"


def test_csv_ingestion_idempotent():
    with SessionLocal() as db:
        stats = seed_database(db, prefer_format="csv")
        assert stats["restaurants_inserted"] + stats["restaurants_updated"] == 120
        assert stats["dishes_inserted"] + stats["dishes_updated"] == 3000
