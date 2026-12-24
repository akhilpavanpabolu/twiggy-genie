#!/usr/bin/env python3
"""Repeatable, idempotent database seeding script for Twiggy Genie (JSON & CSV)."""

import argparse
import csv
import json
import logging
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import SessionLocal, engine
import app.models  # noqa: F401
from app.models.restaurant import Dish, Restaurant

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("seed_database")

DEFAULT_DATA_DIR = ROOT_DIR / "data" / "twiggy_genie_v1"

ALLERGEN_SYNONYMS = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "tree nuts": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "nuts": "tree_nut",
    "eggs": "egg",
    "egg": "egg",
    "milk": "dairy",
    "lactose": "dairy",
    "dairy": "dairy",
    "wheat": "gluten",
    "gluten": "gluten",
    "soybeans": "soy",
    "soya": "soy",
    "soy": "soy",
    "crustaceans": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "shellfish": "shellfish",
}


def normalize_allergen(val: str) -> str:
    cleaned = val.strip().lower().replace("-", "_").replace(" ", "_")
    return ALLERGEN_SYNONYMS.get(cleaned, cleaned)


def parse_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None or val == "":
        return default
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def parse_float(val: Any, default: float | None = None) -> float | None:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def parse_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def parse_list(val: Any) -> tuple[list[str], bool]:
    """Parse list from JSON list or semicolon-separated CSV string.
    Returns (normalized_list, info_known).
    """
    if val is None:
        return [], False
    if isinstance(val, list):
        return sorted({normalize_allergen(str(x)) for x in val if str(x).strip()}), True
    raw = str(val).strip()
    if raw == "":
        return [], True
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    return sorted({normalize_allergen(p) for p in parts}), True


def load_rows(data_dir: Path, stem: str, prefer_format: str = "json") -> list[dict[str, Any]]:
    json_path = data_dir / f"{stem}.json"
    csv_path = data_dir / f"{stem}.csv"

    order = [json_path, csv_path] if prefer_format == "json" else [csv_path, json_path]
    for path in order:
        if path.exists():
            if path.suffix == ".json":
                with path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info("Loaded %d rows from %s", len(data), path)
                return data
            else:
                with path.open("r", encoding="utf-8") as f:
                    data = list(csv.DictReader(f))
                logger.info("Loaded %d rows from %s", len(data), path)
                return data
    raise FileNotFoundError(
        f"Dataset file {stem}.json or {stem}.csv not found in {data_dir}. "
        "Please place the twiggy_genie_v1 dataset in data/twiggy_genie_v1/."
    )


