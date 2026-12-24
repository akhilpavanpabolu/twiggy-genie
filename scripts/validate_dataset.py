#!/usr/bin/env python3
"""Validate Twiggy Genie dataset integrity (JSON and CSV)."""

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data" / "twiggy_genie_v1"

ALLOWED_VEG_TYPES = {"veg", "egg", "nonveg"}


def load_records(json_path: Path, csv_path: Path) -> tuple[list[dict[str, Any]], str]:
    if json_path.exists():
        with json_path.open("r", encoding="utf-8") as f:
            return json.load(f), "json"
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8") as f:
            return list(csv.DictReader(f)), "csv"
    raise FileNotFoundError(f"Neither {json_path} nor {csv_path} found.")


def validate_dataset(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    if not data_dir.exists():
        raise FileNotFoundError(
            f"Dataset directory not found at {data_dir}. "
            "Place twiggy_genie_v1 files under data/twiggy_genie_v1/."
        )

    restaurants, r_fmt = load_records(
        data_dir / "restaurants.json", data_dir / "restaurants.csv"
    )
    dishes, d_fmt = load_records(
        data_dir / "dishes.json", data_dir / "dishes.csv"
    )

    errors: list[str] = []
    warnings: list[str] = []

    r_ids: set[str] = set()
    for idx, r in enumerate(restaurants):
        rid = str(r.get("id", "")).strip().upper()
        if not rid:
            errors.append(f"Restaurant row {idx} missing id")
            continue
        if rid in r_ids:
            errors.append(f"Duplicate restaurant id: {rid}")
        r_ids.add(rid)

        for req in ("name", "city", "cuisine"):
            if not str(r.get(req, "")).strip():
                errors.append(f"Restaurant {rid} missing {req}")

    d_ids: set[str] = set()
    orphan_dishes = 0
    for idx, d in enumerate(dishes):
        did = str(d.get("id", "")).strip().upper()
        rid = str(d.get("restaurant_id", "")).strip().upper()
        if not did:
            errors.append(f"Dish row {idx} missing id")
            continue
        if did in d_ids:
            errors.append(f"Duplicate dish id: {did}")
        d_ids.add(did)

        if rid not in r_ids:
            orphan_dishes += 1
            errors.append(f"Dish {did} references unknown restaurant_id {rid}")

        veg_type = str(d.get("veg_type", "")).strip().lower()
        if veg_type and veg_type not in ALLOWED_VEG_TYPES:
            warnings.append(f"Dish {did} has unusual veg_type '{veg_type}'")

        try:
            price = float(d.get("price", 0))
            if price < 0:
                errors.append(f"Dish {did} has negative price {price}")
        except (TypeError, ValueError):
            errors.append(f"Dish {did} has invalid price {d.get('price')}")

    intents_count = 0
    intents_path = data_dir / "intents.json"
    if intents_path.exists():
        with intents_path.open("r", encoding="utf-8") as f:
            intents_count = len(json.load(f))

    report = {
        "valid": len(errors) == 0,
        "restaurants_count": len(restaurants),
        "dishes_count": len(dishes),
        "intents_count": intents_count,
        "restaurant_format": r_fmt,
        "dish_format": d_fmt,
        "orphan_dishes": orphan_dishes,
        "errors": errors,
        "warnings": warnings,
    }
    return report


def main() -> int:
    try:
        report = validate_dataset()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
