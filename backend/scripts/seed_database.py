"""Database seeding script (idempotent; preserves dataset IDs R001-R120, D0001-D3000)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.database.base import SessionLocal, create_tables
from app.models import Dish, Restaurant

DATASET_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "dataset",
)


def load_json(filename: str):
    path = os.path.join(DATASET_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def seed_restaurants(db, data):
    existing = {r[0] for r in db.query(Restaurant.id).all()}
    inserted = 0
    skipped = 0
    for row in data:
        if row["id"] in existing:
            skipped += 1
            continue
        db.add(
            Restaurant(
                id=row["id"],
                name=row["name"],
                city=row["city"],
                cuisine=row["cuisine"],
                description=row.get("description"),
                lat=row.get("lat"),
                lng=row.get("lng"),
                rating=row.get("rating"),
                open_hours=row.get("open_hours"),
                is_open=bool(row.get("is_open", True)),
                price_band=row.get("price_band"),
            )
        )
        inserted += 1
    db.commit()
    print(f"  Inserted: {inserted}, Skipped (already exist): {skipped}")


def seed_dishes(db, data):
    existing = {d[0] for d in db.query(Dish.id).all()}
    inserted = 0
    skipped = 0
    for row in data:
        if row["id"] in existing:
            skipped += 1
            continue
        allergens = row.get("allergens") or []
        db.add(
            Dish(
                id=row["id"],
                restaurant_id=row["restaurant_id"],
                name=row["name"],
                veg_type=row["veg_type"],
                jain_friendly=bool(row.get("jain_friendly", False)),
                spice_level=row.get("spice_level"),
                allergens=json.dumps(allergens),
                price=int(row["price"]),
                prep_minutes=row.get("prep_minutes"),
                rating=row.get("rating"),
            )
        )
        inserted += 1
        if inserted % 500 == 0:
            db.flush()
            print(f"  Inserted {inserted} dishes...")
    db.commit()
    print(f"  Inserted: {inserted}, Skipped (already exist): {skipped}")


def validate_counts(db):
    r_cnt = db.query(Restaurant).count()
    d_cnt = db.query(Dish).count()
    r001 = db.query(Restaurant).filter(Restaurant.id == "R001").first()
    r120 = db.query(Restaurant).filter(Restaurant.id == "R120").first()
    d0001 = db.query(Dish).filter(Dish.id == "D0001").first()
    d3000 = db.query(Dish).filter(Dish.id == "D3000").first()
    print("\nValidation:")
    print(f"  Restaurants: {r_cnt} (expected 120)")
    print(f"  Dishes:      {d_cnt} (expected 3000)")
    print(f"  R001 present: {bool(r001)} ({r001.name if r001 else 'MISSING'})")
    print(f"  R120 present: {bool(r120)} ({r120.name if r120 else 'MISSING'})")
    print(f"  D0001 present: {bool(d0001)} ({d0001.name if d0001 else 'MISSING'})")
    print(f"  D3000 present: {bool(d3000)} ({d3000.name if d3000 else 'MISSING'})")
    assert r_cnt == 120 and d_cnt == 3000 and r001 and r120 and d0001 and d3000


def main():
    print(f"Creating tables on: {settings.DATABASE_URL}")
    create_tables()
    print("Tables ready.")
    print("Loading dataset files...")
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")
    print(f"Found {len(restaurants)} restaurants and {len(dishes)} dishes in JSON files.")

    db = SessionLocal()
    try:
        print("\nSeeding restaurants...")
        seed_restaurants(db, restaurants)
        print("\nSeeding dishes...")
        seed_dishes(db, dishes)
        validate_counts(db)
        print("\nDatabase seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
