"""Official MCP Server using Streamable HTTP transport and Bearer token auth."""

import contextvars
import json
from typing import Any, Optional

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.auth.security import authenticate_bearer_token
from app.commerce import service as commerce
from app.commerce.service import CommerceError
from app.database.session import SessionLocal
from app.models.user import User

_current_mcp_user_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_mcp_user_id", default=None
)


def _get_authenticated_user(db) -> User:
    user_id = _current_mcp_user_id.get()
    if not user_id:
        raise CommerceError("Unauthorized: missing authenticated MCP user context.", status_code=401)
    user = db.get(User, user_id)
    if not user:
        raise CommerceError("Unauthorized: user not found.", status_code=401)
    return user


# Typed tool output schemas
class SearchRestaurantsOutput(BaseModel):
    restaurants: list[dict[str, Any]]
    count: int


class GetMenuOutput(BaseModel):
    restaurant_id: str
    restaurant_name: str
    is_open: bool
    delivery_available: bool
    city: str
    cuisine: str
    dishes: list[dict[str, Any]]


class CartActionOutput(BaseModel):
    cart_id: str
    restaurant_id: Optional[str]
    restaurant_name: Optional[str]
    restaurant_is_open: Optional[bool]
    items: list[dict[str, Any]]
    subtotal: float
    delivery_fee: float
    total: float
    estimated_delivery_minutes: Optional[int]
    safety_ok: bool
    safety_issues: list[str]
    within_budget: bool
    requires_high_value_approval: bool
    budget_message: Optional[str] = None


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    expires_at: str
    cart: dict[str, Any]
    delivery_address: str
    validation_status: str
    requires_high_value_approval: bool


