"""ORM models for users, profiles, addresses, and MCP bearer tokens."""
import json
from datetime import datetime, timezone
from typing import List

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    addresses = relationship("Address", back_populates="user", cascade="all, delete-orphan")
    carts = relationship("Cart", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    mcp_tokens = relationship("MCPToken", back_populates="user", cascade="all, delete-orphan")


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    name = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True, default="Bengaluru")
    diet = Column(String(50), nullable=True, default="nonveg")
    allergens = Column(Text, nullable=True, default="[]")
    default_budget = Column(Integer, nullable=True)
    address_text = Column(Text, nullable=True)
    address_lat = Column(Float, nullable=True)
    address_lng = Column(Float, nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profile")

    def allergen_list(self) -> List[str]:
        if not self.allergens:
            return []
        if isinstance(self.allergens, list):
            return [str(a).strip().lower() for a in self.allergens if str(a).strip()]
        try:
            parsed = json.loads(self.allergens)
            if isinstance(parsed, list):
                return [str(a).strip().lower() for a in parsed if str(a).strip()]
        except Exception:
            pass
        return [a.strip().lower() for a in str(self.allergens).split(",") if a.strip()]


class Address(Base):
    __tablename__ = "addresses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    label = Column(String(100), nullable=True)
    text = Column(Text, nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    is_default = Column(Boolean, nullable=True, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="addresses")


class MCPToken(Base):
    __tablename__ = "mcp_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token = Column(String(255), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    is_active = Column(Boolean, nullable=False, default=True)

    user = relationship("User", back_populates="mcp_tokens")
