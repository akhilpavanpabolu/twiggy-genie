"""Pydantic schemas for API and shared commerce services."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    address: str = Field(default="City Center", min_length=2, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: Optional[float] = Field(default=None, gt=0)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    address: Optional[str] = Field(default=None, min_length=2, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    diet: Optional[str] = None
    allergens: Optional[list[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0)


class UserProfileResponse(BaseModel):
    id: str
    name: str
    email: str
    city: str
    address: str
    latitude: Optional[float]
    longitude: Optional[float]
    diet: str
    allergens: list[str]
    default_budget: Optional[float]
    created_at: datetime


class AuthResponse(BaseModel):
    token: str
    user: UserProfileResponse


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru")
    budget: Optional[float] = Field(default=None, gt=0)
    address: Optional[str] = None

    @field_validator("diet")
    @classmethod
    def check_diet(cls, v: str) -> str:
        allowed = {"veg", "jain", "eggetarian", "nonveg"}
        val = v.strip().lower()
        if val not in allowed:
            raise ValueError(f"diet must be one of {sorted(allowed)}")
        return val


class EvalTokenResponse(BaseModel):
    token: str


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    description: str
    price: float
    cuisine: str
    veg_type: str
    is_vegetarian: bool
    is_vegan: Optional[bool] = None
    is_eggetarian: bool
    is_nonveg: bool
    is_jain_friendly: bool
    spice_level: int
    allergens: list[str]
    allergen_info_known: bool
    ingredients: Optional[list[str]] = None
    preparation_time: int
    rating: float
    availability: bool
    estimated_delivery_minutes: Optional[int] = None
    safety_ok: Optional[bool] = None
    safety_reasons: list[str] = Field(default_factory=list)


class RestaurantOut(BaseModel):
    id: str
    name: str
    description: str
    cuisine: str
    city: str
    address: str
    latitude: Optional[float]
    longitude: Optional[float]
    rating: float
    is_open: bool
    opening_hours: str
    delivery_available: bool
    price_band: int
    estimated_delivery_minutes: int
    eta_method: str
    matching_dishes: list[DishOut] = Field(default_factory=list)
    match_explanation: Optional[str] = None


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    line_total: float
    veg_type: str
    is_jain_friendly: bool
    spice_level: int
    allergens: list[str]
    preparation_time: int
    safety_ok: bool
    safety_reasons: list[str] = Field(default_factory=list)


class CartOut(BaseModel):
    cart_id: str
    restaurant_id: Optional[str]
    restaurant_name: Optional[str]
    restaurant_is_open: Optional[bool]
    items: list[CartItemOut]
    subtotal: float
    delivery_fee: float
    total: float
    estimated_delivery_minutes: Optional[int]
    safety_ok: bool
    safety_issues: list[str] = Field(default_factory=list)
    within_budget: bool
    requires_high_value_approval: bool
    budget_message: Optional[str] = None


class PreviewOrderRequest(BaseModel):
    delivery_address: Optional[str] = None
    high_value_approved: bool = False


class PreviewOrderResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart: CartOut
    delivery_address: str
    validation_status: str
    requires_high_value_approval: bool


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1)
    high_value_approved: bool = False


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    line_total: float


class OrderOut(BaseModel):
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
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemOut]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[str] = None


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    tool_trace: Optional[list[dict[str, Any]]] = None
    created_at: datetime
