"""Twiggy Commerce REST API endpoints (restaurants, menu, cart, orders)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.security import get_current_user
from app.commerce import service as commerce
from app.commerce.service import CommerceError
from app.database.session import get_db
from app.models.user import User
from app.schemas.commerce import (
    AddToCartRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
    UpdateCartItemRequest,
)

router = APIRouter(prefix="/api", tags=["commerce"])


def _handle_commerce_error(exc: CommerceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("/restaurants")
def list_restaurants(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, ge=1),
    spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    exclude_allergen: Optional[list[str]] = Query(default=None),
    q: Optional[str] = Query(default=None),
    include_closed: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        restaurants = commerce.search_restaurants(
            db=db,
            user=user,
            city=city,
            cuisine=cuisine,
            dietary_preference=diet,
            max_price=max_price,
            min_rating=min_rating,
            max_eta=max_eta,
            spice_preference=spice_level,
            excluded_allergens=exclude_allergen,
            search_query=q,
            include_closed=include_closed,
            limit=limit,
        )
        return {"restaurants": restaurants, "count": len(restaurants)}
    except (CommerceError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.get_restaurant_by_id(db, user, restaurant_id)
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    safe_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.get_menu(
            db=db,
            user=user,
            restaurant_id=restaurant_id,
            cuisine=cuisine,
            diet=diet,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            safe_only=safe_only,
        )
    except (CommerceError, ValueError) as exc:
        code = exc.status_code if isinstance(exc, CommerceError) else 400
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/cart")
def get_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.view_cart(db, user)


@router.post("/cart/items")
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.add_to_cart(
            db=db,
            user=user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_cart=payload.replace_cart,
        )
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.patch("/cart/items/{item_id}")
def patch_cart_item(
    item_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.update_cart_item(db, user, item_id, payload.quantity)
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.delete("/cart/items/{item_id}")
def delete_cart_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.remove_cart_item(db, user, item_id)
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.delete("/cart")
def delete_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.clear_cart(db, user)


@router.post("/orders/preview")
def preview_order_endpoint(
    payload: PreviewOrderRequest = PreviewOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.preview_order(
            db=db,
            user=user,
            delivery_address=payload.delivery_address,
            high_value_approved=payload.high_value_approved,
        )
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.post("/orders")
def place_order_endpoint(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.place_order(
            db=db,
            user=user,
            confirmation_id=payload.confirmation_id,
            high_value_approved=payload.high_value_approved,
        )
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.get("/orders")
def list_orders_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = commerce.list_orders(db, user)
    return {"orders": orders, "count": len(orders)}


@router.get("/orders/{order_id}")
def get_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.track_order(db, user, order_id)
    except CommerceError as exc:
        raise _handle_commerce_error(exc)


@router.post("/orders/{order_id}/cancel")
def cancel_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.cancel_order(db, user, order_id)
    except CommerceError as exc:
        raise _handle_commerce_error(exc)
