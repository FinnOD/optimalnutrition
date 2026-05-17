from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
import umap

from fdc_foundation import build_food_record, foundation_foods, nutrient_amounts

METRICS = {
    "energy_kcal": {"number": "208", "label": "Calories", "unit": "kcal"},
    "protein_g": {"number": "203", "label": "Protein", "unit": "g"},
    "fat_g": {"number": "204", "label": "Fat", "unit": "g"},
    "carbs_g": {"number": "205", "label": "Carbs", "unit": "g"},
    "fiber_g": {"number": "291", "label": "Fiber", "unit": "g"},
    "calcium_mg": {"number": "301", "label": "Calcium", "unit": "mg"},
    "iron_mg": {"number": "303", "label": "Iron", "unit": "mg"},
    "magnesium_mg": {"number": "304", "label": "Magnesium", "unit": "mg"},
    "phosphorus_mg": {"number": "305", "label": "Phosphorus", "unit": "mg"},
    "potassium_mg": {"number": "306", "label": "Potassium", "unit": "mg"},
    "sodium_mg": {"number": "307", "label": "Sodium", "unit": "mg"},
    "zinc_mg": {"number": "309", "label": "Zinc", "unit": "mg"},
    "copper_mg": {"number": "312", "label": "Copper", "unit": "mg"},
    "manganese_mg": {"number": "315", "label": "Manganese", "unit": "mg"},
    "selenium_mcg": {"number": "317", "label": "Selenium", "unit": "mcg"},
    "vitamin_a_rae_mcg": {"number": "320", "label": "Vitamin A (RAE)", "unit": "mcg"},
    "vitamin_e_mg": {"number": "323", "label": "Vitamin E", "unit": "mg"},
    "vitamin_c_mg": {"number": "401", "label": "Vitamin C", "unit": "mg"},
    "thiamin_mg": {"number": "404", "label": "Thiamin", "unit": "mg"},
    "riboflavin_mg": {"number": "405", "label": "Riboflavin", "unit": "mg"},
    "niacin_mg": {"number": "406", "label": "Niacin", "unit": "mg"},
    "vitamin_b6_mg": {"number": "415", "label": "Vitamin B6", "unit": "mg"},
    "folate_mcg": {"number": "417", "label": "Folate", "unit": "mcg"},
    "choline_mg": {"number": "421", "label": "Choline", "unit": "mg"},
    "vitamin_k_mcg": {"number": "430", "label": "Vitamin K", "unit": "mcg"},
}

