"""Pytest fixtures using an isolated copy of the seeded SQLite database."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Point app config to an isolated temp DB BEFORE importing app modules
_TMP_DIR = tempfile.mkdtemp(prefix="twiggy_test_")
_TMP_DB = Path(_TMP_DIR) / "test.db"
_SRC_DB = BACKEND_DIR / "twiggy_genie_dev.db"
if _SRC_DB.exists():
    shutil.copy2(_SRC_DB, _TMP_DB)

os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["ENABLE_SIMULATOR"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ["ENABLE_EVAL_TOKEN"] = "true"

from app.main import app  # noqa: E402
from app.database.base import create_tables, SessionLocal  # noqa: E402
from scripts.seed_database import load_json, seed_restaurants, seed_dishes  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _ensure_seeded():
    create_tables()
    db = SessionLocal()
    try:
        seed_restaurants(db, load_json("restaurants.json"))
        seed_dishes(db, load_json("dishes.json"))
    finally:
        db.close()
    yield
    shutil.rmtree(_TMP_DIR, ignore_errors=True)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client):
    import uuid
    email = f"pytest_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "Password123!",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
        },
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()
