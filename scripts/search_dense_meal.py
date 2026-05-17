from __future__ import annotations

import argparse
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from fdc_foundation import FoodRecord, valid_food_records


@dataclass(frozen=True)
class MealResult:
    foods: tuple[FoodRecord, ...]
    weights: tuple[float, ...]
    kcal_per_100g: float
    protein_g_per_100g: float
    fat_g_per_100g: float
    carbs_g_per_100g: float
    macro_shares: dict[str, float]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search for calorically dense food combinations that stay within fuzzy macro ranges."
    )
    parser.add_argument(
        "dataset",
        nargs="?",
        default="data/FoodData_Central_foundation_food_json_2026-04-30.json",
        help="Path to the FoundationFoods JSON file.",
    )
    parser.add_argument("--top-candidates", type=int, default=60, help="How many foods to consider in the search pool.")
    parser.add_argument("--max-foods", type=int, choices=(1, 2, 3), default=3, help="Maximum foods in a meal.")
    parser.add_argument("--step", type=int, default=5, help="Weight step in percent for the mixture search.")
    parser.add_argument("--show", type=int, default=10, help="How many meal results to print.")
    parser.add_argument("--carb-min", type=float, default=0.40)
    parser.add_argument("--carb-max", type=float, default=0.60)
    parser.add_argument("--protein-min", type=float, default=0.10)
    parser.add_argument("--protein-max", type=float, default=0.20)
    parser.add_argument("--fat-min", type=float, default=0.20)
    parser.add_argument("--fat-max", type=float, default=0.40)
    return parser.parse_args()


def macro_shares(protein_g: float, fat_g: float, carbs_g: float) -> dict[str, float]:
    total = (protein_g * 4.0) + (carbs_g * 4.0) + (fat_g * 9.0)
    if total <= 0:
        return {"protein": 0.0, "fat": 0.0, "carbs": 0.0}
    return {
        "protein": (protein_g * 4.0) / total,
        "fat": (fat_g * 9.0) / total,
        "carbs": (carbs_g * 4.0) / total,
    }


def in_bounds(shares: dict[str, float], args: argparse.Namespace) -> bool:
    return (
        args.carb_min <= shares["carbs"] <= args.carb_max
        and args.protein_min <= shares["protein"] <= args.protein_max
        and args.fat_min <= shares["fat"] <= args.fat_max
    )


def candidate_pool(records: list[FoodRecord], top_candidates: int) -> list[FoodRecord]:
    ranked: dict[int | None, FoodRecord] = {}
    leader_sets = [
        sorted(records, key=lambda item: item.kcal_per_100g, reverse=True),
        sorted(records, key=lambda item: item.protein_g_per_100g, reverse=True),
        sorted(records, key=lambda item: item.fat_g_per_100g, reverse=True),
        sorted(records, key=lambda item: item.carbs_g_per_100g, reverse=True),
    ]
    for leaderboard in leader_sets:
        for record in leaderboard[:top_candidates]:
            ranked[record.fdc_id] = record
    return list(ranked.values())


def compositions(parts: int, total: int) -> list[tuple[int, ...]]:
    if parts == 1:
        return [(total,)]
    if parts == 2:
        return [(first, total - first) for first in range(1, total)]
    result: list[tuple[int, ...]] = []
    for first in range(1, total - 1):
        for second in range(1, total - first):
            third = total - first - second
            if third >= 1:
                result.append((first, second, third))
    return result


def combine(foods: tuple[FoodRecord, ...], weights: tuple[float, ...]) -> MealResult:
    kcal = sum(food.kcal_per_100g * weight for food, weight in zip(foods, weights, strict=True))
    protein = sum(food.protein_g_per_100g * weight for food, weight in zip(foods, weights, strict=True))
    fat = sum(food.fat_g_per_100g * weight for food, weight in zip(foods, weights, strict=True))
    carbs = sum(food.carbs_g_per_100g * weight for food, weight in zip(foods, weights, strict=True))
    shares = macro_shares(protein, fat, carbs)
    return MealResult(
        foods=foods,
        weights=weights,
        kcal_per_100g=kcal,
        protein_g_per_100g=protein,
        fat_g_per_100g=fat,
        carbs_g_per_100g=carbs,
        macro_shares=shares,
    )


def search(records: list[FoodRecord], args: argparse.Namespace) -> list[MealResult]:
    scale = 100 // args.step
    results: list[MealResult] = []
    for food_count in range(1, args.max_foods + 1):
        for foods in combinations(records, food_count):
            for parts in compositions(food_count, scale):
                weights = tuple(part / scale for part in parts)
                result = combine(foods, weights)
                if in_bounds(result.macro_shares, args):
                    results.append(result)
    results.sort(
        key=lambda item: (
            item.kcal_per_100g,
            item.fat_g_per_100g,
            item.protein_g_per_100g,
        ),
        reverse=True,
    )
    return results


def format_foods(result: MealResult) -> str:
    formatted = []
    for food, weight in zip(result.foods, result.weights, strict=True):
        formatted.append(f"{weight:.0%} {food.description}")
    return " + ".join(formatted)


def main() -> None:
    args = parse_args()
    dataset_path = Path(args.dataset)
    records = valid_food_records(dataset_path)
    pool = candidate_pool(records, args.top_candidates)
    results = search(pool, args)

    print(f"dataset: {dataset_path}")
    print(f"foods_with_complete_macros: {len(records)}")
    print(f"search_pool_size: {len(pool)}")
    print(f"macro_targets: carbs {args.carb_min:.0%}-{args.carb_max:.0%}, protein {args.protein_min:.0%}-{args.protein_max:.0%}, fat {args.fat_min:.0%}-{args.fat_max:.0%}")

    if not results:
        print("No combinations matched the requested macro bounds.")
        return

    print()
    for index, result in enumerate(results[: args.show], start=1):
        shares = result.macro_shares
        print(
            f"{index:>2}. {result.kcal_per_100g:>6.1f} kcal/100g"
            f" | P {result.protein_g_per_100g:>5.1f} g"
            f" C {result.carbs_g_per_100g:>5.1f} g"
            f" F {result.fat_g_per_100g:>5.1f} g"
            f" | split C {shares['carbs']:.0%} P {shares['protein']:.0%} F {shares['fat']:.0%}"
        )
        print(f"    {format_foods(result)}")


if __name__ == "__main__":
    main()