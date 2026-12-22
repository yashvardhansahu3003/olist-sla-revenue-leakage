-- 03_etl_transform.sql
-- Modular SQL CTEs & window functions transforming raw Olist tables into
-- normalized 3NF core tables while resolving null delivery timestamps,
-- orphan keys, and duplicate/split payment & review rows.

BEGIN;

TRUNCATE TABLE
    audit.dq_anomaly_log,
    core.fact_order_reviews,
    core.fact_order_payments_agg,
    core.fact_order_payments_raw,
    core.fact_order_items,
    core.fact_orders,
    core.dim_products,
    core.dim_sellers,
    core.dim_customers,
    core.dim_product_category,
    core.dim_geolocation,
    core.dim_region_mapping
RESTART IDENTITY CASCADE;

-- 1. Brazilian IBGE Macro-Regions
INSERT INTO core.dim_region_mapping (state_code, state_name, macro_region) VALUES
    ('SP', 'Sao Paulo', 'Southeast'),
    ('RJ', 'Rio de Janeiro', 'Southeast'),
    ('MG', 'Minas Gerais', 'Southeast'),
    ('ES', 'Espirito Santo', 'Southeast'),
    ('PR', 'Parana', 'South'),
    ('SC', 'Santa Catarina', 'South'),
    ('RS', 'Rio Grande do Sul', 'South'),
    ('BA', 'Bahia', 'Northeast'),
    ('PE', 'Pernambuco', 'Northeast'),
    ('CE', 'Ceara', 'Northeast'),
    ('MA', 'Maranhao', 'Northeast'),
    ('PB', 'Paraiba', 'Northeast'),
    ('RN', 'Rio Grande do Norte', 'Northeast'),
    ('AL', 'Alagoas', 'Northeast'),
    ('SE', 'Sergipe', 'Northeast'),
    ('PI', 'Piaui', 'Northeast'),
    ('DF', 'Distrito Federal', 'Center-West'),
    ('GO', 'Goias', 'Center-West'),
    ('MT', 'Mato Grosso', 'Center-West'),
    ('MS', 'Mato Grosso do Sul', 'Center-West'),
    ('PA', 'Para', 'North'),
    ('AM', 'Amazonas', 'North'),
    ('RO', 'Rondonia', 'North'),
    ('TO', 'Tocantins', 'North'),
    ('AC', 'Acre', 'North'),
    ('AP', 'Amapa', 'North'),
    ('RR', 'Roraima', 'North');

-- 2. Deduplicated Geolocation Centroids (1,000,163 raw rows -> unique zips)
WITH zip_city_counts AS (
    SELECT
        LPAD(TRIM(geolocation_zip_code_prefix), 5, '0') AS zip_code_prefix,
        LOWER(TRIM(geolocation_city))                   AS city_clean,
        UPPER(TRIM(geolocation_state))                  AS state_clean,
        COUNT(*)                                        AS city_state_freq
    FROM raw.olist_geolocation_dataset
    WHERE geolocation_zip_code_prefix IS NOT NULL
    GROUP BY 1, 2, 3
),
zip_canonical_city AS (
    SELECT
        zip_code_prefix,
        city_clean  AS canonical_city,
        state_clean AS canonical_state,
        ROW_NUMBER() OVER (
            PARTITION BY zip_code_prefix
            ORDER BY city_state_freq DESC, city_clean ASC
        ) AS rn
    FROM zip_city_counts
),
zip_centroids AS (
    SELECT
        LPAD(TRIM(geolocation_zip_code_prefix), 5, '0') AS zip_code_prefix,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lat) AS centroid_lat,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lng) AS centroid_lng,
        COUNT(*) AS raw_point_count
    FROM raw.olist_geolocation_dataset
    WHERE geolocation_zip_code_prefix IS NOT NULL
    GROUP BY 1
)
INSERT INTO core.dim_geolocation (
    zip_code_prefix, centroid_lat, centroid_lng, canonical_city, canonical_state, raw_point_count
)
SELECT
    c.zip_code_prefix,
    c.centroid_lat,
    c.centroid_lng,
    cc.canonical_city,
    cc.canonical_state,
    c.raw_point_count
FROM zip_centroids c
JOIN zip_canonical_city cc
  ON c.zip_code_prefix = cc.zip_code_prefix
 AND cc.rn = 1;

