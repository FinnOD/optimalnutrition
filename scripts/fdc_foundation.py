from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENERGY_NUMBER = "208"
PROTEIN_NUMBER = "203"
FAT_NUMBER = "204"
CARB_NUMBER = "205"
KNOWN_TOP_LEVEL_KEYS = (
    "FoundationFoods",
    "SurveyFoods",
    "SRLegacyFoods",
    "BrandedFoods",
    "SupplementalFoods",
)


@dataclass(frozen=True)
class FoodRecord:
    description: str
    fdc_id: int | None
    category: str
    kcal_per_100g: float
    protein_g_per_100g: float
    fat_g_per_100g: float
    carbs_g_per_100g: float

    @property
    def macro_calories(self) -> float:
        return (self.protein_g_per_100g * 4.0) + (self.carbs_g_per_100g * 4.0) + (self.fat_g_per_100g * 9.0)

    @property
    def macro_shares(self) -> dict[str, float]:
        total = self.macro_calories
        if total <= 0:
            return {"protein": 0.0, "fat": 0.0, "carbs": 0.0}
        return {
            "protein": (self.protein_g_per_100g * 4.0) / total,
            "fat": (self.fat_g_per_100g * 9.0) / total,
            "carbs": (self.carbs_g_per_100g * 4.0) / total,
        }


def load_dataset(path: str | Path) -> Any:
    dataset_path = Path(path)
    with dataset_path.open() as handle:
        return json.load(handle)


def dataset_files(path: str | Path) -> list[Path]:
    dataset_path = Path(path)
    if dataset_path.is_dir():
        return sorted(file_path for file_path in dataset_path.glob("*.json") if file_path.is_file())
    return [dataset_path]


def foods_from_dataset(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [food for food in data if isinstance(food, dict)]
    if not isinstance(data, dict):
        return []

    foods: list[dict[str, Any]] = []
    for key in KNOWN_TOP_LEVEL_KEYS:
        value = data.get(key)
        if isinstance(value, list):
            foods.extend(food for food in value if isinstance(food, dict))
    return foods


def foundation_foods(path: str | Path) -> list[dict[str, Any]]:
    foods: list[dict[str, Any]] = []
    for file_path in dataset_files(path):
        foods.extend(foods_from_dataset(load_dataset(file_path)))
    if not foods:
        raise ValueError(f"Expected supported food arrays in {path}")
    return foods


def nutrient_amounts(food: dict[str, Any]) -> dict[str, float]:
    amounts: dict[str, float] = {}
    for nutrient_entry in food.get("foodNutrients", []):
        if not isinstance(nutrient_entry, dict):
            continue
        nutrient = nutrient_entry.get("nutrient")
        number = None
        if isinstance(nutrient, dict):
            number = nutrient.get("number")
        else:
            number = nutrient_entry.get("nutrientNumber")

        amount = nutrient_entry.get("amount")
        if amount is None:
            amount = nutrient_entry.get("value")
        if number is None or amount is None:
            continue
        try:
            amounts[str(number)] = float(amount)
        except (TypeError, ValueError):
            continue
    return amounts


def build_food_record(food: dict[str, Any]) -> FoodRecord | None:
    amounts = nutrient_amounts(food)
    kcal = amounts.get(ENERGY_NUMBER)
    protein = amounts.get(PROTEIN_NUMBER)
    fat = amounts.get(FAT_NUMBER)
    carbs = amounts.get(CARB_NUMBER)
    if kcal is None or protein is None or fat is None or carbs is None:
        return None

    category = "Unknown"
    category_data = food.get("foodCategory")
    if isinstance(category_data, dict):
        category = str(category_data.get("description") or category)
    elif isinstance(food.get("foodCategory"), str):
        category = str(food.get("foodCategory"))

    return FoodRecord(
        description=str(food.get("description") or "Unknown food"),
        fdc_id=food.get("fdcId") if isinstance(food.get("fdcId"), int) else None,
        category=category,
        kcal_per_100g=kcal,
        protein_g_per_100g=protein,
        fat_g_per_100g=fat,
        carbs_g_per_100g=carbs,
    )


def valid_food_records(path: str | Path) -> list[FoodRecord]:
    records: list[FoodRecord] = []
    for food in foundation_foods(path):
        record = build_food_record(food)
        if record is not None:
            records.append(record)
    return records