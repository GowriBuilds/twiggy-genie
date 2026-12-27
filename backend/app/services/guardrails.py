"""
Safety guardrails — diet, allergen, budget, and high-value validation.

These are enforced in code, NOT via LLM system prompt.
Every check raises ValueError with a human-readable message on violation.
"""
from typing import Iterable, List, Optional

from app.core.config import settings
from app.models.restaurant import Dish
from app.models.user import UserProfile

DIET_RULES = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "egg": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


def check_diet(dish: Dish, diet: Optional[str]) -> None:
    """Raise ValueError if dish violates the diet rule."""
    if not diet:
        return
    d = diet.strip().lower()
    allowed = DIET_RULES.get(d)
    if allowed is None:
        return
    dish_type = (dish.veg_type or "").strip().lower()
    if dish_type not in allowed:
        raise ValueError(
            f"Dish '{dish.name}' (type: {dish.veg_type}) is not allowed for diet '{d}'."
        )
    if d == "jain" and not bool(dish.jain_friendly):
        raise ValueError(f"Dish '{dish.name}' is not jain-friendly.")


def check_allergens(dish: Dish, user_allergens: Optional[Iterable[str]]) -> None:
    """Raise ValueError if dish contains any of the user's allergens."""
    if not user_allergens:
        return
    restricted = {str(a).strip().lower() for a in user_allergens if str(a).strip()}
    if not restricted:
        return
    dish_allergens = set(dish.allergen_list())
    matches = sorted(restricted & dish_allergens)
    if matches:
        raise ValueError(
            f"Dish '{dish.name}' contains allergen(s) {', '.join(matches)} "
            "that match your restrictions."
        )


def check_dish_safe(dish: Dish, profile: Optional[UserProfile]) -> None:
    """Combined diet + allergen check for a single dish against a user profile."""
    if not profile:
        return
    check_diet(dish, profile.diet)
    check_allergens(dish, profile.allergen_list())


def check_budget(total: int, budget: Optional[int]) -> None:
    """Raise ValueError if total exceeds budget."""
    if budget is not None and budget > 0 and total > budget:
        raise ValueError(f"Order total ₹{total} exceeds your budget of ₹{budget}.")


def requires_high_value_confirmation(total: int) -> bool:
    """Return True when total > ₹2000, requiring additional confirmation."""
    return total > settings.HIGH_VALUE_ORDER_THRESHOLD


def validate_cart_for_order(
    items: List,
    profile: Optional[UserProfile],
    budget: Optional[int] = None,
) -> None:
    """
    Validate every item in a cart before preview or placement.
    Raises ValueError on the first violation found.
    """
    if not items:
        raise ValueError("Your cart is empty.")
    for item in items:
        check_dish_safe(item.dish, profile)
    total = sum(i.unit_price * i.quantity for i in items)
    # Note: budget is checked only when explicitly passed (high-value orders > ₹2000
    # are still previewable so agents can ask for extra confirmation).
    if budget is not None:
        check_budget(total, budget)
