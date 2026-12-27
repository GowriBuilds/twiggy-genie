"""Cart management endpoints."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.base import get_db
from app.models.order import Cart
from app.models.user import User
from app.repositories.order import (
    add_item_to_cart,
    clear_cart,
    load_cart_with_items,
    remove_cart_item,
    update_cart_item_quantity,
)
from app.repositories.restaurant import get_dish_by_id, get_restaurant_by_id
from app.repositories.user import get_or_create_profile
from app.schemas.order import (
    AddToCartRequest,
    CartItemResponse,
    CartResponse,
    UpdateCartItemRequest,
)
from app.services.guardrails import check_dish_safe

router = APIRouter(prefix="/api/cart", tags=["cart"])


def _build_cart_response(cart: Cart) -> CartResponse:
    items = [
        CartItemResponse(
            id=i.id,
            dish_id=i.dish_id,
            dish_name=i.dish.name if i.dish else i.dish_id,
            quantity=i.quantity,
            unit_price=i.unit_price,
            line_total=i.unit_price * i.quantity,
        )
        for i in (cart.items or [])
    ]
    return CartResponse(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name if cart.restaurant else None,
        items=items,
        total=sum(i.line_total for i in items),
        item_count=sum(i.quantity for i in items),
    )


@router.get("", response_model=CartResponse)
def view_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = load_cart_with_items(db, current_user.id)
    return _build_cart_response(cart)


@router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    req: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dish = get_dish_by_id(db, req.dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail=f"Dish '{req.dish_id}' not found.")

    restaurant = get_restaurant_by_id(db, dish.restaurant_id)
    if not restaurant or not restaurant.is_open:
        name = restaurant.name if restaurant else dish.restaurant_id
        raise HTTPException(
            status_code=400,
            detail=f"Restaurant '{name}' is currently closed and cannot accept orders.",
        )

    profile = get_or_create_profile(db, current_user.id)
    try:
        check_dish_safe(dish, profile)
        cart = add_item_to_cart(db, current_user.id, dish, req.quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return _build_cart_response(cart)


@router.put("/items/{item_id}", response_model=CartResponse)
def update_item(
    item_id: int,
    req: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = update_cart_item_quantity(db, current_user.id, item_id, req.quantity)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _build_cart_response(cart)


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = remove_cart_item(db, current_user.id, item_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _build_cart_response(cart)


@router.delete("", response_model=CartResponse)
def clear_my_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    clear_cart(db, current_user.id)
    cart = load_cart_with_items(db, current_user.id)
    return _build_cart_response(cart)
