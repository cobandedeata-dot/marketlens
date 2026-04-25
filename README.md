# MarketLens

An end-to-end e-commerce analytics pipeline built in Python. MarketLens ingests raw Amazon India apparel sales data, stores it in a local SQLite database, runs four analytical modules, and renders a fully self-contained, offline-capable interactive HTML report powered by Plotly.

Built as a portfolio project demonstrating data engineering and analytics skills applicable to digital transformation roles.

---

## Key Findings (Amazon India Apparel, Apr–Jun 2022)

| Metric | Value |
|---|---|
| Total orders analysed | ~128,975 |
| Gross revenue (shipped orders) | ₹78.6M |
| Overall cancellation rate | ~14% |
| Top category by revenue | Set — ₹35.7M (49.8% revenue share) |
| Top state by order volume | Maharashtra |
| FBA vs Merchant cancellation gap | FBA outperforms Merchant by ~8–12 pp per category |

These numbers are computed directly from the data — every figure in the report is reproducible by re-running the pipeline.

---

## Architecture

```
CSV file (66 MB)
      │
      ▼
┌─────────────┐
│   Ingest    │  src/ingest/ingest.py
│  (pandas)   │  Cleans, validates, normalises
└──────┬──────┘
       │  raw_orders table
       ▼
┌─────────────┐
│   SQLite    │  data/marketlens.db
│  database   │  Central store — all stages read from here
└──────┬──────┘
       │
       ▼
┌──────────────────────────────────────────────┐
│                  Analysis                     │  src/analysis/
│                                              │
│  metric_category_value.py   →  analysis_category_value   (8 rows)  │
│  metric_weekly_trend.py     →  analysis_weekly_trend     (14 rows) │
│  metric_state_geo.py        →  analysis_state_geo        (20 rows) │
│  metric_fulfilment_quality.py → analysis_fulfilment_quality (14 rows) │
└──────────────────────────────────────────────┘
       │
       ▼
┌─────────────┐
│   Report    │  src/report/
│  (Plotly +  │  4 interactive charts → Jinja2 template
│   Jinja2)   │  → reports/report_latest.html
└─────────────┘
```

---

## Tech Stack

| Library | Version | Role |
|---|---|---|
| pandas | 3.0.2 | Ingestion, cleaning, groupby aggregations |
| SQLAlchemy | 2.0.49 | Engine abstraction over SQLite |
| DuckDB | 1.5.2 | Ad-hoc audit queries (scripts/validate_amount.py) |
| Plotly | 6.7.0 | Interactive charts, fully inline (no CDN) |
| Jinja2 | 3.1.6 | HTML report templating |
| PyYAML | 6.0.3 | Single config file drives all paths and thresholds |
| loguru | 0.7.3 | Structured logging across all pipeline stages |
| numpy | 2.4.4 | Linear regression for trend direction |

**Why SQLite?** Zero-dependency, file-based, and sufficient for ~130K rows. SQLAlchemy means swapping to PostgreSQL later requires only a connection string change.

**Why Plotly inline?** The report works with no internet connection — `include_plotlyjs='inline'` on the first chart bundles the JS; subsequent charts reuse the already-loaded library. No CDN call, no external assets.

**Why config-driven?** Every path, table name, threshold, and colour lives in `config/config.yaml`. Nothing is hardcoded in source files. Changing the output directory or colour palette requires editing one file.

---

## Report Preview

Open `reports/report_latest.html` in any browser after running the pipeline. The report contains:

1. **Category Value** — Horizontal grouped bar: order share vs revenue share per category, with revenue index annotations.
2. **Fulfilment Quality** — Grouped bar: Amazon FBA vs Merchant cancel rates per top-6 category, with delta annotations and a weighted-average reference line.
3. **Weekly Order Trend** — Dual-axis combo: stacked area (Shipped + Cancelled volume) on the left y-axis, cancellation rate % line on the right. Partial ISO weeks are shaded at reduced opacity.
4. **State Geography** — Bubble scatter: order volume (log x) vs average order value (linear y), bubble sized by total revenue. Quadrant lines at median values.

