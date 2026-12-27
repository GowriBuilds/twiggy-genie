"""Pydantic schemas for cart, order preview, confirmation, and orders."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CartItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int


class CartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    items: List[CartItemResponse] = Field(default_factory=list)
    total: int = 0
    item_count: int = 0


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: List[CartItemResponse]
    total: int
    estimated_prep_minutes: int
    estimated_distance_km: float
    estimated_travel_minutes: int
    estimated_eta_minutes: int
    delivery_address: Optional[str] = None
    requires_extra_confirmation: bool = False
    warning: Optional[str] = None
    expires_at: datetime


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    delivery_address: Optional[str] = None
    confirm_high_value: bool = False


class OrderStatusHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    changed_at: datetime
    note: Optional[str] = None


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    restaurant_id: str
    restaurant_name: Optional[str] = None
    status: str
    total_amount: int
    delivery_address: Optional[str] = None
    estimated_prep_minutes: Optional[int] = None
    estimated_distance_km: Optional[float] = None
    estimated_travel_minutes: Optional[int] = None
    estimated_eta_minutes: Optional[int] = None
    placed_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse] = Field(default_factory=list)
    status_history: List[OrderStatusHistoryItem] = Field(default_factory=list)