def seed_database(
    db: Session,
    data_dir: Path = DEFAULT_DATA_DIR,
    prefer_format: str = "json",
) -> dict[str, int]:
    restaurants_raw = load_rows(data_dir, "restaurants", prefer_format=prefer_format)
    dishes_raw = load_rows(data_dir, "dishes", prefer_format=prefer_format)

    existing_restaurants = {
        r.id: r for r in db.scalars(select(Restaurant)).all()
    }
    rest_inserted = 0
    rest_updated = 0

    seen_r_ids: set[str] = set()
    for row in restaurants_raw:
        rid = str(row.get("id", "")).strip().upper()
        if not rid or rid in seen_r_ids:
            continue
        seen_r_ids.add(rid)

        city = str(row.get("city", "")).strip() or "Bengaluru"
        address = str(row.get("address", "")).strip() or f"{city} Central"
        payload = {
            "name": str(row.get("name", f"Restaurant {rid}")).strip(),
            "description": str(row.get("description", "")).strip(),
            "cuisine": str(row.get("cuisine", "Indian")).strip(),
            "city": city,
            "address": address,
            "latitude": parse_float(row.get("lat") if "lat" in row else row.get("latitude")),
            "longitude": parse_float(row.get("lng") if "lng" in row else row.get("longitude")),
            "rating": parse_float(row.get("rating"), 4.0) or 4.0,
            "is_open": parse_bool(row.get("is_open"), True),
            "opening_hours": str(row.get("open_hours") or row.get("opening_hours") or "10:00-23:00").strip(),
            "delivery_available": parse_bool(row.get("delivery_available"), True),
            "price_band": parse_int(row.get("price_band"), 2),
        }

        if rid in existing_restaurants:
            rest = existing_restaurants[rid]
            for k, v in payload.items():
                setattr(rest, k, v)
            rest_updated += 1
        else:
            rest = Restaurant(id=rid, **payload)
            db.add(rest)
            existing_restaurants[rid] = rest
            rest_inserted += 1

    db.flush()

    existing_dishes = {d.id: d for d in db.scalars(select(Dish)).all()}
    dish_inserted = 0
    dish_updated = 0
    dish_skipped = 0

    seen_d_ids: set[str] = set()
    for row in dishes_raw:
        did = str(row.get("id", "")).strip().upper()
        rid = str(row.get("restaurant_id", "")).strip().upper()
        if not did or did in seen_d_ids or rid not in existing_restaurants:
            dish_skipped += 1
            continue
        seen_d_ids.add(did)

        veg_type = str(row.get("veg_type", "veg")).strip().lower()
        is_veg = veg_type == "veg"
        is_egg = veg_type == "egg"
        is_nonveg = veg_type == "nonveg"
        if veg_type not in {"veg", "egg", "nonveg"}:
            is_veg = parse_bool(row.get("is_vegetarian"), False)
            is_egg = parse_bool(row.get("is_eggetarian"), False)
            is_nonveg = parse_bool(row.get("is_nonveg"), not (is_veg or is_egg))

        allergens, allergen_known = parse_list(row.get("allergens"))
        ingredients_raw = row.get("ingredients")
        ingredients = None
        if ingredients_raw is not None and str(ingredients_raw).strip() != "":
            ingredients, _ = parse_list(ingredients_raw)

        rest_cuisine = existing_restaurants[rid].cuisine
        payload = {
            "restaurant_id": rid,
            "name": str(row.get("name", f"Dish {did}")).strip(),
            "description": str(row.get("description", "")).strip(),
            "price": parse_float(row.get("price"), 0.0) or 0.0,
            "cuisine": str(row.get("cuisine") or rest_cuisine).strip(),
            "is_vegetarian": is_veg,
            "is_vegan": parse_bool(row.get("is_vegan")) if "is_vegan" in row else None,
            "is_eggetarian": is_egg,
            "is_nonveg": is_nonveg,
            "is_jain_friendly": parse_bool(
                row.get("jain_friendly") if "jain_friendly" in row else row.get("is_jain_friendly"),
                False,
            ),
            "spice_level": max(0, min(5, parse_int(row.get("spice_level"), 2))),
            "allergens": allergens,
            "allergen_info_known": allergen_known,
            "ingredients": ingredients,
            "preparation_time": max(1, parse_int(row.get("prep_minutes") if "prep_minutes" in row else row.get("preparation_time"), 15)),
            "rating": parse_float(row.get("rating"), 4.0) or 4.0,
            "availability": parse_bool(row.get("availability"), True),
        }

        if did in existing_dishes:
            dish = existing_dishes[did]
            for k, v in payload.items():
                setattr(dish, k, v)
            dish_updated += 1
        else:
            dish = Dish(id=did, **payload)
            db.add(dish)
            existing_dishes[did] = dish
            dish_inserted += 1

    db.commit()
    stats = {
        "restaurants_inserted": rest_inserted,
        "restaurants_updated": rest_updated,
        "dishes_inserted": dish_inserted,
        "dishes_updated": dish_updated,
        "dishes_skipped": dish_skipped,
    }
    logger.info("Seeding complete: %s", stats)
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Twiggy Genie database")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db, data_dir=args.data_dir, prefer_format=args.format)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
