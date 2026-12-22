-- 04_analytics_views.sql
-- Modular analytical views & KPI marts using CTEs and window functions.
-- Surfaces 12+ logistics KPIs, SLA breach cohorts, seller risk rankings,
-- and regional at-risk revenue decomposition.

-- 1. Master Order-Level SLA & Financial Mart (1 row per order_id)
CREATE OR REPLACE VIEW analytics.v_order_sla_master AS
WITH seller_order_gmv AS (
    SELECT
        oi.order_id,
        oi.seller_id,
        SUM(oi.item_price)    AS seller_item_gmv,
        SUM(oi.freight_value) AS seller_freight,
        COUNT(*)              AS seller_item_count
    FROM core.fact_order_items oi
    GROUP BY oi.order_id, oi.seller_id
),
primary_seller AS (
    SELECT
        sog.order_id,
        sog.seller_id AS primary_seller_id,
        ROW_NUMBER() OVER (
            PARTITION BY sog.order_id
            ORDER BY sog.seller_item_gmv DESC, sog.seller_item_count DESC, sog.seller_id ASC
        ) AS rn
    FROM seller_order_gmv sog
),
product_order_gmv AS (
    SELECT
        oi.order_id,
        cat.category_name_en,
        SUM(oi.item_price) AS cat_gmv,
        ROW_NUMBER() OVER (
            PARTITION BY oi.order_id
            ORDER BY SUM(oi.item_price) DESC, cat.category_name_en ASC
        ) AS rn
    FROM core.fact_order_items oi
    JOIN core.dim_products p ON oi.product_id = p.product_id
    JOIN core.dim_product_category cat ON p.category_name_pt = cat.category_name_pt
    GROUP BY oi.order_id, cat.category_name_en
),
order_items_agg AS (
    SELECT
        oi.order_id,
        COUNT(*)                        AS item_count,
        COUNT(DISTINCT oi.seller_id)    AS distinct_sellers,
        SUM(oi.item_price)              AS order_gmv,
        SUM(oi.freight_value)           AS order_freight,
        SUM(oi.item_price + oi.freight_value) AS order_gross_item_value,
        MAX(oi.shipping_limit_ts)       AS max_shipping_limit_ts
    FROM core.fact_order_items oi
    GROUP BY oi.order_id
)
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    cr.macro_region                                           AS customer_region,
    ps.primary_seller_id,
    s.seller_city,
    s.seller_state,
    sr.macro_region                                           AS seller_region,
    (c.customer_state <> s.seller_state)                      AS is_interstate,
    (cr.macro_region <> sr.macro_region)                      AS is_cross_region,
    COALESCE(pog.category_name_en, 'unknown')                 AS primary_category_en,
    o.order_status,
    o.delivery_timestamp_status,
    o.is_sla_eval_eligible,
    o.order_purchase_ts,
    DATE_TRUNC('month', o.order_purchase_ts)::DATE            AS purchase_month,
    o.order_approved_ts,
    o.order_delivered_carrier_ts,
    o.order_delivered_customer_ts,
    o.order_estimated_delivery_ts,
    COALESCE(oia.item_count, 0)                               AS item_count,
    COALESCE(oia.distinct_sellers, 0)                         AS distinct_sellers,
    COALESCE(oia.order_gmv, 0)::NUMERIC(12, 2)                AS order_gmv,
    COALESCE(oia.order_freight, 0)::NUMERIC(12, 2)            AS order_freight,
    COALESCE(pay.total_payment_value, oia.order_gross_item_value, 0)::NUMERIC(12, 2) AS order_revenue_brl,
    COALESCE(pay.payment_row_count, 0)                        AS payment_row_count,
    COALESCE(pay.has_split_payment, FALSE)                    AS has_split_payment,
    COALESCE(pay.primary_payment_type, 'unknown')             AS primary_payment_type,
    -- Lead times (in days)
    CASE WHEN o.order_approved_ts IS NOT NULL
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_approved_ts - o.order_purchase_ts)) / 86400.0)::NUMERIC, 3)
    END AS approval_hours_days,
    CASE WHEN o.order_delivered_carrier_ts IS NOT NULL AND o.order_approved_ts IS NOT NULL
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_delivered_carrier_ts - o.order_approved_ts)) / 86400.0)::NUMERIC, 3)
    END AS seller_handling_days,
    CASE WHEN o.order_delivered_customer_ts IS NOT NULL AND o.order_delivered_carrier_ts IS NOT NULL
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_ts - o.order_delivered_carrier_ts)) / 86400.0)::NUMERIC, 3)
    END AS carrier_transit_days,
    CASE WHEN o.is_sla_eval_eligible
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_ts - o.order_purchase_ts)) / 86400.0)::NUMERIC, 3)
    END AS total_delivery_days,
    CASE WHEN o.is_sla_eval_eligible
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_estimated_delivery_ts - o.order_purchase_ts)) / 86400.0)::NUMERIC, 3)
    END AS promised_sla_days,
    -- SLA Delay: calendar days & continuous days past estimated delivery timestamp
    CASE WHEN o.is_sla_eval_eligible
         THEN (o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE)
    END AS sla_delay_calendar_days,
    CASE WHEN o.is_sla_eval_eligible
         THEN ROUND((EXTRACT(EPOCH FROM (o.order_delivered_customer_ts - o.order_estimated_delivery_ts)) / 86400.0)::NUMERIC, 3)
    END AS sla_delay_days,
    CASE WHEN o.is_sla_eval_eligible AND o.order_delivered_carrier_ts IS NOT NULL AND oia.max_shipping_limit_ts IS NOT NULL
         THEN (o.order_delivered_carrier_ts > oia.max_shipping_limit_ts)
    END AS is_seller_dispatch_late,
    -- SLA Breach Classification (using calendar date SLA breach > 3 days)
    CASE
        WHEN NOT o.is_sla_eval_eligible THEN 'Not Evaluated'
        WHEN (o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE) <= -4 THEN 'Early (>3d)'
        WHEN (o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE) <= 0  THEN 'On-Time (0-3d early)'
        WHEN (o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE) <= 3  THEN 'Minor Breach (1-3d late)'
        ELSE 'Severe Breach (>3d late)'
    END AS sla_bucket,
    CASE
        WHEN o.is_sla_eval_eligible
        THEN ((o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE) > 0)
        ELSE NULL
    END AS is_sla_breach_any,
    CASE
        WHEN o.is_sla_eval_eligible
        THEN ((o.order_delivered_customer_ts::DATE - o.order_estimated_delivery_ts::DATE) > 3)
        ELSE NULL
    END AS is_severe_sla_breach,
    rev.review_score,
    CASE WHEN rev.review_score IS NOT NULL THEN (rev.review_score = 5) ELSE NULL END AS is_five_star,
    CASE WHEN rev.review_score IS NOT NULL THEN (rev.review_score = 1) ELSE NULL END AS is_one_star,
    COALESCE(rev.raw_review_count, 0) AS raw_review_count
