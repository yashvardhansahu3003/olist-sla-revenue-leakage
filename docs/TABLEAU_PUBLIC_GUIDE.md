# Tableau Public Executive Dashboard Guide

## 1. Included Tableau Deliverables

- **Packaged Workbook**: [`tableau/Olist_SLA_Revenue_Leakage.twbx`](../tableau/Olist_SLA_Revenue_Leakage.twbx) (bundles the `.twb` XML and all clean CSV extracts in `Data/tableau_data/`).
- **Standalone Workbook**: [`tableau/Olist_SLA_Revenue_Leakage.twb`](../tableau/Olist_SLA_Revenue_Leakage.twb) (references `tableau/data/*.csv`).
- **Pre-Aggregated & Order-Level Extracts** (`tableau/data/`):
  - `agg_state_kpis.csv`, `agg_macro_region_kpis.csv`, `agg_seller_risk.csv`, `agg_monthly_trends.csv`, `agg_category_kpis.csv`, `hypothesis_dose_response.csv`, `fact_orders_sla.csv`.

## 2. Opening & Publishing to Tableau Public

1. Open **Tableau Public Desktop** (free) or **Tableau Desktop**.
2. Open `tableau/Olist_SLA_Revenue_Leakage.twbx`.
3. Inspect the 4 pre-wired worksheets and the Executive Dashboard (`Olist SLA & Revenue Leakage Executive Dashboard`):
   - **Regional At-Risk Revenue**: 27-state `severe_breach_revenue_brl` colored by `customer_region`.
   - **SLA Breach vs 5-Star Cliff**: Dose-response bars across `delay_bucket` (`Early`, `On-Time`, `Minor Breach`, `Severe 4-7d`, `Severe 8-14d`, `Extreme 15+d`).
   - **Monthly SLA Breach Trend**: Dual-metric timeline of `severe_breach_rate_pct` and `severe_breach_revenue_brl`.
   - **Seller Risk Pareto**: High-exposure sellers ranked by `at_risk_revenue_brl`.
4. *(Optional Enhancement)* Set `customer_state` Geographic Role -> **State/Province** (Country: **Brazil**) to render a filled choropleth map alongside the bar ranking, and enable **Use as Filter** on the Regional sheet.
5. Click **File -> Save to Tableau Public As...** to publish your interactive dashboard online.
