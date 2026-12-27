"""Pydantic schemas for restaurants and dishes."""
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DishResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: Optional[int] = None
    allergens: List[str] = Field(default_factory=list)
    price: int
    prep_minutes: Optional[int] = None
    rating: Optional[float] = None


class RestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    rating: Optional[float | Decimal] = None
    open_hours: Optional[str] = None
    is_open: bool
    price_band: Optional[int] = None


class RestaurantWithETA(RestaurantResponse):
    estimated_distance_km: Optional[float] = None
    estimated_travel_minutes: Optional[int] = None
    estimated_eta_minutes: Optional[int] = None