FROM core.fact_orders o
JOIN core.dim_customers c          ON o.customer_id = c.customer_id
JOIN core.dim_region_mapping cr    ON c.customer_state = cr.state_code
LEFT JOIN order_items_agg oia      ON o.order_id = oia.order_id
LEFT JOIN primary_seller ps        ON o.order_id = ps.order_id AND ps.rn = 1
LEFT JOIN core.dim_sellers s       ON ps.primary_seller_id = s.seller_id
LEFT JOIN core.dim_region_mapping sr ON s.seller_state = sr.state_code
LEFT JOIN product_order_gmv pog    ON o.order_id = pog.order_id AND pog.rn = 1
LEFT JOIN core.fact_order_payments_agg pay ON o.order_id = pay.order_id
LEFT JOIN core.fact_order_reviews rev      ON o.order_id = rev.order_id;

-- 2. Hypothesis Testing Analytical Sample View
--    Delivered orders with valid delivery timestamp and canonical review score
CREATE OR REPLACE VIEW analytics.v_hypothesis_test_sample AS
SELECT
    order_id,
    purchase_month,
    customer_state,
    customer_region,
    seller_state,
    seller_region,
    is_cross_region,
    primary_category_en,
    order_gmv,
    order_freight,
    order_revenue_brl,
    total_delivery_days,
    promised_sla_days,
    sla_delay_calendar_days,
    sla_delay_days,
    sla_bucket,
    is_sla_breach_any,
    is_severe_sla_breach,
    is_seller_dispatch_late,
    review_score,
    is_five_star,
    is_one_star
FROM analytics.v_order_sla_master
WHERE is_sla_eval_eligible = TRUE
  AND review_score IS NOT NULL;

