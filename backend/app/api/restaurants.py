"""Restaurant and menu search endpoints."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.base import get_db
from app.models.restaurant import Dish
from app.models.user import User
from app.repositories.restaurant import (
    get_dish_by_id,
    get_menu_for_restaurant,
    get_restaurant_by_id,
    search_restaurants,
)
from app.repositories.user import get_or_create_profile
from app.schemas.restaurant import DishResponse, RestaurantWithETA
from app.services.eta import calculate_eta, get_user_coords

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


def _dish_response(d: Dish) -> DishResponse:
    return DishResponse(
        id=d.id,
        restaurant_id=d.restaurant_id,
        name=d.name,
        veg_type=d.veg_type,
        jain_friendly=bool(d.jain_friendly),
        spice_level=d.spice_level,
        allergens=d.allergen_list(),
        price=d.price,
        prep_minutes=d.prep_minutes,
        rating=float(d.rating) if d.rating is not None else None,
    )


@router.get("", response_model=List[RestaurantWithETA])
def list_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    is_open: Optional[bool] = None,
    min_rating: Optional[float] = None,
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    q: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=120),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = get_or_create_profile(db, current_user.id)
    user_lat, user_lng = get_user_coords(city or profile.city, profile.address_lat, profile.address_lng)
    rows = search_restaurants(
        db,
        city=city,
        cuisine=cuisine,
        is_open=is_open,
        min_rating=min_rating,
        max_price_band=max_price_band,
        query=q,
        limit=limit,
        offset=offset,
    )
    results = []
    for r in rows:
        eta = calculate_eta(r.lat, r.lng, user_lat, user_lng, prep_minutes=15)
        results.append(
            RestaurantWithETA(
                id=r.id,
                name=r.name,
                city=r.city,
                cuisine=r.cuisine,
                description=r.description,
                lat=r.lat,
                lng=r.lng,
                rating=float(r.rating) if r.rating is not None else None,
                open_hours=r.open_hours,
                is_open=bool(r.is_open),
                price_band=r.price_band,
                estimated_distance_km=eta["distance_km"],
                estimated_travel_minutes=eta["travel_minutes"],
                estimated_eta_minutes=eta["eta_minutes"],
            )
        )
    return results


@router.get("/dishes/{dish_id}", response_model=DishResponse)
def get_dish(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dish = get_dish_by_id(db, dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail=f"Dish '{dish_id}' not found.")
    return _dish_response(dish)


@router.get("/{restaurant_id}", response_model=RestaurantWithETA)
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    r = get_restaurant_by_id(db, restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    profile = get_or_create_profile(db, current_user.id)
    user_lat, user_lng = get_user_coords(profile.city, profile.address_lat, profile.address_lng)
    eta = calculate_eta(r.lat, r.lng, user_lat, user_lng, prep_minutes=15)
    return RestaurantWithETA(
        id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        description=r.description,
        lat=r.lat,
        lng=r.lng,
        rating=float(r.rating) if r.rating is not None else None,
        open_hours=r.open_hours,
        is_open=bool(r.is_open),
        price_band=r.price_band,
        estimated_distance_km=eta["distance_km"],
        estimated_travel_minutes=eta["travel_minutes"],
        estimated_eta_minutes=eta["eta_minutes"],
    )


@router.get("/{restaurant_id}/menu", response_model=List[DishResponse])
def get_menu(
    restaurant_id: str,
    diet: Optional[str] = None,
    allergens_exclude: Optional[str] = None,
    max_price: Optional[int] = None,
    spice_min: Optional[int] = None,
    spice_max: Optional[int] = None,
    q: Optional[str] = None,
    apply_profile: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    restaurant = get_restaurant_by_id(db, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")

    profile = get_or_create_profile(db, current_user.id)
    effective_diet = diet if diet is not None else (profile.diet if apply_profile else None)
    excluded = set(profile.allergen_list()) if apply_profile else set()
    if allergens_exclude:
        excluded.update(a.strip().lower() for a in allergens_exclude.split(",") if a.strip())

    dishes = get_menu_for_restaurant(
        db,
        restaurant_id=restaurant_id,
        diet=effective_diet,
        allergens_exclude=excluded,
        max_price=max_price,
        spice_level_min=spice_min,
        spice_level_max=spice_max,
        query=q,
    )
    return [_dish_response(d) for d in dishes]
