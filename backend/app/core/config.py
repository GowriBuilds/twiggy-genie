"""Application configuration loaded from environment variables."""
from pathlib import Path
from typing import Dict
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = (BACKEND_DIR / "twiggy_genie_dev.db").as_posix()


class Settings(BaseSettings):
    # Database (defaults to existing local SQLite DB; set DATABASE_URL for PostgreSQL)
    DATABASE_URL: str = f"sqlite:///{DEFAULT_SQLITE_PATH}"

    # JWT
    SECRET_KEY: str = "dev-secret-key-change-in-production-must-be-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # AI Provider
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # App
    APP_ENV: str = "development"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    RATE_LIMIT_PER_MINUTE: int = 60
    ENABLE_EVAL_TOKEN: bool = True

    # Order simulator timing (seconds per stage)
    SIM_ACCEPTED_AFTER: int = 10
    SIM_PREPARING_AFTER: int = 20
    SIM_OUT_FOR_DELIVERY_AFTER: int = 30
    SIM_DELIVERED_AFTER: int = 60
    ENABLE_SIMULATOR: bool = True

    # Confirmation token expiry (seconds) and high-value guard
    CONFIRMATION_EXPIRY_SECONDS: int = 300  # 5 minutes
    HIGH_VALUE_ORDER_THRESHOLD: int = 2000  # ₹2000

    # City centre coordinates fallback for ETA calculation when no address provided
    CITY_CENTRES: Dict[str, Dict[str, float]] = {
        "Bengaluru": {"lat": 12.9716, "lng": 77.5946},
        "Mumbai":    {"lat": 19.0760, "lng": 72.8777},
        "Delhi":     {"lat": 28.6139, "lng": 77.2090},
        "Hyderabad": {"lat": 17.3850, "lng": 78.4867},
        "Chennai":   {"lat": 13.0827, "lng": 80.2707},
        "Pune":      {"lat": 18.5204, "lng": 73.8567},
    }

    # Road distance multiplier and assumed speed
    ROAD_DISTANCE_MULTIPLIER: float = 1.3  # straight-line × 1.3 ≈ road distance
    TRAVEL_SPEED_KMH: float = 25.0         # urban delivery speed estimate

    model_config = SettingsConfigDict(env_file=str(BACKEND_DIR / ".env"), extra="ignore")


settings = Settings()