-- 3. Executive Logistics KPI Summary View (12+ KPIs)
CREATE OR REPLACE VIEW analytics.v_logistics_kpis_summary AS
WITH base AS (
    SELECT * FROM analytics.v_order_sla_master
),
eligible AS (
    SELECT * FROM base WHERE is_sla_eval_eligible = TRUE
),
reviewed AS (
    SELECT * FROM eligible WHERE review_score IS NOT NULL
)
SELECT
    (SELECT COUNT(*) FROM base)                                                           AS total_orders,
    (SELECT COUNT(*) FROM eligible)                                                       AS sla_evaluated_orders,
    (SELECT COUNT(*) FROM reviewed)                                                       AS reviewed_evaluated_orders,
    ROUND((SELECT SUM(order_revenue_brl) FROM base)::NUMERIC, 2)                          AS total_marketplace_revenue_brl,
    ROUND((SELECT SUM(order_revenue_brl) FROM eligible)::NUMERIC, 2)                      AS evaluated_delivered_revenue_brl,
    -- KPI 1: On-Time Delivery Rate (%)
    ROUND((100.0 * COUNT(*) FILTER (WHERE NOT is_sla_breach_any) / COUNT(*))::NUMERIC, 2) AS on_time_delivery_rate_pct,
    -- KPI 2: Overall SLA Breach Rate (>0d late %)
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_sla_breach_any) / COUNT(*))::NUMERIC, 2)     AS overall_sla_breach_rate_pct,
    -- KPI 3: Severe SLA Breach Rate (>3d late %)
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_severe_sla_breach) / COUNT(*))::NUMERIC, 2)  AS severe_sla_breach_rate_pct,
    -- KPI 4: Mean Actual Delivery Lead Time (days)
    ROUND(AVG(total_delivery_days)::NUMERIC, 2)                                           AS mean_delivery_days,
    -- KPI 5: Median Actual Delivery Lead Time (days)
    ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_delivery_days))::NUMERIC, 2) AS median_delivery_days,
    -- KPI 6: P90 Delivery Lead Time (days)
    ROUND((PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY total_delivery_days))::NUMERIC, 2) AS p90_delivery_days,
    -- KPI 7: Mean Seller Handling Time (approved -> carrier, days)
    ROUND(AVG(seller_handling_days)::NUMERIC, 2)                                          AS mean_seller_handling_days,
    -- KPI 8: Mean Carrier Transit Time (carrier -> customer, days)
    ROUND(AVG(carrier_transit_days)::NUMERIC, 2)                                          AS mean_carrier_transit_days,
    -- KPI 9: Seller Dispatch Late Rate (% exceeding shipping_limit_date)
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_seller_dispatch_late) / NULLIF(COUNT(*) FILTER (WHERE is_seller_dispatch_late IS NOT NULL), 0))::NUMERIC, 2) AS seller_dispatch_late_rate_pct,
    -- KPI 10: Cross-Region Order Share (%)
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_cross_region) / COUNT(*))::NUMERIC, 2)       AS cross_region_share_pct,
    -- KPI 11: Freight-to-GMV Ratio (%)
    ROUND((100.0 * SUM(order_freight) / NULLIF(SUM(order_gmv), 0))::NUMERIC, 2)           AS freight_to_gmv_pct,
    -- KPI 12: Overall 5-Star Share & Mean Review Score
    ROUND((SELECT 100.0 * COUNT(*) FILTER (WHERE is_five_star) / COUNT(*) FROM reviewed)::NUMERIC, 2) AS overall_five_star_share_pct,
    ROUND((SELECT AVG(review_score) FROM reviewed)::NUMERIC, 3)                           AS overall_mean_review_score,
    -- KPI 13: Severe Breach (>3d) Direct At-Risk Revenue (R$)
    ROUND(SUM(order_revenue_brl) FILTER (WHERE is_severe_sla_breach)::NUMERIC, 2)         AS severe_breach_at_risk_revenue_brl,
    -- KPI 14: Any Late Delivery (>0d) Total Exposed Revenue (R$)
    ROUND(SUM(order_revenue_brl) FILTER (WHERE is_sla_breach_any)::NUMERIC, 2)            AS any_late_exposed_revenue_brl,
    -- KPI 15: Unfulfilled / Canceled & Missing Timestamp Leakage (R$)
    ROUND((SELECT SUM(order_revenue_brl) FROM base WHERE NOT is_sla_eval_eligible)::NUMERIC, 2) AS non_delivered_revenue_brl
FROM eligible;