-- 3. Product Category Translation (resolving orphan & NULL categories)
WITH raw_categories AS (
    SELECT DISTINCT COALESCE(NULLIF(TRIM(product_category_name), ''), 'unknown') AS cat_pt
    FROM raw.olist_products_dataset
),
known_translations AS (
    SELECT
        TRIM(product_category_name)         AS cat_pt,
        TRIM(product_category_name_english) AS cat_en
    FROM raw.product_category_name_translation
),
orphan_fallback AS (
    SELECT * FROM (VALUES
        ('pc_gamer', 'pc_gamer'),
        ('portateis_cozinha_e_preparadores_de_alimentos', 'kitchen_appliances_portable'),
        ('unknown', 'unknown')
    ) AS t(cat_pt, cat_en)
)
INSERT INTO core.dim_product_category (category_name_pt, category_name_en, is_orphan_translation)
SELECT
    COALESCE(kt.cat_pt, rc.cat_pt) AS category_name_pt,
    COALESCE(kt.cat_en, ofb.cat_en, rc.cat_pt) AS category_name_en,
    (kt.cat_pt IS NULL) AS is_orphan_translation
FROM raw_categories rc
FULL OUTER JOIN known_translations kt ON rc.cat_pt = kt.cat_pt
LEFT JOIN orphan_fallback ofb ON rc.cat_pt = ofb.cat_pt;

-- 4. Customers, Sellers, and Products Dimensions
INSERT INTO core.dim_customers (
    customer_id, customer_unique_id, zip_code_prefix, customer_city, customer_state, geo_matched_flag
)
SELECT
    c.customer_id,
    c.customer_unique_id,
    LPAD(TRIM(c.customer_zip_code_prefix), 5, '0') AS zip_code_prefix,
    LOWER(TRIM(c.customer_city))                   AS customer_city,
    UPPER(TRIM(c.customer_state))                  AS customer_state,
    (g.zip_code_prefix IS NOT NULL)                AS geo_matched_flag
FROM raw.olist_customers_dataset c
LEFT JOIN core.dim_geolocation g
  ON LPAD(TRIM(c.customer_zip_code_prefix), 5, '0') = g.zip_code_prefix;

INSERT INTO core.dim_sellers (
    seller_id, zip_code_prefix, seller_city, seller_state, geo_matched_flag
)
SELECT
    s.seller_id,
    LPAD(TRIM(s.seller_zip_code_prefix), 5, '0') AS zip_code_prefix,
    LOWER(TRIM(s.seller_city))                   AS seller_city,
    UPPER(TRIM(s.seller_state))                  AS seller_state,
    (g.zip_code_prefix IS NOT NULL)              AS geo_matched_flag
FROM raw.olist_sellers_dataset s
LEFT JOIN core.dim_geolocation g
  ON LPAD(TRIM(s.seller_zip_code_prefix), 5, '0') = g.zip_code_prefix;

INSERT INTO core.dim_products (
    product_id, category_name_pt, product_name_length, product_description_length,
    product_photos_qty, product_weight_g, product_length_cm, product_height_cm,
    product_width_cm, volume_cm3
)
SELECT
    p.product_id,
    COALESCE(NULLIF(TRIM(p.product_category_name), ''), 'unknown') AS category_name_pt,
    p.product_name_lenght::INTEGER,
    p.product_description_lenght::INTEGER,
    p.product_photos_qty::INTEGER,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm,
    ROUND((p.product_length_cm * p.product_height_cm * p.product_width_cm)::NUMERIC, 2) AS volume_cm3
FROM raw.olist_products_dataset p;

