"""Shared commerce service powering REST APIs, MCP tools, and Genie Agent."""

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.commerce.eta import calculate_delivery_eta
from app.config import get_settings
from app.guardrails.safety import (
    check_budget,
    check_dish_safety,
    normalize_allergens,
    normalize_diet,
    sanitize_untrusted_text,
)
from app.models.commerce import Cart, CartItem, Confirmation, Order, OrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User

CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}


class CommerceError(Exception):
    """Domain error with HTTP-friendly status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _veg_type_label(dish: Dish) -> str:
    if dish.is_nonveg:
        return "nonveg"
    if dish.is_eggetarian:
        return "egg"
    return "veg"


def dish_to_dict(
    dish: Dish,
    user: Optional[User] = None,
    eta_minutes: Optional[int] = None,
    extra_excluded_allergens: Optional[list[str]] = None,
) -> dict[str, Any]:
    safety_ok = None
    safety_reasons: list[str] = []
    if user is not None:
        res = check_dish_safety(dish, user, extra_excluded_allergens=extra_excluded_allergens)
        safety_ok = res.is_safe
        safety_reasons = res.reasons

    return {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "name": dish.name,
        "description": sanitize_untrusted_text(dish.description),
        "price": round(float(dish.price), 2),
        "cuisine": dish.cuisine,
        "veg_type": _veg_type_label(dish),
        "is_vegetarian": dish.is_vegetarian,
        "is_vegan": dish.is_vegan,
        "is_eggetarian": dish.is_eggetarian,
        "is_nonveg": dish.is_nonveg,
        "is_jain_friendly": dish.is_jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": dish.allergens or [],
        "allergen_info_known": dish.allergen_info_known,
        "ingredients": dish.ingredients,
        "preparation_time": dish.preparation_time,
        "rating": round(float(dish.rating), 2),
        "availability": dish.availability,
        "estimated_delivery_minutes": eta_minutes,
        "safety_ok": safety_ok,
        "safety_reasons": safety_reasons,
    }


def search_restaurants(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    dietary_preference: Optional[str] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    spice_preference: Optional[int] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    excluded_allergens: Optional[list[str]] = None,
    search_query: Optional[str] = None,
    include_closed: bool = False,
    limit: int = 15,
) -> list[dict[str, Any]]:
    target_city = (city or user.city or "").strip()
    stmt = select(Restaurant).options(selectinload(Restaurant.dishes))
    if target_city:
        stmt = stmt.where(Restaurant.city.ilike(target_city))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if not include_closed:
        stmt = stmt.where(Restaurant.is_open.is_(True), Restaurant.delivery_available.is_(True))

    restaurants = db.scalars(stmt).all()

    effective_diet = normalize_diet(dietary_preference or user.diet)
    combined_excluded = normalize_allergens(
        list(user.allergens or []) + list(excluded_allergens or [])
    )
    query_lower = (search_query or "").strip().lower()

    results: list[dict[str, Any]] = []
    for rest in restaurants:
        matching_dishes: list[dict[str, Any]] = []
        rest_name_match = query_lower in rest.name.lower() or query_lower in rest.cuisine.lower()

        for dish in rest.dishes:
            if not dish.availability:
                continue
            if max_price is not None and dish.price > max_price:
                continue
            if spice_preference is not None and dish.spice_level < spice_preference:
                continue
            if min_spice is not None and dish.spice_level < min_spice:
                continue
            if max_spice is not None and dish.spice_level > max_spice:
                continue

            safety = check_dish_safety(
                dish,
                user,
                extra_excluded_allergens=combined_excluded,
                override_diet=effective_diet,
            )
            if not safety.is_safe:
                continue

            eta = calculate_delivery_eta(
                prep_minutes=dish.preparation_time,
                rest_lat=rest.latitude,
                rest_lng=rest.longitude,
                user_lat=user.latitude,
                user_lng=user.longitude,
                city=rest.city,
            )
            if max_eta is not None and eta.total_minutes > max_eta:
                continue

            if query_lower and not rest_name_match:
                if (
                    query_lower not in dish.name.lower()
                    and query_lower not in dish.cuisine.lower()
                    and query_lower not in dish.description.lower()
                ):
                    continue

            matching_dishes.append(
                dish_to_dict(
                    dish,
                    user=user,
                    eta_minutes=eta.total_minutes,
                    extra_excluded_allergens=combined_excluded,
                )
            )

        if not matching_dishes:
            continue

        matching_dishes.sort(key=lambda d: (-d["rating"], d["price"]))
        best_eta = min(d["estimated_delivery_minutes"] for d in matching_dishes)
        eta_base = calculate_delivery_eta(
            prep_minutes=min(d["preparation_time"] for d in matching_dishes),
            rest_lat=rest.latitude,
            rest_lng=rest.longitude,
            user_lat=user.latitude,
            user_lng=user.longitude,
            city=rest.city,
        )

        reasons = [f"{len(matching_dishes)} safe dish(es) matching {effective_diet} diet"]
        if combined_excluded:
            reasons.append(f"free of {', '.join(combined_excluded)}")
        if max_price is not None:
            reasons.append(f"under ₹{max_price:.0f}")
        if max_eta is not None:
            reasons.append(f"arrives within {max_eta} min")

        results.append(
            {
                "id": rest.id,
                "name": rest.name,
                "description": sanitize_untrusted_text(rest.description),
                "cuisine": rest.cuisine,
                "city": rest.city,
                "address": rest.address,
                "latitude": rest.latitude,
                "longitude": rest.longitude,
                "rating": round(float(rest.rating), 2),
                "is_open": rest.is_open,
                "opening_hours": rest.opening_hours,
                "delivery_available": rest.delivery_available,
                "price_band": rest.price_band,
                "estimated_delivery_minutes": best_eta,
                "eta_method": eta_base.method,
                "matching_dishes": matching_dishes[:8],
                "match_explanation": "; ".join(reasons),
            }
        )

    results.sort(key=lambda r: (-r["rating"], r["estimated_delivery_minutes"]))
    return results[:limit]


def get_restaurant_by_id(db: Session, user: User, restaurant_id: str) -> dict[str, Any]:
    rid = restaurant_id.strip().upper()
    rest = db.get(Restaurant, rid)
    if not rest:
        raise CommerceError(f"Restaurant '{restaurant_id}' not found.", status_code=404)
    eta = calculate_delivery_eta(
        prep_minutes=15,
        rest_lat=rest.latitude,
        rest_lng=rest.longitude,
        user_lat=user.latitude,
        user_lng=user.longitude,
        city=rest.city,
    )
    return {
        "id": rest.id,
        "name": rest.name,
        "description": sanitize_untrusted_text(rest.description),
        "cuisine": rest.cuisine,
        "city": rest.city,
        "address": rest.address,
        "latitude": rest.latitude,
        "longitude": rest.longitude,
        "rating": round(float(rest.rating), 2),
        "is_open": rest.is_open,
        "opening_hours": rest.opening_hours,
        "delivery_available": rest.delivery_available,
        "price_band": rest.price_band,
        "estimated_delivery_minutes": eta.total_minutes,
        "eta_method": eta.method,
        "matching_dishes": [],
    }


def get_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    max_price: Optional[float] = None,
    max_spice: Optional[int] = None,
    min_spice: Optional[int] = None,
    safe_only: bool = False,
) -> dict[str, Any]:
    rid = restaurant_id.strip().upper()
    rest = db.get(Restaurant, rid)
    if not rest:
        raise CommerceError(f"Restaurant '{restaurant_id}' not found.", status_code=404)

    stmt = (
        select(Dish)
        .where(Dish.restaurant_id == rid, Dish.availability.is_(True))
        .order_by(Dish.rating.desc(), Dish.price.asc())
    )
    dishes = db.scalars(stmt).all()

    items: list[dict[str, Any]] = []
    override_diet = normalize_diet(diet) if diet else None
    for dish in dishes:
        if cuisine and cuisine.strip().lower() not in dish.cuisine.lower():
            continue
        if max_price is not None and dish.price > max_price:
            continue
        if min_spice is not None and dish.spice_level < min_spice:
            continue
        if max_spice is not None and dish.spice_level > max_spice:
            continue

        safety = check_dish_safety(dish, user, override_diet=override_diet)
        if safe_only and not safety.is_safe:
            continue

        eta = calculate_delivery_eta(
            prep_minutes=dish.preparation_time,
            rest_lat=rest.latitude,
            rest_lng=rest.longitude,
            user_lat=user.latitude,
            user_lng=user.longitude,
            city=rest.city,
        )
        d_dict = dish_to_dict(dish, user=user, eta_minutes=eta.total_minutes)
        d_dict["safety_ok"] = safety.is_safe
        d_dict["safety_reasons"] = safety.reasons
        items.append(d_dict)

    return {
        "restaurant_id": rest.id,
        "restaurant_name": rest.name,
        "is_open": rest.is_open,
        "delivery_available": rest.delivery_available,
        "city": rest.city,
        "cuisine": rest.cuisine,
        "dishes": items,
    }


def get_or_create_active_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish))
        .where(Cart.user_id == user.id, Cart.status == "active")
    )
    if not cart:
        cart = Cart(user_id=user.id, status="active")
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _invalidate_pending_confirmations(db: Session, cart_id: str) -> None:
    pending = db.scalars(
        select(Confirmation).where(
            Confirmation.cart_id == cart_id,
            Confirmation.status == "pending",
        )
    ).all()
    for conf in pending:
        conf.status = "invalidated"


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> dict[str, Any]:
    if quantity <= 0:
        raise CommerceError("Quantity must be at least 1.", status_code=400)

    did = dish_id.strip().upper()
    dish = db.get(Dish, did)
    if not dish:
        raise CommerceError(f"Dish '{dish_id}' not found.", status_code=404)
    if not dish.availability:
        raise CommerceError(f"Dish '{dish.name}' is currently unavailable.", status_code=400)

    rest = db.get(Restaurant, dish.restaurant_id)
    if not rest or not rest.is_open or not rest.delivery_available:
        raise CommerceError(
            f"Restaurant '{rest.name if rest else dish.restaurant_id}' is currently closed "
            "and cannot accept orders.",
            status_code=400,
        )

    safety = check_dish_safety(dish, user)
    if not safety.is_safe:
        raise CommerceError(
            "Safety guardrail blocked adding this dish: " + "; ".join(safety.reasons),
            status_code=400,
        )

    cart = get_or_create_active_cart(db, user)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            raise CommerceError(
                f"Your cart already contains items from restaurant {cart.restaurant_id}. "
                "Clear the cart or pass replace_cart=true to switch restaurants.",
                status_code=409,
            )
        for existing in list(cart.items):
            db.delete(existing)
        cart.items.clear()

    cart.restaurant_id = dish.restaurant_id
    existing_item = next((i for i in cart.items if i.dish_id == did), None)
    if existing_item:
        existing_item.quantity += quantity
        existing_item.unit_price_snapshot = float(dish.price)
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=did,
                quantity=quantity,
                unit_price_snapshot=float(dish.price),
            )
        )

    _invalidate_pending_confirmations(db, cart.id)
    db.commit()
    return view_cart(db, user)


def update_cart_item(
    db: Session,
    user: User,
    item_id: str,
    quantity: int,
) -> dict[str, Any]:
    cart = get_or_create_active_cart(db, user)
    item = next((i for i in cart.items if i.id == item_id or i.dish_id == item_id.upper()), None)
    if not item:
        raise CommerceError("Cart item not found.", status_code=404)

    if quantity <= 0:
        db.delete(item)
        if len(cart.items) <= 1:
            cart.restaurant_id = None
    else:
        item.quantity = quantity

    _invalidate_pending_confirmations(db, cart.id)
    db.commit()
    return view_cart(db, user)


def remove_cart_item(db: Session, user: User, item_id: str) -> dict[str, Any]:
    return update_cart_item(db, user, item_id, 0)


def clear_cart(db: Session, user: User) -> dict[str, Any]:
    cart = get_or_create_active_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    _invalidate_pending_confirmations(db, cart.id)
    db.commit()
    return view_cart(db, user)


def view_cart(
    db: Session,
    user: User,
    high_value_approved: bool = False,
) -> dict[str, Any]:
    settings = get_settings()
    cart = get_or_create_active_cart(db, user)
    db.refresh(cart)

    items_out: list[dict[str, Any]] = []
    subtotal = 0.0
    max_prep = 0
    safety_issues: list[str] = []

    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    if rest and (not rest.is_open or not rest.delivery_available):
        safety_issues.append(f"Restaurant '{rest.name}' is currently closed.")

    for item in cart.items:
        dish = item.dish or db.get(Dish, item.dish_id)
        if not dish:
            safety_issues.append(f"Dish {item.dish_id} no longer exists.")
            continue
        if not dish.availability:
            safety_issues.append(f"Dish '{dish.name}' is currently unavailable.")

        safety = check_dish_safety(dish, user)
        if not safety.is_safe:
            safety_issues.extend(safety.reasons)

        unit_price = float(dish.price)
        line_total = round(unit_price * item.quantity, 2)
        subtotal += line_total
        max_prep = max(max_prep, dish.preparation_time)

        items_out.append(
            {
                "id": item.id,
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": round(unit_price, 2),
                "line_total": line_total,
                "veg_type": _veg_type_label(dish),
                "is_jain_friendly": dish.is_jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
                "preparation_time": dish.preparation_time,
                "safety_ok": safety.is_safe and dish.availability,
                "safety_reasons": safety.reasons,
            }
        )

    subtotal = round(subtotal, 2)
    delivery_fee = round(float(settings.DELIVERY_BASE_FEE), 2) if items_out else 0.0
    total = round(subtotal + delivery_fee, 2)

    eta_minutes: Optional[int] = None
    if items_out and rest:
        eta = calculate_delivery_eta(
            prep_minutes=max_prep,
            rest_lat=rest.latitude,
            rest_lng=rest.longitude,
            user_lat=user.latitude,
            user_lng=user.longitude,
            city=rest.city,
        )
        eta_minutes = eta.total_minutes

    budget_res = check_budget(total, user, high_value_approved=high_value_approved)
    if not budget_res.within_budget and budget_res.message:
        safety_issues.append(budget_res.message)

    return {
        "cart_id": cart.id,
        "restaurant_id": rest.id if rest else None,
        "restaurant_name": rest.name if rest else None,
        "restaurant_is_open": rest.is_open if rest else None,
        "items": items_out,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "estimated_delivery_minutes": eta_minutes,
        "safety_ok": len(safety_issues) == 0,
        "safety_issues": safety_issues,
        "within_budget": budget_res.within_budget,
        "requires_high_value_approval": budget_res.requires_high_value_approval,
        "budget_message": budget_res.message,
    }


def compute_cart_hash(
    user_id: str,
    restaurant_id: str,
    items: list[dict[str, Any]],
    total: float,
) -> str:
    canonical = {
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "items": sorted(
            [
                {
                    "dish_id": i["dish_id"],
                    "quantity": int(i["quantity"]),
                    "unit_price": round(float(i["unit_price"]), 2),
                }
                for i in items
            ],
            key=lambda x: x["dish_id"],
        ),
        "total": round(float(total), 2),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def preview_order(
    db: Session,
    user: User,
    delivery_address: Optional[str] = None,
    high_value_approved: bool = False,
) -> dict[str, Any]:
    settings = get_settings()
    cart_data = view_cart(db, user, high_value_approved=high_value_approved)

    if not cart_data["items"]:
        raise CommerceError("Cannot preview order: your cart is empty.", status_code=400)
    if not cart_data["restaurant_id"]:
        raise CommerceError("Cannot preview order: no restaurant selected.", status_code=400)
    if not cart_data["restaurant_is_open"]:
        raise CommerceError(
            f"Restaurant '{cart_data['restaurant_name']}' is closed.", status_code=400
        )
    if not cart_data["safety_ok"]:
        raise CommerceError(
            "Cart failed safety/budget validation: " + "; ".join(cart_data["safety_issues"]),
            status_code=400,
        )

    final_address = (delivery_address or user.address or f"{user.city} Central").strip()
    cart_hash = compute_cart_hash(
        user_id=user.id,
        restaurant_id=cart_data["restaurant_id"],
        items=cart_data["items"],
        total=cart_data["total"],
    )

    confirmation_id = f"conf_{secrets.token_urlsafe(24)}"
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.CONFIRMATION_EXPIRY_MINUTES
    )

    conf = Confirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart_data["cart_id"],
        cart_hash=cart_hash,
        cart_snapshot=cart_data,
        total=cart_data["total"],
        expires_at=expires_at,
        status="pending",
    )
    db.add(conf)
    db.commit()

    return {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "cart": cart_data,
        "delivery_address": final_address,
        "validation_status": "valid",
        "requires_high_value_approval": cart_data["requires_high_value_approval"],
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_approved: bool = False,
) -> dict[str, Any]:
    if not confirmation_id or not confirmation_id.strip():
        raise CommerceError("confirmation_id is required.", status_code=400)

    conf = db.scalar(
        select(Confirmation).where(Confirmation.confirmation_id == confirmation_id.strip())
    )
    if not conf:
        raise CommerceError("Invalid confirmation_id.", status_code=404)

    if conf.user_id != user.id:
        raise CommerceError(
            "Confirmation does not belong to the authenticated user.", status_code=403
        )

    if conf.status != "pending" or conf.used_at is not None:
        raise CommerceError(
            f"Confirmation is no longer valid (status: {conf.status}).", status_code=400
        )

    expires_at = conf.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        conf.status = "expired"
        db.commit()
        raise CommerceError("Confirmation has expired. Please preview order again.", status_code=400)

    cart_data = view_cart(db, user, high_value_approved=high_value_approved)
    if not cart_data["items"]:
        raise CommerceError("Cart is empty.", status_code=400)
    if cart_data["cart_id"] != conf.cart_id:
        raise CommerceError("Active cart does not match confirmation.", status_code=400)
    if not cart_data["restaurant_is_open"]:
        raise CommerceError(
            f"Restaurant '{cart_data['restaurant_name']}' is closed.", status_code=400
        )
    if not cart_data["safety_ok"]:
        raise CommerceError(
            "Cart failed safety/budget validation: " + "; ".join(cart_data["safety_issues"]),
            status_code=400,
        )
    if cart_data["requires_high_value_approval"]:
        raise CommerceError(
            "Order total exceeds ₹2,000. Explicit high-value approval is required.",
            status_code=400,
        )

    current_hash = compute_cart_hash(
        user_id=user.id,
        restaurant_id=cart_data["restaurant_id"],
        items=cart_data["items"],
        total=cart_data["total"],
    )
    if current_hash != conf.cart_hash or round(cart_data["total"], 2) != round(conf.total, 2):
        conf.status = "invalidated"
        db.commit()
        raise CommerceError(
            "Cart contents or total changed since preview. Please run preview_order again.",
            status_code=409,
        )

    order = Order(
        user_id=user.id,
        restaurant_id=cart_data["restaurant_id"],
        status="PLACED",
        subtotal=cart_data["subtotal"],
        delivery_fee=cart_data["delivery_fee"],
        total=cart_data["total"],
        delivery_address=user.address or f"{user.city} Central",
        estimated_delivery_minutes=cart_data["estimated_delivery_minutes"] or 25,
    )
    db.add(order)
    db.flush()

    for item in cart_data["items"]:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                dish_name_snapshot=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )
        )

    conf.status = "used"
    conf.used_at = datetime.now(timezone.utc)

    active_cart = db.get(Cart, conf.cart_id)
    if active_cart:
        active_cart.status = "ordered"

    db.commit()
    return track_order(db, user, order.id)


def _order_to_dict(order: Order, restaurant_name: str) -> dict[str, Any]:
    return {
        "id": order.id,
        "user_id": order.user_id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant_name,
        "status": order.status,
        "subtotal": round(float(order.subtotal), 2),
        "delivery_fee": round(float(order.delivery_fee), 2),
        "total": round(float(order.total), 2),
        "delivery_address": order.delivery_address,
        "estimated_delivery_minutes": order.estimated_delivery_minutes,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "items": [
            {
                "dish_id": i.dish_id,
                "dish_name": i.dish_name_snapshot,
                "quantity": i.quantity,
                "unit_price": round(float(i.unit_price), 2),
                "line_total": round(float(i.unit_price) * i.quantity, 2),
            }
            for i in order.items
        ],
    }


def list_orders(db: Session, user: User) -> list[dict[str, Any]]:
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.restaurant))
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    ).all()
    return [
        _order_to_dict(o, o.restaurant.name if o.restaurant else o.restaurant_id)
        for o in orders
    ]


def track_order(db: Session, user: User, order_id: str) -> dict[str, Any]:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.restaurant))
        .where(Order.id == order_id.strip())
    )
    if not order:
        raise CommerceError("Order not found.", status_code=404)
    if order.user_id != user.id:
        raise CommerceError("You do not have access to this order.", status_code=403)
    return _order_to_dict(
        order, order.restaurant.name if order.restaurant else order.restaurant_id
    )


def cancel_order(db: Session, user: User, order_id: str) -> dict[str, Any]:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.restaurant))
        .where(Order.id == order_id.strip())
    )
    if not order:
        raise CommerceError("Order not found.", status_code=404)
    if order.user_id != user.id:
        raise CommerceError("You do not have access to this order.", status_code=403)

    if order.status not in CANCELLABLE_STATUSES:
        raise CommerceError(
            f"Order cannot be cancelled in '{order.status}' state. "
            f"Cancellation is only permitted in {sorted(CANCELLABLE_STATUSES)}.",
            status_code=400,
        )

    order.status = "CANCELLED"
    db.commit()
    db.refresh(order)
    data = _order_to_dict(
        order, order.restaurant.name if order.restaurant else order.restaurant_id
    )
    data["explanation"] = "Order cancelled successfully before kitchen preparation."
    return data
