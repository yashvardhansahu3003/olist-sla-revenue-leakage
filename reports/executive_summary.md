# Executive Summary: Olist Marketplace SLA & Revenue Leakage Analytics

## 1. Scope & Data Engineering Reconciliation
- **Source Dataset**: 9 relational Brazilian e-commerce tables (`99,441` orders, `112,650` order items, `103,886` payment rows, `99,224` reviews, `1,000,163` geolocation points, `32,951` products, `3,095` sellers, `71` category translations).
- **PostgreSQL 16 Normalization**: Transformed into a 3NF `core` schema and analytical `analytics` views using modular CTEs and window functions (`ROW_NUMBER()`, `DENSE_RANK()`, `PERCENTILE_CONT`, `SUM() OVER`), resolving:
  - `2,965` null customer delivery timestamps (including `8` `delivered` orders missing timestamps and `6` non-delivered orders with anomalous timestamps).
  - `2,961` split/multi-row payment orders (reconciled exactly to `R$ 16,008,872.12` with zero join fan-out).
  - `547` multi-review orders deduplicated to `98,673` unique order reviews.
  - `775` orphan orders lacking items, `1` order lacking payments, and `3` unmapped product category keys (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`, `unknown`).

## 2. Statistical Hypothesis Testing (SciPy, n = 95,824 Reviewed Delivered Orders)
- **Cohorts**: `91,295` orders delivered `<= 3` calendar days past estimated SLA vs `4,529` orders breaching SLA by `> 3` days.
- **5-Star Review Share Drop**:
  - `<= 3 days` cohort: **61.68%** 5-star share (95% CI: `[61.36%, 61.99%]`)
  - `> 3 days` severe breach cohort: **9.74%** 5-star share (95% CI: `[8.91%, 10.64%]`)
  - **Absolute Drop**: **-51.94 percentage points** (95% CI: `[51.02, 52.86] pp`)
  - **Relative Drop**: **-84.21%** reduction in 5-star review share
  - **1-Star Surge**: Jumps from **6.90%** (`<= 3d`) to **65.58%** (`> 3d`), a **+58.68 pp** surge.
  - *(Sensitivity check vs strictly on-time `<= 0d`: 62.27% vs 9.74%, -52.53 pp / -84.36% relative drop).*
- **Mann-Whitney U Test**: `U = 360,468,783.5`, **`p < 0.0001`** (`p < 0.01`, exact underflow `0.00e+00`), rank-biserial correlation **`r = 0.7436`** (large effect).
- **Pearson Chi-Square Test (2x2)**: **`χ² = 4,819.97`**, `dof = 1`, **`p < 0.0001`** (`p < 0.01`), Cramér's `V = 0.2243`, Odds Ratio = `14.92x` higher odds of 5-star review when SLA is not severely breached.

## 3. Regional Revenue Leakage & Seller Risk Concentration
- **National SLA KPIs (`96,470` SLA-evaluated delivered orders, `R$ 15,421,226.31` delivered revenue)**:
  - On-Time Delivery Rate: **93.23%** | Severe Breach Rate (`>3d`): **4.83%**
  - Mean / Median / P90 Delivery Lead Time: **12.56 / 10.22 / 23.10 days**
  - Mean Seller Handling: **2.80 days** | Mean Carrier Transit: **9.33 days** | Seller Dispatch Late Rate: **9.03%**
  - Cross-Region Order Share: **37.81%** | Freight-to-GMV Ratio: **16.66%**
- **At-Risk Regional Revenue**:
  - **Direct Severe Breach (`>3d`) At-Risk Revenue**: **`R$ 856,025.20`**
  - **Total Any-Late (`>0d`) Exposed Revenue**: **`R$ 1,151,009.12`**
  - **Top States**: Rio de Janeiro (`RJ`: `R$ 204,561.03`, `9.70%` breach rate, 5-star share crashes `61.45% -> 6.20%`) and São Paulo (`SP`: `R$ 202,498.17`, `2.79%` breach rate) account for **`R$ 407,059.20`** (**47.55%**) of all national severe-breach revenue.
  - **Highest Breach Intensity**: Northeast macro-region suffers a **9.94%** severe breach rate (`R$ 191,872.86` at risk — `22.41%` of national risk).
- **Seller Concentration**: Out of `1,222` active sellers (`>= 10` evaluated orders), the **Top 20 sellers (1.6%) generate 26.22% of all severe-breach revenue**.

## 4. Operational Recommendations
1. **RJ Last-Mile & Carrier SLA Re-Routing**: Renegotiate Correios/carrier SLAs and regional hub buffers into Rio de Janeiro (`RJ`), which combines high GMV with a `9.70%` severe breach rate (`3.5x` SP's rate).
2. **Top-20 Seller Dispatch Enforcement**: Enforce automated `shipping_limit_date` penalties and 48-hour dispatch nudges on the Top 20 high-exposure sellers (`26.22%` of at-risk revenue).
3. **Dynamic Estimated Delivery Padding for Northeast Routes**: Calibrate promised delivery buffers for cross-region Northeast lanes (`9.94%` breach rate) to align customer expectations and prevent the `51.94 pp` 5-star satisfaction cliff.
