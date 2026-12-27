"""Database operations for carts, confirmations, and orders."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload

from app.models.order import (
    Cart, CartItem, OrderConfirmation, Order, OrderItem, OrderStatusHistory
)
from app.models.restaurant import Dish
from app.core.config import settings
from app.core.security import generate_confirmation_id


def utcnow():
    return datetime.now(timezone.utc)


# ── Cart ──────────────────────────────────────────────────────────────────────

def get_or_create_cart(db: Session, user_id: int) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user_id).first()
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def load_cart_with_items(db: Session, user_id: int) -> Cart:
    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user_id)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish),
            joinedload(Cart.restaurant),
        )
        .first()
    )
    if not cart:
        get_or_create_cart(db, user_id)
        cart = (
            db.query(Cart)
            .filter(Cart.user_id == user_id)
            .options(
                joinedload(Cart.items).joinedload(CartItem.dish),
                joinedload(Cart.restaurant),
            )
            .first()
        )
    return cart


def add_item_to_cart(db: Session, user_id: int, dish: Dish, quantity: int) -> Cart:
    cart = get_or_create_cart(db, user_id)

    # Enforce single-restaurant cart
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise ValueError(
            f"Your cart already has items from restaurant {cart.restaurant_id}. "
            "Clear the cart before adding items from a different restaurant."
        )
    if not cart.restaurant_id:
        cart.restaurant_id = dish.restaurant_id

    # Find existing item or create
    existing = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id,
    ).first()
    if existing:
        existing.quantity += quantity
    else:
        item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price=dish.price,
        )
        db.add(item)

    # Invalidate any pending confirmations since cart changed
    _invalidate_confirmations(db, cart.id)

    db.commit()
    return load_cart_with_items(db, user_id)


def update_cart_item_quantity(db: Session, user_id: int, item_id: int, quantity: int) -> Cart:
    cart = get_or_create_cart(db, user_id)
    item = db.query(CartItem).filter(
        CartItem.id == item_id, CartItem.cart_id == cart.id
    ).first()
    if not item:
        raise ValueError("Cart item not found.")
    if quantity <= 0:
        db.delete(item)
    else:
        item.quantity = quantity
    _invalidate_confirmations(db, cart.id)
    # Clear restaurant if cart is empty
    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None
    db.commit()
    return load_cart_with_items(db, user_id)


def remove_cart_item(db: Session, user_id: int, item_id: int) -> Cart:
    cart = get_or_create_cart(db, user_id)
    item = db.query(CartItem).filter(
        CartItem.id == item_id, CartItem.cart_id == cart.id
    ).first()
    if not item:
        raise ValueError("Cart item not found.")
    db.delete(item)
    db.flush()
    _invalidate_confirmations(db, cart.id)
    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None
    db.commit()
    return load_cart_with_items(db, user_id)


def clear_cart(db: Session, user_id: int) -> None:
    cart = get_or_create_cart(db, user_id)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    _invalidate_confirmations(db, cart.id)
    db.commit()


# ── Confirmation ──────────────────────────────────────────────────────────────

def _cart_snapshot_hash(items: List[CartItem]) -> str:
    """Deterministic SHA-256 of sorted (dish_id, quantity, unit_price) tuples."""
    data = sorted(
        [(i.dish_id, i.quantity, i.unit_price) for i in items]
    )
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def _invalidate_confirmations(db: Session, cart_id: int) -> None:
    db.query(OrderConfirmation).filter(
        OrderConfirmation.cart_id == cart_id,
        OrderConfirmation.used == False,
    ).update({"used": True})


def create_confirmation(db: Session, user_id: int, cart: Cart) -> OrderConfirmation:
    # Invalidate old ones first
    _invalidate_confirmations(db, cart.id)

    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if not items:
        raise ValueError("Cannot create confirmation for an empty cart.")

    conf = OrderConfirmation(
        confirmation_id=generate_confirmation_id(),
        user_id=user_id,
        cart_id=cart.id,
        cart_snapshot_hash=_cart_snapshot_hash(items),
        expires_at=utcnow() + timedelta(seconds=settings.CONFIRMATION_EXPIRY_SECONDS),
    )
    db.add(conf)
    db.commit()
    db.refresh(conf)
    return conf


def validate_and_consume_confirmation(
    db: Session, confirmation_id: str, user_id: int
) -> OrderConfirmation:
    """
    Returns the confirmation if valid; raises ValueError otherwise.
    Marks it as used (single-use).
    """
    conf = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == confirmation_id
    ).first()

    if not conf:
        raise ValueError("Confirmation ID not found.")
    if conf.user_id != user_id:
        raise ValueError("Confirmation ID does not belong to this user.")
    if conf.used:
        raise ValueError("Confirmation ID has already been used.")
    expires_at = conf.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < utcnow():
        raise ValueError("Confirmation ID has expired. Please preview your order again.")

    # Verify cart snapshot matches current cart
    items = db.query(CartItem).filter(CartItem.cart_id == conf.cart_id).all()
    current_hash = _cart_snapshot_hash(items)
    if current_hash != conf.cart_snapshot_hash:
        raise ValueError(
            "Your cart has changed since the confirmation was issued. "
            "Please preview again."
        )

    conf.used = True
    db.commit()
    return conf


# ── Orders ────────────────────────────────────────────────────────────────────

def create_order(
    db: Session,
    user_id: int,
    cart: Cart,
    eta_info: dict,
    delivery_address: Optional[str] = None,
) -> Order:
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).options(
        joinedload(CartItem.dish)
    ).all()
    total = sum(i.unit_price * i.quantity for i in items)

    order = Order(
        user_id=user_id,
        restaurant_id=cart.restaurant_id,
        status="PLACED",
        total_amount=total,
        delivery_address=delivery_address,
        estimated_prep_minutes=eta_info.get("prep_minutes"),
        estimated_distance_km=eta_info.get("distance_km"),
        estimated_travel_minutes=eta_info.get("travel_minutes"),
        estimated_eta_minutes=eta_info.get("eta_minutes"),
    )
    db.add(order)
    db.flush()

    for item in items:
        oi = OrderItem(
            order_id=order.id,
            dish_id=item.dish_id,
            dish_name=item.dish.name,
            quantity=item.quantity,
            unit_price=item.unit_price,
        )
        db.add(oi)

    # Initial status history
    history = OrderStatusHistory(order_id=order.id, status="PLACED", note="Order placed.")
    db.add(history)
    db.commit()
    db.refresh(order)
    return order


def list_orders_for_user(db: Session, user_id: int, limit: int = 20) -> List[Order]:
    return (
        db.query(Order)
        .filter(Order.user_id == user_id)
        .options(
            joinedload(Order.items),
            joinedload(Order.status_history),
            joinedload(Order.restaurant),
        )
        .order_by(Order.placed_at.desc())
        .limit(limit)
        .all()
    )


def get_order(db: Session, order_id: int, user_id: int) -> Optional[Order]:
    return (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == user_id)
        .options(
            joinedload(Order.items),
            joinedload(Order.status_history),
            joinedload(Order.restaurant),
        )
        .first()
    )


def advance_order_status(db: Session, order: Order, new_status: str, note: str = "") -> Order:
    valid_transitions = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "PREPARING",
        "PREPARING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED",
    }
    if order.status == "CANCELLED":
        return order  # cancelled orders do not progress
    if order.status not in valid_transitions or valid_transitions[order.status] != new_status:
        raise ValueError(
            f"Invalid transition: {order.status} → {new_status}"
        )
    order.status = new_status
    history = OrderStatusHistory(order_id=order.id, status=new_status, note=note)
    db.add(history)
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, order: Order) -> Order:
    if order.status in ("DELIVERED", "CANCELLED"):
        raise ValueError(f"Cannot cancel an order with status '{order.status}'.")
    if order.status in ("OUT_FOR_DELIVERY",):
        raise ValueError("Cannot cancel an order that is already out for delivery.")
    order.status = "CANCELLED"
    history = OrderStatusHistory(order_id=order.id, status="CANCELLED", note="Cancelled by user.")
    db.add(history)
    db.commit()
    db.refresh(order)
    return order
