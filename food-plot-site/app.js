const UNIT_OPTIONS = [
  { key: "per_100g", label: "per 100 g" },
  { key: "per_g", label: "per g" },
  { key: "per_100kcal", label: "per 100 kcal" },
  { key: "per_kcal", label: "per kcal" },
  { key: "pct_calories", label: "% of calories" },
];

const MACRO_KEYS = new Set(["protein_g", "fat_g", "carbs_g"]);

const state = {
  payload: null,
  selectedFood: null,
};

const elements = {};

document.addEventListener("DOMContentLoaded", async () => {
  cacheElements();
  bindEvents();
  state.payload = await loadPayload();
  initControls();
  render();
});

function cacheElements() {
  [
    "plot",
    "food-count",
    "plot-mode",
    "color-mode",
    "search-input",
    "metric-controls",
    "embedding-controls",
    "x-metric",
    "x-unit",
    "y-metric",
    "y-unit",
    "embedding-method",
    "embedding-feature-set",
    "selection-card",
    "neighbors-list",
  ].forEach((id) => {
    elements[id] = document.getElementById(id);
  });
}

function bindEvents() {
  [
    "plot-mode",
    "color-mode",
    "search-input",
    "x-metric",
    "x-unit",
    "y-metric",
    "y-unit",
    "embedding-method",
    "embedding-feature-set",
  ].forEach((id) => {
    elements[id].addEventListener("input", render);
    elements[id].addEventListener("change", render);
  });
}

async function loadPayload() {
  const response = await fetch("./data/foods.json");
  if (!response.ok) {
    throw new Error(`Failed to load data: ${response.status}`);
  }
  return response.json();
}

function initControls() {
  const metrics = state.payload.metrics;
  const metricEntries = Object.entries(metrics);

  metricEntries.forEach(([key, value]) => {
    elements["x-metric"].append(new Option(value.label, key));
    elements["y-metric"].append(new Option(value.label, key));
  });

  UNIT_OPTIONS.forEach((option) => {
    elements["x-unit"].append(new Option(option.label, option.key));
    elements["y-unit"].append(new Option(option.label, option.key));
  });

  elements["x-metric"].value = "energy_kcal";
  elements["x-unit"].value = "per_100g";
  elements["y-metric"].value = "carbs_g";
  elements["y-unit"].value = "per_100g";
  elements["food-count"].textContent = state.payload.food_count;
}

function render() {
  syncVisibleControls();
  syncUnitOptions(elements["x-metric"], elements["x-unit"]);
  syncUnitOptions(elements["y-metric"], elements["y-unit"]);

  const foods = filteredFoods();
  const plotMode = elements["plot-mode"].value;

  if (plotMode === "metric") {
    renderMetricPlot(foods);
  } else {
    renderEmbeddingPlot(foods);
  }

  renderSelection();
  renderNeighbors(foods);
}

function syncVisibleControls() {
  const embeddingMode = elements["plot-mode"].value === "embedding";
  elements["metric-controls"].classList.toggle("hidden", embeddingMode);
  elements["embedding-controls"].classList.toggle("hidden", !embeddingMode);
}

function syncUnitOptions(metricSelect, unitSelect) {
  const currentMetric = metricSelect.value;
  Array.from(unitSelect.options).forEach((option) => {
    const supported = isUnitSupported(currentMetric, option.value);
    option.disabled = !supported;
  });
  if (!isUnitSupported(currentMetric, unitSelect.value)) {
    const next = UNIT_OPTIONS.find((option) => isUnitSupported(currentMetric, option.key));
    unitSelect.value = next.key;
  }
}

function filteredFoods() {
  const query = elements["search-input"].value.trim().toLowerCase();
  if (!query) {
    return state.payload.foods;
  }
  return state.payload.foods.filter((food) => {
    return food.description.toLowerCase().includes(query) || food.category.toLowerCase().includes(query);
  });
}

function metricMeta(metricKey) {
  return state.payload.metrics[metricKey];
}

function isUnitSupported(metricKey, unitKey) {
  if (unitKey === "pct_calories") {
    return MACRO_KEYS.has(metricKey);
  }
  if (unitKey === "per_100g" || unitKey === "per_g") {
    return true;
  }
  if (unitKey === "per_100kcal" || unitKey === "per_kcal") {
    return metricKey !== "energy_kcal" || unitKey === "per_kcal";
  }
  return false;
}

