"""Import all models so Alembic and metadata.create_all discover them."""
from app.models.order import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
)
from app.models.restaurant import Dish, Restaurant
from app.models.user import Address, MCPToken, User, UserProfile

__all__ = [
    "Restaurant",
    "Dish",
    "User",
    "UserProfile",
    "Address",
    "MCPToken",
    "Cart",
    "CartItem",
    "OrderConfirmation",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
]