-- 5. Orders Fact (resolving null delivery timestamps & orphan link flags)
WITH item_orders AS (
    SELECT DISTINCT order_id FROM raw.olist_order_items_dataset
),
payment_orders AS (
    SELECT DISTINCT order_id FROM raw.olist_order_payments_dataset
),
review_orders AS (
    SELECT DISTINCT order_id FROM raw.olist_order_reviews_dataset
)
INSERT INTO core.fact_orders (
    order_id, customer_id, order_status, order_purchase_ts, order_approved_ts,
    order_delivered_carrier_ts, order_delivered_customer_ts, order_estimated_delivery_ts,
    delivery_timestamp_status, has_items_flag, has_payments_flag, has_review_flag,
    is_sla_eval_eligible
)
SELECT
    o.order_id,
    o.customer_id,
    LOWER(TRIM(o.order_status)) AS order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    CASE
        WHEN o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
            THEN 'valid_delivered'
        WHEN o.order_status = 'delivered' AND o.order_delivered_customer_date IS NULL
            THEN 'delivered_missing_timestamp'
        WHEN o.order_status <> 'delivered' AND o.order_delivered_customer_date IS NOT NULL
            THEN 'non_delivered_with_timestamp'
        WHEN o.order_status IN ('canceled', 'unavailable')
            THEN 'canceled_or_unavailable'
        ELSE 'in_transit_or_open'
    END AS delivery_timestamp_status,
    (io.order_id IS NOT NULL) AS has_items_flag,
    (po.order_id IS NOT NULL) AS has_payments_flag,
    (ro.order_id IS NOT NULL) AS has_review_flag,
    (
        o.order_status = 'delivered'
        AND o.order_delivered_customer_date IS NOT NULL
        AND io.order_id IS NOT NULL
    ) AS is_sla_eval_eligible
FROM raw.olist_orders_dataset o
LEFT JOIN item_orders io    ON o.order_id = io.order_id
LEFT JOIN payment_orders po ON o.order_id = po.order_id
LEFT JOIN review_orders ro  ON o.order_id = ro.order_id;

-- 6. Order Items Fact
INSERT INTO core.fact_order_items (
    order_id, order_item_id, product_id, seller_id, shipping_limit_ts, item_price, freight_value
)
SELECT
    order_id,
    order_item_id,
    product_id,
    seller_id,
    shipping_limit_date,
    price,
    freight_value
FROM raw.olist_order_items_dataset;

-- 7. Order Payments (Raw + Deduplicated Order-Level Aggregate via Window Fn)
WITH dedup_raw_payments AS (
    SELECT
        order_id,
        payment_sequential,
        LOWER(TRIM(payment_type)) AS payment_type,
        payment_installments,
        payment_value,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, payment_sequential
            ORDER BY payment_value DESC
        ) AS rn
    FROM raw.olist_order_payments_dataset
)
INSERT INTO core.fact_order_payments_raw (
    order_id, payment_sequential, payment_type, payment_installments, payment_value
)
SELECT order_id, payment_sequential, payment_type, payment_installments, payment_value
FROM dedup_raw_payments
WHERE rn = 1;

WITH ranked_payment_types AS (
    SELECT
        order_id,
        payment_type,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY payment_value DESC, payment_sequential ASC
        ) AS type_rank
    FROM core.fact_order_payments_raw
),
payment_rollup AS (
    SELECT
        order_id,
        COUNT(*)                                                AS payment_row_count,
        (COUNT(*) > 1)                                          AS has_split_payment,
        MAX(payment_installments)                               AS max_installments,
        SUM(payment_value)                                      AS total_payment_value,
        SUM(payment_value) FILTER (WHERE payment_type = 'credit_card') AS credit_card_value,
        SUM(payment_value) FILTER (WHERE payment_type = 'boleto')      AS boleto_value,
        SUM(payment_value) FILTER (WHERE payment_type = 'voucher')     AS voucher_value,
        SUM(payment_value) FILTER (WHERE payment_type = 'debit_card')  AS debit_card_value
    FROM core.fact_order_payments_raw
    GROUP BY order_id
)
INSERT INTO core.fact_order_payments_agg (
    order_id, payment_row_count, has_split_payment, primary_payment_type, max_installments,
    total_payment_value, credit_card_value, boleto_value, voucher_value, debit_card_value
)
SELECT
    pr.order_id,
    pr.payment_row_count,
    pr.has_split_payment,
    rpt.payment_type AS primary_payment_type,
    pr.max_installments,
    pr.total_payment_value,
    COALESCE(pr.credit_card_value, 0),
    COALESCE(pr.boleto_value, 0),
    COALESCE(pr.voucher_value, 0),
    COALESCE(pr.debit_card_value, 0)
FROM payment_rollup pr
JOIN ranked_payment_types rpt
  ON pr.order_id = rpt.order_id
 AND rpt.type_rank = 1;

