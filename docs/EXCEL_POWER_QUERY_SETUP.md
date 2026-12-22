# Excel KPI Workbook, Power Query & Slicers Setup Guide

## 1. Included Excel Deliverables

- **Pre-Built Workbook**: [`excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx`](../excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx)
  - `Executive_KPI_Dashboard`: Formula-driven KPI cards (`SUM`, `AVERAGE`, cross-sheet `Hypothesis_Tests` links) and 3 native Excel charts.
  - `Regional_SLA_Matrix`: `tbl_MacroRegions` and `tbl_StateKPIs` Excel Tables with conditional color scales.
  - `Seller_Risk_Pareto`: `tbl_SellerRisk` Excel Table (top 250 high-risk sellers).
  - `Category_SLA_Exposure`: `tbl_CategoryKPIs` Excel Table.
  - `Monthly_Trends`: `tbl_MonthlyTrends` Excel Table.
  - `Hypothesis_Tests`: `tbl_DoseResponse` and `tbl_HypothesisTests` Excel Tables.
  - `Data_Dictionary_DQ`: `tbl_DQAnomalies` and `tbl_KPIDictionary`.
- **Power Query M Scripts** (`excel/power_query/`):
  - `pq_fact_order_sla.pq`: Order-level SLA & revenue model (`analytics.v_order_sla_master`).
  - `pq_regional_revenue_leakage.pq`: 27-state SLA & 5-star drop model (`analytics.v_regional_sla_revenue_leakage`).
  - `pq_seller_sla_risk.pq`: Seller SLA risk & intervention tiers (`analytics.v_seller_sla_risk`).

## 2. Connecting Power Query to Live PostgreSQL in Microsoft Excel

1. Start PostgreSQL via Docker (`docker compose up -d`) or local PostgreSQL and run `make etl`.
2. Open `excel/Olist_SLA_Revenue_Leakage_KPIs.xlsx` in Microsoft Excel (Desktop).
3. Go to **Data -> Get Data -> From Other Sources -> Blank Query -> Advanced Editor**.
4. Paste the contents of `excel/power_query/pq_fact_order_sla.pq` (update `PgHost` / `PgDatabase` if non-default), click **Done**, and choose **Close & Load To -> Only Create Connection -> Add this data to the Data Model**.
   - *Offline alternative*: If connecting without PostgreSQL, use **Data -> From Text/CSV** and point to `data/exports/fact_orders_sla.csv`.

## 3. Adding Interactive Pivot Tables & Slicers

1. Select any cell inside `tbl_StateKPIs`, `tbl_SellerRisk`, or the Power Query Data Model table.
2. Click **Insert -> PivotTable -> From Table/Range** (place on a new `Interactive_Pivot_View` sheet).
3. Configure PivotTable:
   - **Rows**: `customer_region`, `customer_state`
   - **Values**: `Sum of severe_breach_revenue_brl`, `Sum of total_revenue_brl`, `Average of severe_breach_rate_pct`
4. With the PivotTable selected, click **PivotTable Analyze -> Insert Slicer**:
   - Select `customer_region`, `sla_bucket` (or `primary_category_en`, `purchase_month` from `fact_orders_sla`), and `sla_intervention_tier`.
5. Right-click each Slicer -> **Report Connections** -> link to all PivotTables and PivotCharts for synchronized executive filtering.