-- 4. Regional & State SLA Revenue Leakage View
CREATE OR REPLACE VIEW analytics.v_regional_sla_revenue_leakage AS
WITH state_agg AS (
    SELECT
        customer_region,
        customer_state,
        COUNT(*)                                                                  AS evaluated_orders,
        ROUND(SUM(order_revenue_brl)::NUMERIC, 2)                                 AS total_revenue_brl,
        ROUND(SUM(order_gmv)::NUMERIC, 2)                                         AS total_gmv_brl,
        ROUND(SUM(order_freight)::NUMERIC, 2)                                     AS total_freight_brl,
        COUNT(*) FILTER (WHERE is_sla_breach_any)                                 AS late_orders_any,
        COUNT(*) FILTER (WHERE is_severe_sla_breach)                              AS severe_breach_orders,
        ROUND(SUM(order_revenue_brl) FILTER (WHERE is_sla_breach_any)::NUMERIC, 2)    AS late_any_revenue_brl,
        ROUND(COALESCE(SUM(order_revenue_brl) FILTER (WHERE is_severe_sla_breach), 0)::NUMERIC, 2) AS severe_breach_revenue_brl,
        ROUND(AVG(total_delivery_days)::NUMERIC, 2)                               AS avg_delivery_days,
        ROUND(AVG(carrier_transit_days)::NUMERIC, 2)                              AS avg_carrier_transit_days,
        ROUND(AVG(sla_delay_calendar_days)::NUMERIC, 2)                           AS avg_sla_buffer_days,
        ROUND((100.0 * COUNT(*) FILTER (WHERE NOT is_sla_breach_any) / COUNT(*))::NUMERIC, 2) AS on_time_rate_pct,
        ROUND((100.0 * COUNT(*) FILTER (WHERE is_severe_sla_breach) / COUNT(*))::NUMERIC, 2)  AS severe_breach_rate_pct,
        ROUND((100.0 * COUNT(*) FILTER (WHERE is_cross_region) / COUNT(*))::NUMERIC, 2)       AS cross_region_pct,
        ROUND((100.0 * SUM(order_freight) / NULLIF(SUM(order_gmv), 0))::NUMERIC, 2)           AS freight_to_gmv_pct,
        ROUND((100.0 * COUNT(*) FILTER (WHERE review_score = 5) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL), 0))::NUMERIC, 2) AS five_star_share_pct,
        ROUND((100.0 * COUNT(*) FILTER (WHERE review_score = 5 AND NOT is_severe_sla_breach) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL AND NOT is_severe_sla_breach), 0))::NUMERIC, 2) AS five_star_non_breach_pct,
        ROUND((100.0 * COUNT(*) FILTER (WHERE review_score = 5 AND is_severe_sla_breach) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL AND is_severe_sla_breach), 0))::NUMERIC, 2) AS five_star_severe_breach_pct,
        ROUND(AVG(review_score) FILTER (WHERE review_score IS NOT NULL)::NUMERIC, 3) AS avg_review_score
    FROM analytics.v_order_sla_master
    WHERE is_sla_eval_eligible = TRUE
    GROUP BY customer_region, customer_state
)
SELECT
    *,
    ROUND((100.0 * severe_breach_revenue_brl / NULLIF(SUM(severe_breach_revenue_brl) OVER (), 0))::NUMERIC, 2) AS share_of_national_at_risk_rev_pct,
    RANK() OVER (ORDER BY severe_breach_revenue_brl DESC) AS at_risk_revenue_rank,
    RANK() OVER (ORDER BY severe_breach_rate_pct DESC)    AS breach_rate_rank
FROM state_agg
ORDER BY severe_breach_revenue_brl DESC;

