from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from fdc_foundation import (
    CARB_NUMBER,
    ENERGY_NUMBER,
    FAT_NUMBER,
    PROTEIN_NUMBER,
    foundation_foods,
    nutrient_amounts,
    valid_food_records,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Explore the structure and macro coverage of the USDA FoundationFoods JSON dump."
    )
    parser.add_argument(
        "dataset",
        nargs="?",
        default="data/FoodData_Central_foundation_food_json_2026-04-30.json",
        help="Path to the FoundationFoods JSON file.",
    )
    parser.add_argument("--top", type=int, default=10, help="How many rows to show in each ranking.")
    return parser.parse_args()


def print_heading(title: str) -> None:
    print(f"\n{title}")
    print("-" * len(title))


def main() -> None:
    args = parse_args()
    dataset_path = Path(args.dataset)
    foods = foundation_foods(dataset_path)
    food_dicts = [food for food in foods if isinstance(food, dict)]
    records = valid_food_records(dataset_path)

    root_keys = sorted({key for food in food_dicts for key in food.keys()})
    category_counts = Counter(
        str(food.get("foodCategory", {}).get("description", "Unknown")) for food in food_dicts
    )

    missing_nutrient_objects = sum(
        1
        for food in food_dicts
        for nutrient_entry in food.get("foodNutrients", [])
        if not isinstance(nutrient_entry.get("nutrient"), dict)
    )

    coverage = Counter()
    for food in food_dicts:
        amounts = nutrient_amounts(food)
        for number in (ENERGY_NUMBER, PROTEIN_NUMBER, FAT_NUMBER, CARB_NUMBER):
            if number in amounts:
                coverage[number] += 1

    print_heading("Dataset summary")
    print(f"file: {dataset_path}")
    print(f"size_mb: {dataset_path.stat().st_size / (1024 * 1024):.2f}")
    print(f"food_count_raw: {len(foods)}")
    print(f"food_count_objects: {len(food_dicts)}")
    print(f"foods_with_complete_macros: {len(records)}")
    print(f"missing_nutrient_objects: {missing_nutrient_objects}")

    print_heading("Food object keys")
    print(", ".join(root_keys))

    print_heading("Macro coverage")
    print(f"energy_kcal ({ENERGY_NUMBER}): {coverage[ENERGY_NUMBER]}/{len(food_dicts)}")
    print(f"protein ({PROTEIN_NUMBER}): {coverage[PROTEIN_NUMBER]}/{len(food_dicts)}")
    print(f"fat ({FAT_NUMBER}): {coverage[FAT_NUMBER]}/{len(food_dicts)}")
    print(f"carbs ({CARB_NUMBER}): {coverage[CARB_NUMBER]}/{len(food_dicts)}")

    print_heading(f"Top {args.top} categories")
    for category, count in category_counts.most_common(args.top):
        print(f"{count:>3}  {category}")

    print_heading(f"Top {args.top} foods by kcal per 100 g")
    for record in sorted(records, key=lambda item: item.kcal_per_100g, reverse=True)[: args.top]:
        shares = record.macro_shares
        print(
            f"{record.kcal_per_100g:>6.1f} kcal  {record.description}"
            f" | P {record.protein_g_per_100g:>5.1f} g"
            f" C {record.carbs_g_per_100g:>5.1f} g"
            f" F {record.fat_g_per_100g:>5.1f} g"
            f" | split C {shares['carbs']:.0%} P {shares['protein']:.0%} F {shares['fat']:.0%}"
        )

    print_heading(f"Top {args.top} foods by each macro")
    leaders = {
        "protein_g_per_100g": "Protein",
        "carbs_g_per_100g": "Carbs",
        "fat_g_per_100g": "Fat",
    }
    for attribute, label in leaders.items():
        print(f"{label} leaders:")
        for record in sorted(records, key=lambda item: getattr(item, attribute), reverse=True)[: args.top]:
            value = getattr(record, attribute)
            print(f"  {value:>6.1f} g  {record.description}")


if __name__ == "__main__":
    main()