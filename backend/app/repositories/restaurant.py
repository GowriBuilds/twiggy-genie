"""Database queries for restaurants and dishes."""
from typing import Iterable, List, Optional

from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant
from app.services.guardrails import DIET_RULES


def get_restaurant_by_id(db: Session, restaurant_id: str) -> Optional[Restaurant]:
    return db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()


def get_dish_by_id(db: Session, dish_id: str) -> Optional[Dish]:
    return db.query(Dish).filter(Dish.id == dish_id).first()


def get_menu_for_restaurant(
    db: Session,
    restaurant_id: str,
    diet: Optional[str] = None,
    allergens_exclude: Optional[Iterable[str]] = None,
    max_price: Optional[int] = None,
    spice_level_min: Optional[int] = None,
    spice_level_max: Optional[int] = None,
    query: Optional[str] = None,
) -> List[Dish]:
    q = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)

    if diet:
        d = diet.strip().lower()
        allowed = DIET_RULES.get(d)
        if allowed:
            q = q.filter(Dish.veg_type.in_(list(allowed)))
        if d == "jain":
            q = q.filter(Dish.jain_friendly == True)  # noqa: E712

    if max_price is not None:
        q = q.filter(Dish.price <= max_price)
    if spice_level_min is not None:
        q = q.filter(Dish.spice_level >= spice_level_min)
    if spice_level_max is not None:
        q = q.filter(Dish.spice_level <= spice_level_max)
    if query:
        q = q.filter(Dish.name.ilike(f"%{query.strip()}%"))

    dishes = q.order_by(Dish.id.asc()).all()

    if allergens_exclude:
        excluded = {str(a).strip().lower() for a in allergens_exclude if str(a).strip()}
        if excluded:
            dishes = [
                dish for dish in dishes
                if not (excluded & set(dish.allergen_list()))
            ]
    return dishes


def search_restaurants(
    db: Session,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    is_open: Optional[bool] = None,
    min_rating: Optional[float] = None,
    max_price_band: Optional[int] = None,
    query: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> List[Restaurant]:
    q = db.query(Restaurant)
    if city:
        q = q.filter(Restaurant.city.ilike(city.strip()))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if is_open is not None:
        q = q.filter(Restaurant.is_open == is_open)
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)
    if max_price_band is not None:
        q = q.filter(Restaurant.price_band <= max_price_band)
    if query:
        pat = f"%{query.strip()}%"
        q = q.filter(Restaurant.name.ilike(pat) | Restaurant.cuisine.ilike(pat))

    return q.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).offset(offset).limit(limit).all()
