"""ORM models for restaurants and dishes."""
import json
from datetime import datetime
from typing import List
from zoneinfo import ZoneInfo

from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(10), primary_key=True)
    name = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    cuisine = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    rating = Column(Numeric(3, 1), nullable=True)
    open_hours = Column(String(20), nullable=True)
    is_open = Column(Boolean, nullable=False, default=True)
    price_band = Column(Integer, nullable=True)

    dishes = relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")

    def is_currently_open(self) -> bool:
        """Check explicit is_open flag (and optionally open_hours in IST)."""
        if not self.is_open:
            return False
        if not self.open_hours or "-" not in self.open_hours:
            return True
        try:
            start_s, end_s = self.open_hours.split("-", 1)
            sh, sm = (int(x) for x in start_s.strip().split(":"))
            eh, em = (int(x) for x in end_s.strip().split(":"))
            now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
            now_min = now_ist.hour * 60 + now_ist.minute
            start_min = sh * 60 + sm
            end_min = eh * 60 + em
            if start_min <= end_min:
                return start_min <= now_min <= end_min
            return now_min >= start_min or now_min <= end_min
        except Exception:
            return bool(self.is_open)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(10), primary_key=True)
    restaurant_id = Column(String(10), ForeignKey("restaurants.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    veg_type = Column(String(20), nullable=False)  # veg, egg, nonveg
    jain_friendly = Column(Boolean, nullable=False, default=False)
    spice_level = Column(Integer, nullable=True)
    allergens = Column(Text, nullable=True, default="[]")
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer, nullable=True)
    rating = Column(Numeric(3, 1), nullable=True)

    restaurant = relationship("Restaurant", back_populates="dishes")

    def allergen_list(self) -> List[str]:
        """Return allergens as a normalized lowercase Python list."""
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
        return [a.strip().lower() for a in str(self.allergens).split(";") if a.strip()]
