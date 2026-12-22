# Data Dictionary & PostgreSQL Normalization Architecture

## 1. Entity-Relationship Model

```mermaid
erDiagram
    dim_region_mapping ||--o{ dim_customers : "customer_state"
    dim_region_mapping ||--o{ dim_sellers : "seller_state"
    dim_region_mapping ||--o{ dim_geolocation : "canonical_state"
    dim_product_category ||--o{ dim_products : "category_name_pt"
    dim_customers ||--o{ fact_orders : "customer_id"
    fact_orders ||--|{ fact_order_items : "order_id"
    fact_orders ||--o| fact_order_payments_agg : "order_id (1:1 dedup)"
    fact_orders ||--o{ fact_order_payments_raw : "order_id (1:N)"
    fact_orders ||--o| fact_order_reviews : "order_id (1:1 dedup)"
    dim_products ||--o{ fact_order_items : "product_id"
    dim_sellers ||--o{ fact_order_items : "seller_id"
```

## 2. Anomaly Resolution Rules (`audit.dq_anomaly_log`)

| Anomaly Code | Affected Rows | Root Cause in Raw Olist CSVs | Production SQL Resolution |
| --- | ---: | --- | --- |
| `NULL_DELIVERY_TS_ALL` | 2,965 | Canceled, unavailable, shipped, or missing delivery timestamps | Classified via `delivery_timestamp_status` |
| `NULL_DELIVERY_TS_DELIVERED` | 8 | Orders marked `delivered` with NULL `order_delivered_customer_date` | Flagged `delivered_missing_timestamp`; `is_sla_eval_eligible = FALSE` |
| `NON_DELIVERED_WITH_DELIVERY_TS` | 6 | Non-delivered orders containing a customer delivery timestamp | Flagged `non_delivered_with_timestamp`; excluded from SLA eval |
| `ORPHAN_ORDERS_NO_ITEMS` | 775 | Orders in `orders` absent from `order_items` | Retained in `core.fact_orders` with `has_items_flag = FALSE` |
| `ORPHAN_ORDERS_NO_PAYMENTS` | 1 | Order `bfbd0f9b...` absent from `order_payments` | Left-joined safely; fallback to `order_gmv + order_freight` |
| `ORPHAN_ORDERS_NO_REVIEWS` | 768 | Orders without a matching survey row | Flagged `has_review_flag = FALSE`; excluded from review tests |
| `ORPHAN_PRODUCT_CATEGORIES` | 3 | `pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`, and NULL (`610` products) missing from translation table | Mapped via fallback dictionary in `core.dim_product_category` |
| `MULTI_ROW_SPLIT_PAYMENTS` | 2,961 | Orders with 2+ `payment_sequential` rows (`103,886` rows for `99,440` orders) | Rolled up via CTE + `ROW_NUMBER()` window rank into `core.fact_order_payments_agg` |
| `MULTI_REVIEW_ORDERS` | 547 | Orders receiving multiple reviews (`99,224` rows for `98,673` orders) | Deduplicated to latest canonical review via `ROW_NUMBER() OVER (PARTITION BY order_id ...)` |
| `UNMATCHED_CUSTOMER_GEO_ZIPS` | 158 | Customer zip prefixes absent from `olist_geolocation_dataset` | Retained state/city; flagged `geo_matched_flag = FALSE` |

## 3. Core Logistics & Revenue KPIs (`analytics.v_logistics_kpis_summary`)

1. **On-Time Delivery Rate (%)**: Share of SLA-evaluated delivered orders arriving on or before `order_estimated_delivery_ts::DATE`.
2. **Overall SLA Breach Rate (%)**: Share arriving `> 0` calendar days past promised date.
3. **Severe SLA Breach Rate (>3d, %)**: Share arriving `> 3` calendar days past promised date.
4. **Mean / Median / P90 Delivery Lead Time (Days)**: Purchase-to-customer delivery duration.
5. **Mean Seller Handling Time (Days)**: Approval-to-carrier handoff duration.
6. **Mean Carrier Transit Time (Days)**: Carrier handoff-to-customer delivery duration.
7. **Seller Dispatch Late Rate (%)**: Orders handed to carrier after `shipping_limit_date`.
8. **Cross-Region Order Share (%)**: Orders where `customer_region <> seller_region`.
9. **Freight-to-GMV Ratio (%)**: `SUM(order_freight) / SUM(order_gmv)`.
10. **5-Star Review Share (%) & Mean Review Score**: Customer satisfaction across SLA cohorts.
11. **Severe Breach (>3d) Direct At-Risk Revenue (`R$`)**: Total payment/order revenue on orders breaching SLA by `> 3` days.
12. **Any-Late (>0d) Exposed Revenue (`R$`)**: Total revenue on all late deliveries.
