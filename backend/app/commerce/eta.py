"""Deterministic delivery ETA calculation."""

import math
from dataclasses import dataclass
from typing import Optional

from app.config import get_settings

# Reference city center coordinates used only as a documented deterministic fallback
# when a user has not supplied their exact GPS coordinates.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@dataclass
class ETAResult:
    total_minutes: int
    prep_minutes: int
    travel_minutes: int
    distance_km: Optional[float]
    method: str  # "haversine" | "city_center_fallback" | "deterministic_fallback"


def calculate_delivery_eta(
    prep_minutes: int,
    rest_lat: Optional[float],
    rest_lng: Optional[float],
    user_lat: Optional[float],
    user_lng: Optional[float],
    city: Optional[str] = None,
) -> ETAResult:
    settings = get_settings()
    speed_kmph = settings.DELIVERY_SPEED_KMPH

    if rest_lat is not None and rest_lng is not None:
        if user_lat is not None and user_lng is not None:
            dist = haversine_km(rest_lat, rest_lng, user_lat, user_lng)
            travel = max(5, math.ceil((dist / speed_kmph) * 60) + 2)
            return ETAResult(
                total_minutes=prep_minutes + travel,
                prep_minutes=prep_minutes,
                travel_minutes=travel,
                distance_km=round(dist, 2),
                method="haversine",
            )
        if city and city.strip().lower() in CITY_CENTERS:
            clat, clng = CITY_CENTERS[city.strip().lower()]
            dist = haversine_km(rest_lat, rest_lng, clat, clng)
            # Cap fallback travel time to a realistic intra-city window (5-25 min)
            travel = min(25, max(5, math.ceil((dist / speed_kmph) * 60) + 2))
            return ETAResult(
                total_minutes=prep_minutes + travel,
                prep_minutes=prep_minutes,
                travel_minutes=travel,
                distance_km=round(dist, 2),
                method="city_center_fallback",
            )

    fallback_travel = settings.DEFAULT_FALLBACK_TRAVEL_MINUTES
    return ETAResult(
        total_minutes=prep_minutes + fallback_travel,
        prep_minutes=prep_minutes,
        travel_minutes=fallback_travel,
        distance_km=None,
        method="deterministic_fallback",
    )