function axisValue(food, metricKey, unitKey) {
  const value = food.nutrients[metricKey];
  if (value == null) {
    return null;
  }
  const energy = food.nutrients.energy_kcal;
  if (unitKey === "per_100g") {
    return value;
  }
  if (unitKey === "per_g") {
    return value / 100;
  }
  if (unitKey === "per_100kcal") {
    return energy > 0 ? (value / energy) * 100 : null;
  }
  if (unitKey === "per_kcal") {
    if (metricKey === "energy_kcal") {
      return 1;
    }
    return energy > 0 ? value / energy : null;
  }
  if (unitKey === "pct_calories") {
    return food.macro_shares[metricKey.replace("_g", "")] * 100;
  }
  return value;
}

function axisLabel(metricKey, unitKey) {
  const meta = metricMeta(metricKey);
  if (unitKey === "pct_calories") {
    return `${meta.label} (% calories)`;
  }
  const option = UNIT_OPTIONS.find((item) => item.key === unitKey);
  return `${meta.label} (${option.label})`;
}

function colorValues(foods) {
  const mode = elements["color-mode"].value;
  if (mode === "category") {
    return { type: "category", values: foods.map((food) => food.category) };
  }
  if (mode === "kcal") {
    return { type: "continuous", values: foods.map((food) => food.nutrients.energy_kcal ?? 0) };
  }
  if (mode === "protein_share") {
    return { type: "continuous", values: foods.map((food) => food.macro_shares.protein * 100) };
  }
  if (mode === "carb_share") {
    return { type: "continuous", values: foods.map((food) => food.macro_shares.carbs * 100) };
  }
  return { type: "continuous", values: foods.map((food) => food.macro_shares.fat * 100) };
}

function categoryColors(values) {
  const palette = [
    "#2e8b57",
    "#ff6b35",
    "#7a5cfa",
    "#b04a5a",
    "#227c9d",
    "#c47f00",
    "#587291",
    "#4f772d",
    "#b56576",
  ];
  const map = new Map();
  values.forEach((value) => {
    if (!map.has(value)) {
      map.set(value, palette[map.size % palette.length]);
    }
  });
  return values.map((value) => map.get(value));
}

function hoverTemplate(food, xLabel, yLabel, xValue, yValue) {
  return [
    `<b>${food.description}</b>`,
    food.category,
    `${xLabel}: ${formatNumber(xValue)}`,
    `${yLabel}: ${formatNumber(yValue)}`,
    `Calories: ${formatNumber(food.nutrients.energy_kcal)} kcal/100g`,
    `Protein: ${formatNumber(food.nutrients.protein_g)} g`,
    `Carbs: ${formatNumber(food.nutrients.carbs_g)} g`,
    `Fat: ${formatNumber(food.nutrients.fat_g)} g`,
  ].join("<br>");
}

function renderMetricPlot(foods) {
  const xMetric = elements["x-metric"].value;
  const yMetric = elements["y-metric"].value;
  const xUnit = elements["x-unit"].value;
  const yUnit = elements["y-unit"].value;
  const xLabel = axisLabel(xMetric, xUnit);
  const yLabel = axisLabel(yMetric, yUnit);

  const rows = foods
    .map((food) => {
      const x = axisValue(food, xMetric, xUnit);
      const y = axisValue(food, yMetric, yUnit);
      return x == null || y == null ? null : { food, x, y };
    })
    .filter(Boolean);

  const colors = colorValues(rows.map((row) => row.food));
  plotScatter({
    rows,
    colors,
    xLabel,
    yLabel,
    title: "Nutrition metric space",
  });
}

function renderEmbeddingPlot(foods) {
  const method = elements["embedding-method"].value;
  const featureSet = elements["embedding-feature-set"].value;
  const rows = foods.map((food) => {
    const [x, y] = food.embeddings[featureSet][method];
    return { food, x, y };
  });
  const colors = colorValues(foods);
  plotScatter({
    rows,
    colors,
    xLabel: `${method.toUpperCase()} 1`,
    yLabel: `${method.toUpperCase()} 2`,
    title: `${featureSet === "macros" ? "Macros" : "Macros + micros"} via ${method.toUpperCase()}`,
  });
}

