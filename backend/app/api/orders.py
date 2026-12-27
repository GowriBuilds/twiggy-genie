"""Order preview, placement, tracking, listing, and cancellation endpoints."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.core.config import settings
from app.database.base import get_db
from app.models.order import Order
from app.models.user import User
from app.repositories.order import (
    cancel_order,
    clear_cart,
    create_confirmation,
    create_order,
    get_order,
    list_orders_for_user,
    load_cart_with_items,
    validate_and_consume_confirmation,
)
from app.repositories.restaurant import get_restaurant_by_id
from app.repositories.user import get_or_create_profile
from app.schemas.order import (
    CartItemResponse,
    OrderItemResponse,
    OrderPreviewResponse,
    OrderResponse,
    OrderStatusHistoryItem,
    PlaceOrderRequest,
)
from app.services.eta import calculate_eta, get_user_coords
from app.services.guardrails import (
    requires_high_value_confirmation,
    validate_cart_for_order,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _order_response(order: Order, restaurant_name: Optional[str] = None) -> OrderResponse:
    r_name = restaurant_name or (order.restaurant.name if order.restaurant else None)
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=r_name,
        status=order.status,
        total_amount=order.total_amount,
        delivery_address=order.delivery_address,
        estimated_prep_minutes=order.estimated_prep_minutes,
        estimated_distance_km=float(order.estimated_distance_km) if order.estimated_distance_km is not None else None,
        estimated_travel_minutes=order.estimated_travel_minutes,
        estimated_eta_minutes=order.estimated_eta_minutes,
        placed_at=order.placed_at,
        updated_at=order.updated_at,
        items=[
            OrderItemResponse(
                dish_id=i.dish_id,
                dish_name=i.dish_name,
                quantity=i.quantity,
                unit_price=i.unit_price,
                line_total=i.unit_price * i.quantity,
            )
            for i in (order.items or [])
        ],
        status_history=[
            OrderStatusHistoryItem(
                status=h.status,
                changed_at=h.changed_at,
                note=h.note,
            )
            for h in (order.status_history or [])
        ],
    )


@router.get("", response_model=List[OrderResponse])
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = list_orders_for_user(db, current_user.id)
    return [_order_response(o) for o in orders]


@router.post("/preview", response_model=OrderPreviewResponse)
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = load_cart_with_items(db, current_user.id)
    if not cart.items:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    restaurant = get_restaurant_by_id(db, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        name = restaurant.name if restaurant else cart.restaurant_id
        raise HTTPException(status_code=400, detail=f"Restaurant '{name}' is currently closed.")

    profile = get_or_create_profile(db, current_user.id)
    try:
        validate_cart_for_order(cart.items, profile)
        conf = create_confirmation(db, current_user.id, cart)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    items = [
        CartItemResponse(
            id=i.id,
            dish_id=i.dish_id,
            dish_name=i.dish.name if i.dish else i.dish_id,
            quantity=i.quantity,
            unit_price=i.unit_price,
            line_total=i.unit_price * i.quantity,
        )
        for i in cart.items
    ]
    total = sum(i.line_total for i in items)
    max_prep = max((i.dish.prep_minutes or 15) for i in cart.items if i.dish)
    user_lat, user_lng = get_user_coords(profile.city, profile.address_lat, profile.address_lng)
    eta = calculate_eta(restaurant.lat, restaurant.lng, user_lat, user_lng, max_prep)

    extra = requires_high_value_confirmation(total)
    warning = None
    if extra:
        warning = (
            f"High-value order (₹{total} > ₹{settings.HIGH_VALUE_ORDER_THRESHOLD}). "
            "Explicit extra confirmation is required (confirm_high_value=true)."
        )
    elif profile.default_budget and total > profile.default_budget:
        warning = f"Order total ₹{total} exceeds your saved budget of ₹{profile.default_budget}."

    return OrderPreviewResponse(
        confirmation_id=conf.confirmation_id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=items,
        total=total,
        estimated_prep_minutes=eta["prep_minutes"],
        estimated_distance_km=eta["distance_km"],
        estimated_travel_minutes=eta["travel_minutes"],
        estimated_eta_minutes=eta["eta_minutes"],
        delivery_address=profile.address_text,
        requires_extra_confirmation=extra,
        warning=warning,
        expires_at=conf.expires_at,
    )


@router.post("", response_model=OrderResponse)
def place_order(
    req: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = load_cart_with_items(db, current_user.id)
    if not cart.items:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    restaurant = get_restaurant_by_id(db, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        name = restaurant.name if restaurant else cart.restaurant_id
        raise HTTPException(status_code=400, detail=f"Restaurant '{name}' is currently closed.")

    profile = get_or_create_profile(db, current_user.id)
    try:
        validate_cart_for_order(cart.items, profile)
        total = sum(i.unit_price * i.quantity for i in cart.items)
        if requires_high_value_confirmation(total) and not req.confirm_high_value:
            raise ValueError(
                f"Order total ₹{total} exceeds ₹{settings.HIGH_VALUE_ORDER_THRESHOLD}. "
                "Please re-confirm explicitly with confirm_high_value=true."
            )
        validate_and_consume_confirmation(db, req.confirmation_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    max_prep = max((i.dish.prep_minutes or 15) for i in cart.items if i.dish)
    user_lat, user_lng = get_user_coords(profile.city, profile.address_lat, profile.address_lng)
    eta = calculate_eta(restaurant.lat, restaurant.lng, user_lat, user_lng, max_prep)
    address = req.delivery_address or profile.address_text or f"{profile.city or 'Bengaluru'} (city centre)"

    order = create_order(db, current_user.id, cart, eta, delivery_address=address)
    clear_cart(db, current_user.id)
    fresh = get_order(db, order.id, current_user.id)
    return _order_response(fresh, restaurant.name)


@router.get("/{order_id}", response_model=OrderResponse)
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_order(db, order_id, current_user.id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    return _order_response(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_my_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_order(db, order_id, current_user.id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    try:
        updated = cancel_order(db, order)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    fresh = get_order(db, updated.id, current_user.id)
    return _order_response(fresh)
