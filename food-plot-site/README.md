# Food Plot Site

Static GitHub Pages app for exploring foods from the USDA FoundationFoods export.

## Build data

From the repository root:

```bash
./bin/python scripts/export_plot_data.py
```

That writes `data/foods.json` for the static app.

## Serve locally

```bash
cd food-plot-site
python3 -m http.server 8000
```

Then open `http://localhost:8000`.

## Publish in a separate repo

This project is set up to publish from inside the main `optimalnutrition` repository.

### GitHub Pages from the main repo

1. Push the root repository to GitHub.
2. In the GitHub repository settings, open `Pages`.
3. Set the source to `GitHub Actions`.
4. Push to `main` and the workflow at `.github/workflows/deploy-pages.yml` will rebuild `data/foods.json` and publish this folder.

### Local refresh before commit

```bash
./bin/python scripts/export_plot_data.py --output food-plot-site/data/foods.json
```