-- 8. Deduplicated Canonical Reviews (1 row per order_id via Window Function)
WITH ranked_reviews AS (
    SELECT
        order_id,
        review_id,
        review_score,
        NULLIF(TRIM(review_comment_title), '')   AS review_comment_title,
        NULLIF(TRIM(review_comment_message), '') AS review_comment_message,
        review_creation_date,
        review_answer_timestamp,
        COUNT(*) OVER (PARTITION BY order_id) AS raw_review_count,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY review_answer_timestamp DESC NULLS LAST,
                     review_creation_date DESC NULLS LAST,
                     review_id DESC
        ) AS rn
    FROM raw.olist_order_reviews_dataset
)
INSERT INTO core.fact_order_reviews (
    order_id, review_id, review_score, review_comment_title, review_comment_message,
    review_creation_ts, review_answer_ts, raw_review_count
)
SELECT
    order_id, review_id, review_score, review_comment_title, review_comment_message,
    review_creation_date, review_answer_timestamp, raw_review_count
FROM ranked_reviews
WHERE rn = 1;

-- 9. Populate Data Quality & Anomaly Audit Log
INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'NULL_DELIVERY_TS_DELIVERED',
    'core.fact_orders',
    'WARNING',
    COUNT(*),
    'Flagged as delivery_timestamp_status = delivered_missing_timestamp; excluded from SLA delay calculations.'
FROM core.fact_orders
WHERE delivery_timestamp_status = 'delivered_missing_timestamp';

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'NON_DELIVERED_WITH_DELIVERY_TS',
    'core.fact_orders',
    'WARNING',
    COUNT(*),
    'Flagged as non_delivered_with_timestamp; excluded from SLA evaluation unless status = delivered.'
FROM core.fact_orders
WHERE delivery_timestamp_status = 'non_delivered_with_timestamp';

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'NULL_DELIVERY_TS_ALL',
    'core.fact_orders',
    'INFO',
    COUNT(*),
    'Classified by lifecycle status (canceled/unavailable vs in_transit_or_open vs missing_timestamp).'
FROM core.fact_orders
WHERE order_delivered_customer_ts IS NULL;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'ORPHAN_ORDERS_NO_ITEMS',
    'core.fact_orders',
    'WARNING',
    COUNT(*),
    'Retained in fact_orders with has_items_flag = FALSE and is_sla_eval_eligible = FALSE.'
FROM core.fact_orders
WHERE NOT has_items_flag;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'ORPHAN_ORDERS_NO_PAYMENTS',
    'core.fact_orders',
    'WARNING',
    COUNT(*),
    'Retained in fact_orders with has_payments_flag = FALSE; left-joined safely to payments_agg.'
FROM core.fact_orders
WHERE NOT has_payments_flag;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'ORPHAN_ORDERS_NO_REVIEWS',
    'core.fact_orders',
    'INFO',
    COUNT(*),
    'Retained in fact_orders with has_review_flag = FALSE; excluded from review hypothesis sample.'
FROM core.fact_orders
WHERE NOT has_review_flag;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'ORPHAN_PRODUCT_CATEGORIES',
    'core.dim_product_category',
    'INFO',
    COUNT(*),
    'Mapped missing English translations (pc_gamer, portateis_cozinha_e_preparadores_de_alimentos, unknown) via fallback dictionary.'
FROM core.dim_product_category
WHERE is_orphan_translation;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'MULTI_ROW_SPLIT_PAYMENTS',
    'core.fact_order_payments_agg',
    'INFO',
    COUNT(*),
    'Aggregated multi-sequential payment rows to 1 row per order_id using CTE + window rank to eliminate item-join revenue fan-out.'
FROM core.fact_order_payments_agg
WHERE has_split_payment;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'MULTI_REVIEW_ORDERS',
    'core.fact_order_reviews',
    'INFO',
    COUNT(*),
    'Deduplicated multi-review orders to latest canonical review per order_id using ROW_NUMBER() window function.'
FROM core.fact_order_reviews
WHERE raw_review_count > 1;

INSERT INTO audit.dq_anomaly_log (anomaly_code, table_name, severity, affected_rows, resolution_rule)
SELECT
    'UNMATCHED_CUSTOMER_GEO_ZIPS',
    'core.dim_customers',
    'INFO',
    COUNT(DISTINCT zip_code_prefix),
    'Retained customer state/city; flagged geo_matched_flag = FALSE where zip prefix absent from geolocation.'
FROM core.dim_customers
WHERE NOT geo_matched_flag;

COMMIT;
