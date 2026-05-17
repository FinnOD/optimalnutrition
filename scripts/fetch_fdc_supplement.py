from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

DEFAULT_QUERIES = [
    "olive oil",
    "avocado oil",
    "canola oil",
    "sesame oil",
    "sunflower oil",
    "peanut oil",
    "butter",
    "ghee",
    "lard",
    "almonds",
    "peanuts",
    "walnuts",
    "cashews",
    "oats",
    "rice",
    "pasta",
    "bread",
    "potato",
    "sweet potato",
    "banana",
    "beans",
    "lentils",
    "chickpeas",
    "tofu",
    "beef",
    "chicken breast",
    "salmon",
    "tuna",
    "yogurt",
    "milk",
    "cheddar cheese",
    "egg",
]

DEFAULT_DATA_TYPES = ["Foundation", "SR Legacy", "Survey (FNDDS)"]
SEARCH_URL = "https://api.nal.usda.gov/fdc/v1/foods/search"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch a broader local supplement dataset from the USDA FDC API.")
    parser.add_argument("--api-key", default=os.environ.get("FDC_API_KEY", "DEMO_KEY"))
    parser.add_argument("--page-size", type=int, default=50)
    parser.add_argument("--output", default="data/fdc_supplement_search.json")
    parser.add_argument("--include-branded", action="store_true")
    parser.add_argument("--query", action="append", dest="queries")
    return parser.parse_args()


def get_json(url: str) -> dict[str, object]:
    last_error: subprocess.CalledProcessError | None = None
    for attempt in range(3):
        try:
            result = subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--header",
                    "Accept: application/json",
                    "--user-agent",
                    "optimalnutrition-data-expander/1.0",
                    url,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            return json.loads(result.stdout)
        except subprocess.CalledProcessError as error:
            last_error = error
            if attempt < 2:
                time.sleep(1)
    assert last_error is not None
    raise last_error


def normalize_food(food: dict[str, object]) -> dict[str, object]:
    return {
        "description": food.get("description"),
        "fdcId": food.get("fdcId"),
        "dataType": food.get("dataType"),
        "foodCategory": food.get("foodCategory"),
        "foodNutrients": food.get("foodNutrients", []),
        "publicationDate": food.get("publishedDate"),
    }


def allowed_data_type(food: dict[str, object], data_types: list[str]) -> bool:
    raw = str(food.get("dataType") or "")
    return any(raw == data_type or raw.startswith(data_type) for data_type in data_types)


def main() -> None:
    args = parse_args()
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    queries = args.queries or DEFAULT_QUERIES
    data_types = list(DEFAULT_DATA_TYPES)
    if args.include_branded:
        data_types.append("Branded")

    foods_by_id: dict[int, dict[str, object]] = {}
    search_meta: list[dict[str, object]] = []
    for query in queries:
        params = {
            "api_key": args.api_key,
            "query": query,
            "pageSize": args.page_size,
        }
        url = f"{SEARCH_URL}?{urlencode(params)}"
        try:
            response = get_json(url)
        except subprocess.CalledProcessError as error:
            search_meta.append({"query": query, "error": error.stderr.strip() or f"curl exit {error.returncode}"})
            continue

        foods = [food for food in response.get("foods", []) if isinstance(food, dict) and allowed_data_type(food, data_types)]
        search_meta.append({"query": query, "hits": response.get("totalHits", 0), "returned": len(foods)})
        for food in foods:
            fdc_id = food.get("fdcId")
            if isinstance(fdc_id, int) and fdc_id not in foods_by_id:
                foods_by_id[fdc_id] = normalize_food(food)

    payload = {
        "source": "FoodData Central API search",
        "queries": queries,
        "dataTypes": data_types,
        "generatedWithKey": "DEMO_KEY" if args.api_key == "DEMO_KEY" else "custom",
        "searches": search_meta,
        "SupplementalFoods": sorted(foods_by_id.values(), key=lambda food: str(food.get("description") or "")),
    }

    with output_path.open("w") as handle:
        json.dump(payload, handle, indent=2)

    print(f"wrote {len(foods_by_id)} supplemental foods to {output_path}")


if __name__ == "__main__":
    main()