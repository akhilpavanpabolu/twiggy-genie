"""Restaurant and Dish SQLAlchemy models."""

from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cuisine: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    address: Mapped[str] = mapped_column(Text, nullable=False, default="")
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0, index=True)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    opening_hours: Mapped[str] = mapped_column(String(64), nullable=False, default="10:00-23:00")
    delivery_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False, default=2)

    dishes: Mapped[list["Dish"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurant_rating"),
        Index("ix_restaurants_city_open", "city", "is_open"),
    )


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    price: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    is_vegetarian: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_vegan: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_eggetarian: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_nonveg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False, default=2, index=True)
    allergens: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allergen_info_known: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ingredients: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    preparation_time: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=4.0)
    availability: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="dishes")

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_dish_price"),
        CheckConstraint("spice_level >= 0 AND spice_level <= 5", name="ck_dish_spice"),
        CheckConstraint("preparation_time >= 0", name="ck_dish_prep_time"),
        Index("ix_dishes_rest_avail", "restaurant_id", "availability"),
    )
