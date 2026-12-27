"""
Delivery ETA calculator.

Formula:
  straight_line_km = haversine(restaurant, user)
  road_km          = straight_line_km * ROAD_DISTANCE_MULTIPLIER
  travel_minutes   = max(5, round((road_km / TRAVEL_SPEED_KMH) * 60))
  eta_minutes      = prep_minutes + travel_minutes
"""
import math
from typing import Optional, Tuple

from app.core.config import settings


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return great-circle distance in kilometres."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def get_user_coords(
    city: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
) -> Tuple[float, float]:
    """
    Return (lat, lng) for the user.
    Uses actual coordinates when available, otherwise falls back to the
    documented city-centre coordinate.
    """
    if lat is not None and lng is not None:
        return float(lat), float(lng)
    centre = settings.CITY_CENTRES.get(city or "Bengaluru") or settings.CITY_CENTRES["Bengaluru"]
    return float(centre["lat"]), float(centre["lng"])


def calculate_eta(
    restaurant_lat: Optional[float],
    restaurant_lng: Optional[float],
    user_lat: float,
    user_lng: float,
    prep_minutes: int,
) -> dict:
    """
    Returns a dict with:
      prep_minutes, distance_km, travel_minutes, eta_minutes
    """
    prep = max(1, int(prep_minutes or 15))
    if restaurant_lat is None or restaurant_lng is None:
        road_km = 3.0
    else:
        straight_km = haversine_km(float(restaurant_lat), float(restaurant_lng), user_lat, user_lng)
        road_km = straight_km * settings.ROAD_DISTANCE_MULTIPLIER

    distance_km = round(road_km, 2)
    travel_minutes = max(5, round((road_km / max(1.0, settings.TRAVEL_SPEED_KMH)) * 60.0))
    eta_minutes = prep + travel_minutes
    return {
        "prep_minutes": prep,
        "distance_km": distance_km,
        "travel_minutes": travel_minutes,
        "eta_minutes": eta_minutes,
    }