EMBEDDING_FEATURE_SETS = {
    "macros": ["energy_kcal", "protein_g", "fat_g", "carbs_g", "fiber_g"],
    "macros_micros": [
        "energy_kcal",
        "protein_g",
        "fat_g",
        "carbs_g",
        "fiber_g",
        "calcium_mg",
        "iron_mg",
        "magnesium_mg",
        "phosphorus_mg",
        "potassium_mg",
        "sodium_mg",
        "zinc_mg",
        "copper_mg",
        "manganese_mg",
        "selenium_mcg",
        "vitamin_a_rae_mcg",
        "vitamin_e_mg",
        "vitamin_c_mg",
        "thiamin_mg",
        "riboflavin_mg",
        "niacin_mg",
        "vitamin_b6_mg",
        "folate_mcg",
        "choline_mg",
        "vitamin_k_mcg",
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a browser-friendly food dataset and precomputed embeddings.")
    parser.add_argument(
        "dataset",
        nargs="?",
        default="data/FoodData_Central_foundation_food_json_2026-04-30.json",
        help="Path to the FoundationFoods JSON file.",
    )
    parser.add_argument(
        "--output",
        default="food-plot-site/data/foods.json",
        help="Path to the generated JSON payload.",
    )
    return parser.parse_args()


def median_impute(values: np.ndarray) -> np.ndarray:
    medians = np.nanmedian(values, axis=0)
    medians = np.where(np.isnan(medians), 0.0, medians)
    indices = np.where(np.isnan(values))
    result = values.copy()
    result[indices] = medians[indices[1]]
    return result


def zscore(values: np.ndarray) -> np.ndarray:
    means = values.mean(axis=0)
    stds = values.std(axis=0)
    stds = np.where(stds == 0, 1.0, stds)
    return (values - means) / stds


def safe_perplexity(sample_count: int) -> float:
    if sample_count <= 3:
        return 2.0
    return float(min(20, max(5, (sample_count - 1) // 3)))


def build_feature_matrix(rows: list[dict[str, object]], feature_keys: list[str]) -> np.ndarray:
    matrix: list[list[float]] = []
    for row in rows:
        nutrients = row["nutrients"]
        matrix.append([
            float(nutrients.get(key)) if nutrients.get(key) is not None else np.nan
            for key in feature_keys
        ])
    values = np.asarray(matrix, dtype=float)
    values = median_impute(values)
    values = np.log1p(np.clip(values, a_min=0.0, a_max=None))
    return zscore(values)


def compute_embeddings(values: np.ndarray) -> dict[str, list[list[float]]]:
    pca = PCA(n_components=2, random_state=42)
    tsne = TSNE(
        n_components=2,
        init="pca",
        learning_rate="auto",
        perplexity=safe_perplexity(len(values)),
        random_state=42,
    )
    umap_model = umap.UMAP(n_components=2, n_neighbors=12, min_dist=0.2, random_state=42)
    return {
        "pca": pca.fit_transform(values).tolist(),
        "tsne": tsne.fit_transform(values).tolist(),
        "umap": umap_model.fit_transform(values).tolist(),
    }


def build_rows(dataset_path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for food in foundation_foods(dataset_path):
        if not isinstance(food, dict):
            continue
        record = build_food_record(food)
        if record is None:
            continue

        amounts = nutrient_amounts(food)
        nutrient_payload: dict[str, float | None] = {}
        for metric_key, metadata in METRICS.items():
            nutrient_payload[metric_key] = amounts.get(metadata["number"])

        macro_calories = (record.protein_g_per_100g * 4.0) + (record.carbs_g_per_100g * 4.0) + (record.fat_g_per_100g * 9.0)
        rows.append(
            {
                "description": record.description,
                "fdc_id": record.fdc_id,
                "category": record.category,
                "nutrients": nutrient_payload,
                "macro_shares": {
                    "protein": 0.0 if macro_calories <= 0 else (record.protein_g_per_100g * 4.0) / macro_calories,
                    "fat": 0.0 if macro_calories <= 0 else (record.fat_g_per_100g * 9.0) / macro_calories,
                    "carbs": 0.0 if macro_calories <= 0 else (record.carbs_g_per_100g * 4.0) / macro_calories,
                },
            }
        )
    rows.sort(key=lambda item: (float(item["nutrients"]["energy_kcal"] or 0.0), item["description"]), reverse=True)
    return rows


def attach_embeddings(rows: list[dict[str, object]]) -> None:
    embeddings_by_set: dict[str, dict[str, list[list[float]]]] = {}
    for feature_set_name, feature_keys in EMBEDDING_FEATURE_SETS.items():
        matrix = build_feature_matrix(rows, feature_keys)
        embeddings_by_set[feature_set_name] = compute_embeddings(matrix)

    for index, row in enumerate(rows):
        row["embeddings"] = {}
        for feature_set_name, embedding_variants in embeddings_by_set.items():
            row["embeddings"][feature_set_name] = {
                method: coords[index] for method, coords in embedding_variants.items()
            }


def feature_coverage(rows: list[dict[str, object]]) -> dict[str, int]:
    coverage: dict[str, int] = {key: 0 for key in METRICS}
    for row in rows:
        nutrients = row["nutrients"]
        for key in coverage:
            if nutrients.get(key) is not None:
                coverage[key] += 1
    return coverage


def main() -> None:
    args = parse_args()
    dataset_path = Path(args.dataset)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = build_rows(dataset_path)
    attach_embeddings(rows)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_dataset": str(dataset_path),
        "food_count": len(rows),
        "metrics": METRICS,
        "embedding_feature_sets": EMBEDDING_FEATURE_SETS,
        "feature_coverage": feature_coverage(rows),
        "foods": rows,
    }

    with output_path.open("w") as handle:
        json.dump(payload, handle, indent=2)

    print(f"wrote {len(rows)} foods to {output_path}")


if __name__ == "__main__":
    main()