class OrderOutput(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    subtotal: float
    delivery_fee: float
    total: float
    delivery_address: str
    estimated_delivery_minutes: int
    created_at: str
    updated_at: str
    items: list[dict[str, Any]]
    explanation: Optional[str] = None


mcp_server = MCPServer(
    name="Twiggy Genie MCP Server",
    instructions=(
        "AI food ordering tools for Twiggy Genie. Always search restaurants/menus, "
        "respect user diet and allergen guardrails, call preview_order to obtain a "
        "confirmation_id, and only call place_order after explicit user confirmation."
    ),
)


@mcp_server.tool(
    name="search_restaurants",
    description=(
        "Search open restaurants and safe matching dishes by city, cuisine, diet, "
        "max price, min rating, max ETA, spice level, excluded allergens, and query."
    ),
)
def tool_search_restaurants(
    city: Optional[str] = Field(default=None, description="City name (e.g. Bengaluru, Mumbai)"),
    cuisine: Optional[str] = Field(default=None, description="Cuisine filter (e.g. South Indian)"),
    dietary_preference: Optional[str] = Field(
        default=None, description="veg, jain, eggetarian, or nonveg"
    ),
    max_price: Optional[float] = Field(default=None, ge=0, description="Maximum dish price in INR"),
    min_rating: Optional[float] = Field(default=None, ge=0, le=5, description="Minimum rating 0-5"),
    max_eta: Optional[int] = Field(default=None, ge=1, description="Maximum delivery ETA in minutes"),
    spice_preference: Optional[int] = Field(
        default=None, ge=0, le=5, description="Minimum spice level 0-5"
    ),
    excluded_allergens: Optional[list[str]] = Field(
        default=None, description="Allergens to exclude (e.g. ['peanut', 'dairy'])"
    ),
    search_query: Optional[str] = Field(default=None, description="Keyword in restaurant or dish name"),
) -> SearchRestaurantsOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        results = commerce.search_restaurants(
            db=db,
            user=user,
            city=city,
            cuisine=cuisine,
            dietary_preference=dietary_preference,
            max_price=max_price,
            min_rating=min_rating,
            max_eta=max_eta,
            spice_preference=spice_preference,
            excluded_allergens=excluded_allergens,
            search_query=search_query,
        )
        return SearchRestaurantsOutput(restaurants=results, count=len(results))


@mcp_server.tool(
    name="get_menu",
    description="Retrieve available menu dishes for a restaurant with optional filters and safety status.",
)
def tool_get_menu(
    restaurant_id: str = Field(description="Restaurant ID (e.g. R001)"),
    cuisine: Optional[str] = Field(default=None, description="Optional cuisine filter"),
    diet: Optional[str] = Field(default=None, description="Optional diet filter"),
    max_price: Optional[float] = Field(default=None, ge=0, description="Maximum dish price in INR"),
) -> GetMenuOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        menu = commerce.get_menu(
            db=db,
            user=user,
            restaurant_id=restaurant_id,
            cuisine=cuisine,
            diet=diet,
            max_price=max_price,
        )
        return GetMenuOutput(**menu)


@mcp_server.tool(
    name="add_to_cart",
    description="Add a dish to the authenticated user's cart after validating availability and safety guardrails.",
)
def tool_add_to_cart(
    dish_id: str = Field(description="Dish ID (e.g. D0001)"),
    quantity: int = Field(default=1, ge=1, le=50, description="Quantity to add"),
    replace_cart: bool = Field(
        default=False,
        description="Set true to clear existing items if switching restaurants",
    ),
) -> CartActionOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        cart = commerce.add_to_cart(
            db=db,
            user=user,
            dish_id=dish_id,
            quantity=quantity,
            replace_cart=replace_cart,
        )
        return CartActionOutput(**cart)


@mcp_server.tool(
    name="view_cart",
    description="View the authenticated user's active cart, totals, ETA, and safety validation status.",
)
def tool_view_cart() -> CartActionOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        cart = commerce.view_cart(db=db, user=user)
        return CartActionOutput(**cart)


@mcp_server.tool(
    name="preview_order",
    description=(
        "Validate the entire cart and generate a short-lived, single-use confirmation_id "
        "required before calling place_order."
    ),
)
def tool_preview_order(
    delivery_address: Optional[str] = Field(
        default=None, description="Optional override delivery address"
    ),
    high_value_approved: bool = Field(
        default=False,
        description="Set true only after user explicitly approves orders over ₹2,000",
    ),
) -> PreviewOrderOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        preview = commerce.preview_order(
            db=db,
            user=user,
            delivery_address=delivery_address,
            high_value_approved=high_value_approved,
        )
        return PreviewOrderOutput(**preview)


@mcp_server.tool(
    name="place_order",
    description=(
        "Place an order using a valid confirmation_id issued by preview_order. "
        "Never call without explicit user confirmation."
    ),
)
def tool_place_order(
    confirmation_id: str = Field(description="Confirmation ID returned by preview_order"),
    high_value_approved: bool = Field(
        default=False,
        description="Set true only if user explicitly approved orders over ₹2,000",
    ),
) -> OrderOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = commerce.place_order(
            db=db,
            user=user,
            confirmation_id=confirmation_id,
            high_value_approved=high_value_approved,
        )
        return OrderOutput(**order)


@mcp_server.tool(
    name="track_order",
    description="Track the status and ETA of an order belonging to the authenticated user.",
)
def tool_track_order(
    order_id: str = Field(description="Order ID to track"),
) -> OrderOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = commerce.track_order(db=db, user=user, order_id=order_id)
        return OrderOutput(**order)


@mcp_server.tool(
    name="cancel_order",
    description="Cancel an order belonging to the authenticated user if it is still in PLACED or ACCEPTED state.",
)
def tool_cancel_order(
    order_id: str = Field(description="Order ID to cancel"),
) -> OrderOutput:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = commerce.cancel_order(db=db, user=user, order_id=order_id)
        return OrderOutput(**order)


class BearerAuthMCPMiddleware:
    """ASGI middleware enforcing Bearer token authentication on /mcp."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth_val = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
        if not auth_val.lower().startswith("bearer "):
            resp = JSONResponse(
                {"error": "Unauthorized: missing Bearer token for MCP endpoint."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        raw_token = auth_val[7:].strip()
        with SessionLocal() as db:
            user = authenticate_bearer_token(db, raw_token)
        if not user:
            resp = JSONResponse(
                {"error": "Unauthorized: invalid or expired Bearer token."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        token_ctx = _current_mcp_user_id.set(user.id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_mcp_user_id.reset(token_ctx)


def create_mcp_asgi_app() -> ASGIApp:
    starlette_app = mcp_server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    return BearerAuthMCPMiddleware(starlette_app)