-- 5. Seller SLA Risk & Concentration View (Window Functions)
CREATE OR REPLACE VIEW analytics.v_seller_sla_risk AS
WITH seller_orders AS (
    SELECT
        primary_seller_id AS seller_id,
        seller_state,
        seller_region,
        COUNT(*)                                                    AS evaluated_orders,
        SUM(order_revenue_brl)                                      AS total_revenue_brl,
        COUNT(*) FILTER (WHERE is_severe_sla_breach)                AS severe_breach_orders,
        COUNT(*) FILTER (WHERE is_sla_breach_any)                   AS any_late_orders,
        COUNT(*) FILTER (WHERE is_seller_dispatch_late)             AS late_dispatch_orders,
        COALESCE(SUM(order_revenue_brl) FILTER (WHERE is_severe_sla_breach), 0) AS at_risk_revenue_brl,
        AVG(seller_handling_days)                                   AS avg_handling_days,
        AVG(total_delivery_days)                                    AS avg_delivery_days,
        AVG(review_score) FILTER (WHERE review_score IS NOT NULL)   AS avg_review_score,
        100.0 * COUNT(*) FILTER (WHERE review_score = 5) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL), 0) AS five_star_share_pct
    FROM analytics.v_order_sla_master
    WHERE is_sla_eval_eligible = TRUE
      AND primary_seller_id IS NOT NULL
    GROUP BY primary_seller_id, seller_state, seller_region
)
SELECT
    seller_id,
    seller_state,
    seller_region,
    evaluated_orders,
    ROUND(total_revenue_brl::NUMERIC, 2)            AS total_revenue_brl,
    severe_breach_orders,
    any_late_orders,
    late_dispatch_orders,
    ROUND((100.0 * severe_breach_orders / evaluated_orders)::NUMERIC, 2) AS severe_breach_rate_pct,
    ROUND((100.0 * late_dispatch_orders / evaluated_orders)::NUMERIC, 2) AS late_dispatch_rate_pct,
    ROUND(at_risk_revenue_brl::NUMERIC, 2)          AS at_risk_revenue_brl,
    ROUND(avg_handling_days::NUMERIC, 2)            AS avg_handling_days,
    ROUND(avg_delivery_days::NUMERIC, 2)            AS avg_delivery_days,
    ROUND(avg_review_score::NUMERIC, 3)             AS avg_review_score,
    ROUND(five_star_share_pct::NUMERIC, 2)          AS five_star_share_pct,
    ROUND((100.0 * SUM(at_risk_revenue_brl) OVER (ORDER BY at_risk_revenue_brl DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
          / NULLIF(SUM(at_risk_revenue_brl) OVER (), 0))::NUMERIC, 2) AS cumulative_at_risk_rev_pct,
    DENSE_RANK() OVER (ORDER BY at_risk_revenue_brl DESC) AS risk_rank
FROM seller_orders
WHERE evaluated_orders >= 10
ORDER BY at_risk_revenue_brl DESC;

-- 6. Monthly SLA & Revenue Leakage Trend View
CREATE OR REPLACE VIEW analytics.v_monthly_sla_trends AS
SELECT
    purchase_month,
    COUNT(*)                                                                  AS evaluated_orders,
    ROUND(SUM(order_revenue_brl)::NUMERIC, 2)                                 AS total_revenue_brl,
    ROUND(COALESCE(SUM(order_revenue_brl) FILTER (WHERE is_severe_sla_breach), 0)::NUMERIC, 2) AS severe_breach_revenue_brl,
    ROUND((100.0 * COUNT(*) FILTER (WHERE NOT is_sla_breach_any) / COUNT(*))::NUMERIC, 2) AS on_time_rate_pct,
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_severe_sla_breach) / COUNT(*))::NUMERIC, 2)  AS severe_breach_rate_pct,
    ROUND(AVG(total_delivery_days)::NUMERIC, 2)                               AS avg_delivery_days,
    ROUND((100.0 * COUNT(*) FILTER (WHERE review_score = 5) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL), 0))::NUMERIC, 2) AS five_star_share_pct,
    ROUND(AVG(review_score) FILTER (WHERE review_score IS NOT NULL)::NUMERIC, 3) AS avg_review_score
FROM analytics.v_order_sla_master
WHERE is_sla_eval_eligible = TRUE
GROUP BY purchase_month
ORDER BY purchase_month;

-- 7. Product Category SLA Exposure View
CREATE OR REPLACE VIEW analytics.v_category_sla_kpis AS
SELECT
    primary_category_en,
    COUNT(*)                                                                  AS evaluated_orders,
    ROUND(SUM(order_revenue_brl)::NUMERIC, 2)                                 AS total_revenue_brl,
    ROUND(COALESCE(SUM(order_revenue_brl) FILTER (WHERE is_severe_sla_breach), 0)::NUMERIC, 2) AS severe_breach_revenue_brl,
    ROUND((100.0 * COUNT(*) FILTER (WHERE is_severe_sla_breach) / COUNT(*))::NUMERIC, 2)  AS severe_breach_rate_pct,
    ROUND(AVG(total_delivery_days)::NUMERIC, 2)                               AS avg_delivery_days,
    ROUND((100.0 * SUM(order_freight) / NULLIF(SUM(order_gmv), 0))::NUMERIC, 2) AS freight_to_gmv_pct,
    ROUND((100.0 * COUNT(*) FILTER (WHERE review_score = 5) / NULLIF(COUNT(*) FILTER (WHERE review_score IS NOT NULL), 0))::NUMERIC, 2) AS five_star_share_pct,
    ROUND(AVG(review_score) FILTER (WHERE review_score IS NOT NULL)::NUMERIC, 3) AS avg_review_score
FROM analytics.v_order_sla_master
WHERE is_sla_eval_eligible = TRUE
GROUP BY primary_category_en
ORDER BY severe_breach_revenue_brl DESC;
