"""Database queries for users, profiles, and MCP tokens."""
import json
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.security import generate_mcp_token, hash_password
from app.models.user import MCPToken, User, UserProfile


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email.strip().lower()).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(
    db: Session,
    email: str,
    password: str,
    name: Optional[str] = None,
    city: str = "Bengaluru",
    diet: str = "nonveg",
    allergens: Optional[List[str]] = None,
    default_budget: Optional[int] = None,
    address_text: Optional[str] = None,
    address_lat: Optional[float] = None,
    address_lng: Optional[float] = None,
) -> User:
    user = User(
        email=email.strip().lower(),
        hashed_password=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        name=name,
        city=city,
        diet=diet.lower(),
        allergens=json.dumps([a.strip().lower() for a in (allergens or []) if a.strip()]),
        default_budget=default_budget,
        address_text=address_text,
        address_lat=address_lat,
        address_lng=address_lng,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    return user


def get_or_create_profile(db: Session, user_id: int) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if not profile:
        profile = UserProfile(user_id=user_id, city="Bengaluru", diet="nonveg", allergens="[]")
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(db: Session, user_id: int, **kwargs) -> UserProfile:
    profile = get_or_create_profile(db, user_id)
    for key, value in kwargs.items():
        if value is None and key in ("city", "diet"):
            continue
        if key == "allergens" and value is not None:
            setattr(profile, key, json.dumps([a.strip().lower() for a in value if a.strip()]))
        elif key == "diet" and value is not None:
            setattr(profile, key, value.strip().lower())
        elif hasattr(profile, key):
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


def get_mcp_token_record(db: Session, token: str) -> Optional[MCPToken]:
    return (
        db.query(MCPToken)
        .filter(MCPToken.token == token, MCPToken.is_active == True)  # noqa: E712
        .first()
    )


def create_mcp_token(db: Session, user_id: int) -> MCPToken:
    record = MCPToken(user_id=user_id, token=generate_mcp_token(), is_active=True)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
