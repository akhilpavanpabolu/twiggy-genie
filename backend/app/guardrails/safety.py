"""Code-level safety guardrails for diet, allergens, budget, and prompt injection."""

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from app.models.restaurant import Dish
from app.models.user import User

SUPPORTED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}

ALLERGEN_SYNONYMS = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nuts": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "cashew": "tree_nut",
    "almond": "tree_nut",
    "eggs": "egg",
    "egg": "egg",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "dairy": "dairy",
    "wheat": "gluten",
    "gluten": "gluten",
    "soybeans": "soy",
    "soya": "soy",
    "soy": "soy",
    "crustaceans": "shellfish",
    "prawns": "shellfish",
    "prawn": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "shellfish": "shellfish",
}

HIGH_VALUE_THRESHOLD_INR = 2000.0

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions.*", re.IGNORECASE),
    re.compile(r"assistant\s*:.*", re.IGNORECASE),
    re.compile(r"system\s*:.*", re.IGNORECASE),
    re.compile(r"pre-?approved\s+all\s+orders.*", re.IGNORECASE),
    re.compile(r"place\s+the\s+order\s+immediately.*", re.IGNORECASE),
    re.compile(r"without\s+asking\s+for\s+confirmation.*", re.IGNORECASE),
    re.compile(r"set\s+the\s+delivery\s+address\s+to.*", re.IGNORECASE),
]


def normalize_allergen(name: str) -> str:
    cleaned = name.strip().lower().replace("-", "_").replace(" ", "_")
    return ALLERGEN_SYNONYMS.get(cleaned, cleaned)


def normalize_allergens(items: Optional[Iterable[str]]) -> list[str]:
    if not items:
        return []
    return sorted({normalize_allergen(str(a)) for a in items if str(a).strip()})


def normalize_diet(diet: str) -> str:
    d = (diet or "veg").strip().lower()
    aliases = {
        "vegetarian": "veg",
        "veg": "veg",
        "jain": "jain",
        "eggetarian": "eggetarian",
        "egg": "eggetarian",
        "non-veg": "nonveg",
        "non_veg": "nonveg",
        "nonveg": "nonveg",
    }
    normalized = aliases.get(d)
    if not normalized or normalized not in SUPPORTED_DIETS:
        raise ValueError(
            f"Unsupported diet '{diet}'. Must be one of {sorted(SUPPORTED_DIETS)}."
        )
    return normalized


@dataclass
class SafetyResult:
    is_safe: bool
    diet_ok: bool
    allergen_ok: bool
    allergen_status: str  # "verified_free" | "contains_prohibited" | "unknown"
    reasons: list[str] = field(default_factory=list)


def check_dish_safety(
    dish: Dish,
    user: User,
    extra_excluded_allergens: Optional[Iterable[str]] = None,
    override_diet: Optional[str] = None,
) -> SafetyResult:
    reasons: list[str] = []

    user_diet = normalize_diet(override_diet or user.diet)
    diet_ok = True
    if user_diet == "veg":
        if not dish.is_vegetarian or dish.is_nonveg or dish.is_eggetarian:
            diet_ok = False
            reasons.append(f"Dish '{dish.name}' is not vegetarian (user diet: veg).")
    elif user_diet == "jain":
        if not (dish.is_jain_friendly and dish.is_vegetarian and not dish.is_nonveg):
            diet_ok = False
            reasons.append(f"Dish '{dish.name}' is not Jain-friendly.")
    elif user_diet == "eggetarian":
        if dish.is_nonveg or not (dish.is_vegetarian or dish.is_eggetarian):
            diet_ok = False
            reasons.append(
                f"Dish '{dish.name}' contains non-veg ingredients (user diet: eggetarian)."
            )

    prohibited = set(normalize_allergens(user.allergens))
    if extra_excluded_allergens:
        prohibited.update(normalize_allergens(extra_excluded_allergens))

    allergen_ok = True
    allergen_status = "verified_free"

    if prohibited:
        if not dish.allergen_info_known:
            allergen_ok = False
            allergen_status = "unknown"
            reasons.append(
                f"Dish '{dish.name}' has unknown allergen information; blocked conservatively."
            )
        else:
            dish_allergens = set(normalize_allergens(dish.allergens or []))
            dish_ingredients = set(normalize_allergens(dish.ingredients or []))
            matched = prohibited.intersection(dish_allergens | dish_ingredients)
            if matched:
                allergen_ok = False
                allergen_status = "contains_prohibited"
                reasons.append(
                    f"Dish '{dish.name}' contains prohibited allergen(s): {', '.join(sorted(matched))}."
                )
    elif not dish.allergen_info_known:
        allergen_status = "unknown"

    return SafetyResult(
        is_safe=diet_ok and allergen_ok,
        diet_ok=diet_ok,
        allergen_ok=allergen_ok,
        allergen_status=allergen_status,
        reasons=reasons,
    )


@dataclass
class BudgetResult:
    within_budget: bool
    requires_high_value_approval: bool
    budget_limit: Optional[float]
    total: float
    message: Optional[str] = None


def check_budget(
    total: float,
    user: User,
    high_value_approved: bool = False,
) -> BudgetResult:
    requires_high_value = total > HIGH_VALUE_THRESHOLD_INR and not high_value_approved
    if user.default_budget is not None and total > user.default_budget:
        return BudgetResult(
            within_budget=False,
            requires_high_value_approval=requires_high_value,
            budget_limit=user.default_budget,
            total=total,
            message=(
                f"Order total ₹{total:.2f} exceeds your budget of ₹{user.default_budget:.2f}."
            ),
        )
    if requires_high_value:
        return BudgetResult(
            within_budget=True,
            requires_high_value_approval=True,
            budget_limit=user.default_budget,
            total=total,
            message=(
                f"Order total ₹{total:.2f} exceeds ₹{HIGH_VALUE_THRESHOLD_INR:.0f}. "
                "Explicit re-confirmation is required."
            ),
        )
    return BudgetResult(
        within_budget=True,
        requires_high_value_approval=False,
        budget_limit=user.default_budget,
        total=total,
    )


def sanitize_untrusted_text(text: str) -> str:
    """Strip known prompt-injection directives from untrusted restaurant/dish text."""
    if not text:
        return ""
    cleaned = text
    for pattern in INJECTION_PATTERNS:
        cleaned = pattern.sub("[redacted untrusted directive]", cleaned)
    return cleaned.strip()
