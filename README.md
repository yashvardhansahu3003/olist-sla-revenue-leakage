# Olist Marketplace SLA & Revenue Leakage Analytics

**Live Interactive Dashboard:** https://olist.dihh.in | **Repository:** https://github.com/yashvardhansahu3003/olist-sla-revenue-leakage

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SciPy](https://img.shields.io/badge/SciPy-Hypothesis_Tests-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![Excel](https://img.shields.io/badge/Excel-Power_Query_%26_KPIs-217346?logo=microsoft-excel&logoColor=white)](excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx)
[![Tableau Public](https://img.shields.io/badge/Tableau_Public-TWBX_Ready-E97627?logo=tableau&logoColor=white)](tableau/Olist_SLA_Revenue_Leakage.twbx)

End-to-end marketplace logistics and revenue risk analytics pipeline built on **99,441 real Brazilian e-commerce orders** (`R$ 16.01M` total payment volume) from the Olist public dataset. The pipeline normalizes 9 raw relational CSV tables into **PostgreSQL 16**, quantifies the customer satisfaction cliff caused by late deliveries using **SciPy** non-parametric hypothesis tests, and surfaces regional revenue leakage and seller concentration across a **live GitHub Pages executive dashboard** (`https://olist.dihh.in`), an **Excel Power Query KPI workbook**, and a **Tableau Public** package.

---

## Verified Executive Findings

| Metric | Verified Result | Analytical Context |
| --- | --- | --- |
| **Total Marketplace Orders** | **99,441** | `96,470` delivered & SLA-eligible (`R$ 15.42M` delivered revenue) |
| **On-Time Delivery Rate** | **93.23%** | Delivered on or before `order_estimated_delivery_date` |
| **Severe SLA Breach Rate (`> 3` days late)** | **4.83%** | `4,664` evaluated orders (`4,529` with customer reviews) |
| **5-Star Review Share (`<= 3d` vs `> 3d`)** | **61.68% -> 9.74%** | **51.94 pp drop** (**84.21% relative drop**); 1-star jumps `6.90% -> 65.58%` |
| **Mann-Whitney U & Chi-Square Tests** | **p < 0.01** | `U = 360,468,783.5` (`r = 0.7436`); `χ² = 4,819.97` (Cramér's `V = 0.2243`) |
| **Direct At-Risk Revenue (`> 3d` breach)** | **R$ 856,025.20** | `R$ 1,151,009.12` across all late deliveries (`> 0d`) |
| **Top Regional Exposure (`RJ` + `SP`)** | **R$ 407,059.20** | **47.55%** of national severe-breach revenue (`RJ` breach rate: `9.70%`) |
| **Seller Risk Concentration** | **26.22%** | Driven by just the **top 20 sellers** (`1.6%` of active cohort `>= 10` orders) |

---

## Visual Analytics

| Delivery SLA Dose-Response Cliff | Regional At-Risk Revenue (`R$`) |
| :---: | :---: |
| ![SLA Review Cliff](reports/figures/fig1_sla_review_cliff.png) | ![Regional Revenue Leakage](reports/figures/fig2_regional_revenue_leakage.png) |

| Monthly SLA Breach Trends | Seller Risk Pareto Concentration |
| :---: | :---: |
| ![Monthly SLA Trends](reports/figures/fig3_monthly_sla_trends.png) | ![Seller Pareto Risk](reports/figures/fig4_seller_pareto_risk.png) |

---

## Architecture & Methodology

1. **PostgreSQL 16 Normalization & SQL ETL (`sql/`)**:
   - Normalizes all 9 raw Olist tables (`1.45M+` total rows) into a 3NF `core` schema and `analytics` views using modular CTEs and window functions (`ROW_NUMBER()`, `DENSE_RANK()`, `PERCENTILE_CONT`, `SUM() OVER`).
   - Resolves `2,965` null delivery timestamps (`8` orders marked `delivered` without timestamps, `6` non-delivered orders with anomalous timestamps), `775` orphan orders lacking items, `1` order lacking payments, `3` unmapped category keys, `547` multi-review orders, and `2,961` multi-row split payments (`R$ 16,008,872.12` reconciled to the cent with zero join fan-out).
2. **SciPy Hypothesis Testing (`src/analytics/hypothesis_tests.py`)**:
   - Runs **Mann-Whitney U** (`U = 360,468,783.5`, `p < 0.01`) on ordinal review scores and **Pearson's Chi-Square** (`χ² = 4,819.97`, `p < 0.01`, `14.92x` odds ratio) on 5-star review share, plus sensitivity checks against strictly on-time orders (`<= 0d`: `-52.53 pp` / `-84.36%` relative drop) and across all 5 Brazilian macro-regions.
3. **Interactive Web, Excel & Tableau Deliverables**:
   - **Live Web Dashboard**: [`docs/index.html`](docs/index.html) published at **https://olist.dihh.in** with macro-region filtering, interactive SVG dose-response/state/monthly charts, searchable state & seller tables, and statistical/DQ audit logs.
   - **Excel KPI Workbook**: [`excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx`](excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx) + [Power Query M scripts](excel/power_query/).
   - **Tableau Public Package**: [`tableau/Olist_SLA_Revenue_Leakage.twbx`](tableau/Olist_SLA_Revenue_Leakage.twbx).

---

## Project Structure

```text
├── sql/                   # 01_raw_schema -> 05_data_quality_checks SQL pipeline
├── src/
│   ├── config.py          # Repo-relative paths & database settings
│   ├── db/                # PostgreSQL connection (DATABASE_URL or pgserver) & COPY loader
│   ├── analytics/         # SciPy hypothesis tests, KPI engine & matplotlib PNG generator
│   └── export/            # CSV marts, Excel workbook, Tableau .twbx & docs/index.html builder
├── excel/                 # KPI workbook (.xlsx) + Power Query M scripts (.pq)
├── tableau/               # Tableau .twb / .twbx & aggregated CSV extracts
├── docs/                  # GitHub Pages dashboard (index.html, CNAME) & setup guides
├── reports/               # Verified metrics_summary.json, executive_summary.md & figures/*.png
├── scripts/run_all.py     # One-command pipeline runner
├── tests/                 # Pytest suite (data quality, SciPy stats, exports & docs)
├── docker-compose.yml     # Optional PostgreSQL 16 service
├── pyproject.toml         # Editable package & pytest configuration
└── Makefile
```

---

## Quickstart

### Zero-Config Local Run (Embedded PostgreSQL 16 via `pgserver`)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools
pip install -e .
make download               # Downloads the 9 Olist CSVs into data/raw/
python scripts/run_all.py   # Runs ETL, SciPy tests, charts, Excel, Tableau & docs/index.html
pytest -v                   # Verifies database invariants, stats, exports & docs
```

### Using Docker PostgreSQL 16
```bash
docker compose up -d
cp .env.example .env
# Uncomment DATABASE_URL=postgresql://olist:olist_pass@localhost:5432/olist_analytics in .env
python scripts/run_all.py && pytest -v
```

For Excel Pivot/Slicer refresh and Tableau Public publishing instructions, see [docs/EXCEL_POWER_QUERY_SETUP.md](docs/EXCEL_POWER_QUERY_SETUP.md) and [docs/TABLEAU_PUBLIC_GUIDE.md](docs/TABLEAU_PUBLIC_GUIDE.md).