---

## Getting Started

### 1. Get the dataset

The source CSV is not included in this repository (66 MB). Download it from Kaggle:

> **Amazon Sales Report** — [https://www.kaggle.com/datasets/thedevastator/unlock-profits-with-e-commerce-sales-data](https://www.kaggle.com/datasets/thedevastator/unlock-profits-with-e-commerce-sales-data)

After downloading, place the file at:

```
data/Amazon_Sale_Report.csv
```

Create the `data/` directory if it does not exist:

```bash
mkdir -p data
```

### 2. Clone the repository

```bash
git clone https://github.com/cobandedeata/marketlens.git
cd marketlens
```

### 3. Create and activate a virtual environment

```bash
python3.12 -m venv marketlens_env
source marketlens_env/bin/activate   # Windows: marketlens_env\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the full pipeline

```bash
python run.py --source data/Amazon_Sale_Report.csv
```

This runs all three stages in order: ingest → analyze → report.

The report is written to `reports/report_latest.html`. Open it in any browser.

---

## CLI Reference

```bash
# Full pipeline
python run.py --source data/Amazon_Sale_Report.csv

# Individual stages
python run.py --source data/Amazon_Sale_Report.csv --ingest   # ingest only
python run.py --analyze                                        # analysis only
python run.py --report                                         # report only
```

| Flag | Description |
|---|---|
| `--source PATH` | Path to source CSV (required when ingest runs) |
| `--ingest` | Run ingest stage only |
| `--analyze` | Run analysis stage only |
| `--report` | Run report generation only |

If no stage flag is given, all three stages run in order.

---

## Project Structure

```
marketlens/
├── config/
│   └── config.yaml               # All paths, thresholds, colours — single source of truth
├── data/                         # Not committed — place Amazon_Sale_Report.csv here
├── reports/
│   └── report_latest.html        # Most recent report (committed; regenerate anytime)
├── scripts/
│   └── validate_amount.py        # Standalone data-quality audit script
├── src/
│   ├── ingest/
│   │   └── ingest.py             # CSV → SQLite pipeline
│   ├── analysis/
│   │   ├── __init__.py           # run_all() orchestrator
│   │   ├── _preprocess.py        # Shared enrichment (derived columns)
│   │   ├── metric_category_value.py
│   │   ├── metric_weekly_trend.py
│   │   ├── metric_state_geo.py
│   │   └── metric_fulfilment_quality.py
│   └── report/
│       ├── builder.py            # Report orchestrator
│       ├── style.py              # Colours, formatters, base layout
│       ├── charts/
│       │   ├── category_value.py
│       │   ├── weekly_trend.py
│       │   ├── state_geo.py
│       │   └── fulfilment_quality.py
│       └── templates/
│           └── report.html.j2    # Jinja2 HTML template
├── requirements.txt
├── run.py                        # Entry point
└── LICENSE
```

---

## Configuration

All settings live in `config/config.yaml`. Key sections:

```yaml
database:
  path: data/marketlens.db
  raw_table: raw_orders

ingestion:
  source_path: data/Amazon_Sale_Report.csv
  date_format: "%m-%d-%y"

report:
  output_dir: reports/
  top_n_categories: 8
  style:
    color_revenue: "#1f4e79"
    color_cancelled: "#c0392b"
    font_family: "Inter, system-ui, sans-serif"

analysis:
  excluded_categories: ["Dupatta"]
  state_geo:
    top_n_states: 20
    min_orders_per_state: 50
```

---

## Data Attribution

Dataset: **Amazon Sales Report** by The Devastator, published on Kaggle under the [CC0: Public Domain](https://creativecommons.org/publicdomain/zero/1.0/) licence.

---

## License

[MIT](LICENSE) © 2026 Ata Cobandede