function plotScatter({ rows, colors, xLabel, yLabel, title }) {
  const marker = colors.type === "category"
    ? {
        size: 12,
        color: categoryColors(colors.values),
        line: { width: 0.8, color: "rgba(23,49,38,0.25)" },
      }
    : {
        size: 12,
        color: colors.values,
        colorscale: [
          [0, "#2e8b57"],
          [0.5, "#ffb703"],
          [1, "#ff6b35"],
        ],
        line: { width: 0.8, color: "rgba(23,49,38,0.25)" },
        colorbar: { title: elements["color-mode"].selectedOptions[0].text },
      };

  const trace = {
    type: "scattergl",
    mode: "markers",
    x: rows.map((row) => row.x),
    y: rows.map((row) => row.y),
    marker,
    text: rows.map((row) => row.food.description),
    customdata: rows.map((row) => row.food),
    hovertemplate: rows
      .map((row) => hoverTemplate(row.food, xLabel, yLabel, row.x, row.y))
      .map((value) => `${value}<extra></extra>`),
  };

  const layout = {
    title: { text: title, font: { family: "Fraunces, serif", size: 24 } },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(255,248,233,0.55)",
    margin: { l: 64, r: 18, t: 60, b: 58 },
    xaxis: {
      title: xLabel,
      zeroline: false,
      gridcolor: "rgba(23,49,38,0.08)",
    },
    yaxis: {
      title: yLabel,
      zeroline: false,
      gridcolor: "rgba(23,49,38,0.08)",
    },
  };

  Plotly.newPlot(elements["plot"], [trace], layout, { responsive: true, displayModeBar: false });
  elements["plot"].on("plotly_click", (event) => {
    state.selectedFood = event.points[0].customdata;
    renderSelection();
    renderNeighbors(filteredFoods());
  });
}

function renderSelection() {
  const food = state.selectedFood;
  if (!food) {
    elements["selection-card"].className = "selection-card empty";
    elements["selection-card"].textContent = "Click a point to inspect that food.";
    return;
  }
  elements["selection-card"].className = "selection-card";
  elements["selection-card"].innerHTML = `
    <div class="selection-title">${food.description}</div>
    <div class="selection-category">${food.category}</div>
    <div class="nutrient-grid">
      ${chip("Calories", `${formatNumber(food.nutrients.energy_kcal)} kcal/100g`)}
      ${chip("Protein", `${formatNumber(food.nutrients.protein_g)} g/100g`)}
      ${chip("Carbs", `${formatNumber(food.nutrients.carbs_g)} g/100g`)}
      ${chip("Fat", `${formatNumber(food.nutrients.fat_g)} g/100g`)}
      ${chip("Protein share", `${formatPercent(food.macro_shares.protein)}`)}
      ${chip("Carb share", `${formatPercent(food.macro_shares.carbs)}`)}
    </div>
  `;
}

function renderNeighbors(foods) {
  if (!state.selectedFood || elements["plot-mode"].value !== "embedding") {
    elements["neighbors-list"].className = "neighbors-list empty";
    elements["neighbors-list"].textContent = "Nearby foods appear here when embedding mode is active.";
    return;
  }
  const method = elements["embedding-method"].value;
  const featureSet = elements["embedding-feature-set"].value;
  const [sx, sy] = state.selectedFood.embeddings[featureSet][method];

  const neighbors = foods
    .filter((food) => food.fdc_id !== state.selectedFood.fdc_id)
    .map((food) => {
      const [x, y] = food.embeddings[featureSet][method];
      const distance = Math.hypot(x - sx, y - sy);
      return { food, distance };
    })
    .sort((left, right) => left.distance - right.distance)
    .slice(0, 6);

  elements["neighbors-list"].className = "neighbors-list";
  elements["neighbors-list"].innerHTML = neighbors
    .map(({ food, distance }) => {
      return `
        <div class="neighbor-item">
          <strong>${food.description}</strong>
          <div>${food.category}</div>
          <div>Distance: ${formatNumber(distance)}</div>
          <div>${formatNumber(food.nutrients.energy_kcal)} kcal/100g</div>
        </div>
      `;
    })
    .join("");
}

function chip(label, value) {
  return `<div class="nutrient-chip"><strong>${label}</strong>${value}</div>`;
}

function formatNumber(value) {
  return Number(value).toFixed(Math.abs(value) >= 10 ? 1 : 2);
}

function formatPercent(value) {
  return `${Math.round(value * 100)}%`;
}