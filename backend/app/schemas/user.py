"""Pydantic schemas for user auth, profiles, and eval tokens."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

VALID_DIETS = {"veg", "jain", "eggetarian", "egg", "nonveg"}
VALID_ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
VALID_CITIES = {"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"}


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None
    city: str = "Bengaluru"
    diet: str = "nonveg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: Optional[int] = None
    address_text: Optional[str] = None
    address_lat: Optional[float] = None
    address_lng: Optional[float] = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v

    @field_validator("diet")
    @classmethod
    def diet_valid(cls, v: str) -> str:
        d = v.strip().lower()
        if d not in VALID_DIETS:
            raise ValueError(f"diet must be one of {sorted(VALID_DIETS)}")
        return d

    @field_validator("allergens")
    @classmethod
    def allergens_valid(cls, v: List[str]) -> List[str]:
        return [a.strip().lower() for a in v if a.strip()]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    user_id: int
    email: str
    access_token: str
    token_type: str = "bearer"
    mcp_token: Optional[str] = None


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[int] = None
    address_text: Optional[str] = None
    address_lat: Optional[float] = None
    address_lng: Optional[float] = None

    @field_validator("diet")
    @classmethod
    def diet_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        d = v.strip().lower()
        if d not in VALID_DIETS:
            raise ValueError(f"diet must be one of {sorted(VALID_DIETS)}")
        return d

    @field_validator("city")
    @classmethod
    def city_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in VALID_CITIES:
            raise ValueError(f"city must be one of {sorted(VALID_CITIES)}")
        return v


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    email: str
    name: Optional[str] = None
    city: Optional[str] = None
    diet: Optional[str] = None
    allergens: List[str] = Field(default_factory=list)
    default_budget: Optional[int] = None
    address_text: Optional[str] = None
    address_lat: Optional[float] = None
    address_lng: Optional[float] = None
    mcp_token: Optional[str] = None


class EvalTokenRequest(BaseModel):
    diet: str = "nonveg"
    allergens: List[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: Optional[int] = None

    @field_validator("diet")
    @classmethod
    def diet_valid(cls, v: str) -> str:
        d = v.strip().lower()
        if d not in VALID_DIETS:
            raise ValueError(f"diet must be one of {sorted(VALID_DIETS)}")
        return d

    @field_validator("city")
    @classmethod
    def city_valid(cls, v: str) -> str:
        c = v.strip()
        if c not in VALID_CITIES:
            raise ValueError(f"city must be one of {sorted(VALID_CITIES)}")
        return c

    @field_validator("allergens")
    @classmethod
    def allergens_norm(cls, v: List[str]) -> List[str]:
        return [a.strip().lower() for a in v if a.strip()]


class EvalTokenResponse(BaseModel):
    token: str
    user_id: int
    diet: str
    allergens: List[str]
    city: str
    budget: Optional[int] = None
