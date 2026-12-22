-- 02_normalized_schema.sql
-- Normalized 3NF relational model in `core` + anomaly tracking in `audit`.

DROP TABLE IF EXISTS core.fact_order_reviews CASCADE;
DROP TABLE IF EXISTS core.fact_order_payments_agg CASCADE;
DROP TABLE IF EXISTS core.fact_order_payments_raw CASCADE;
DROP TABLE IF EXISTS core.fact_order_items CASCADE;
DROP TABLE IF EXISTS core.fact_orders CASCADE;
DROP TABLE IF EXISTS core.dim_products CASCADE;
DROP TABLE IF EXISTS core.dim_sellers CASCADE;
DROP TABLE IF EXISTS core.dim_customers CASCADE;
DROP TABLE IF EXISTS core.dim_product_category CASCADE;
DROP TABLE IF EXISTS core.dim_geolocation CASCADE;
DROP TABLE IF EXISTS core.dim_region_mapping CASCADE;
DROP TABLE IF EXISTS audit.dq_anomaly_log CASCADE;

-- 1. Brazilian IBGE Macro-Region & State Dimension
CREATE TABLE core.dim_region_mapping (
    state_code   CHAR(2) PRIMARY KEY,
    state_name   TEXT NOT NULL,
    macro_region TEXT NOT NULL CHECK (macro_region IN ('Southeast', 'South', 'Northeast', 'Center-West', 'North'))
);

-- 2. Deduplicated Geolocation Centroids (1 row per zip_code_prefix)
CREATE TABLE core.dim_geolocation (
    zip_code_prefix VARCHAR(10) PRIMARY KEY,
    centroid_lat    DOUBLE PRECISION NOT NULL,
    centroid_lng    DOUBLE PRECISION NOT NULL,
    canonical_city  TEXT NOT NULL,
    canonical_state CHAR(2) NOT NULL REFERENCES core.dim_region_mapping(state_code),
    raw_point_count INTEGER NOT NULL
);

-- 3. Product Category Translation Dimension (with orphan fallback handling)
CREATE TABLE core.dim_product_category (
    category_name_pt      TEXT PRIMARY KEY,
    category_name_en      TEXT NOT NULL,
    is_orphan_translation BOOLEAN NOT NULL DEFAULT FALSE
);

-- 4. Customers Dimension
CREATE TABLE core.dim_customers (
    customer_id          TEXT PRIMARY KEY,
    customer_unique_id   TEXT NOT NULL,
    zip_code_prefix      VARCHAR(10) NOT NULL,
    customer_city        TEXT NOT NULL,
    customer_state       CHAR(2) NOT NULL REFERENCES core.dim_region_mapping(state_code),
    geo_matched_flag     BOOLEAN NOT NULL
);

-- 5. Sellers Dimension
CREATE TABLE core.dim_sellers (
    seller_id        TEXT PRIMARY KEY,
    zip_code_prefix  VARCHAR(10) NOT NULL,
    seller_city      TEXT NOT NULL,
    seller_state     CHAR(2) NOT NULL REFERENCES core.dim_region_mapping(state_code),
    geo_matched_flag BOOLEAN NOT NULL
);

-- 6. Products Dimension
CREATE TABLE core.dim_products (
    product_id                 TEXT PRIMARY KEY,
    category_name_pt           TEXT NOT NULL REFERENCES core.dim_product_category(category_name_pt),
    product_name_length        INTEGER,
    product_description_length INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           NUMERIC(12, 2),
    product_length_cm          NUMERIC(10, 2),
    product_height_cm          NUMERIC(10, 2),
    product_width_cm           NUMERIC(10, 2),
    volume_cm3                 NUMERIC(16, 2)
);

-- 7. Orders Fact Table (1 row per order_id, resolved delivery timestamps)
CREATE TABLE core.fact_orders (
    order_id                      TEXT PRIMARY KEY,
    customer_id                   TEXT NOT NULL REFERENCES core.dim_customers(customer_id),
    order_status                  TEXT NOT NULL,
    order_purchase_ts             TIMESTAMP NOT NULL,
    order_approved_ts             TIMESTAMP,
    order_delivered_carrier_ts    TIMESTAMP,
    order_delivered_customer_ts   TIMESTAMP,
    order_estimated_delivery_ts   TIMESTAMP NOT NULL,
    delivery_timestamp_status     TEXT NOT NULL,
    has_items_flag                BOOLEAN NOT NULL,
    has_payments_flag             BOOLEAN NOT NULL,
    has_review_flag               BOOLEAN NOT NULL,
    is_sla_eval_eligible          BOOLEAN NOT NULL
);

-- 8. Order Items Fact Table
CREATE TABLE core.fact_order_items (
    order_id            TEXT NOT NULL REFERENCES core.fact_orders(order_id),
    order_item_id       INTEGER NOT NULL,
    product_id          TEXT NOT NULL REFERENCES core.dim_products(product_id),
    seller_id           TEXT NOT NULL REFERENCES core.dim_sellers(seller_id),
    shipping_limit_ts   TIMESTAMP NOT NULL,
    item_price          NUMERIC(12, 2) NOT NULL CHECK (item_price >= 0),
    freight_value       NUMERIC(12, 2) NOT NULL CHECK (freight_value >= 0),
    PRIMARY KEY (order_id, order_item_id)
);

-- 9a. Granular Order Payments (deduplicated against exact row duplicates)
CREATE TABLE core.fact_order_payments_raw (
    order_id             TEXT NOT NULL REFERENCES core.fact_orders(order_id),
    payment_sequential   INTEGER NOT NULL,
    payment_type         TEXT NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value        NUMERIC(12, 2) NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential)
);

-- 9b. Order-Level Aggregated Payments (prevents fan-out in order/item joins)
CREATE TABLE core.fact_order_payments_agg (
    order_id               TEXT PRIMARY KEY REFERENCES core.fact_orders(order_id),
    payment_row_count      INTEGER NOT NULL,
    has_split_payment      BOOLEAN NOT NULL,
    primary_payment_type   TEXT NOT NULL,
    max_installments       INTEGER NOT NULL,
    total_payment_value    NUMERIC(12, 2) NOT NULL,
    credit_card_value      NUMERIC(12, 2) NOT NULL,
    boleto_value           NUMERIC(12, 2) NOT NULL,
    voucher_value          NUMERIC(12, 2) NOT NULL,
    debit_card_value       NUMERIC(12, 2) NOT NULL
);

-- 10. Canonical Order Reviews (1 deduplicated row per order_id)
CREATE TABLE core.fact_order_reviews (
    order_id                TEXT PRIMARY KEY REFERENCES core.fact_orders(order_id),
    review_id               TEXT NOT NULL,
    review_score            INTEGER NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_ts      TIMESTAMP,
    review_answer_ts        TIMESTAMP,
    raw_review_count        INTEGER NOT NULL
);

-- 11. Data Quality & Anomaly Audit Log
CREATE TABLE audit.dq_anomaly_log (
    anomaly_id      SERIAL PRIMARY KEY,
    anomaly_code    TEXT NOT NULL,
    table_name      TEXT NOT NULL,
    severity        TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    affected_rows   INTEGER NOT NULL,
    resolution_rule TEXT NOT NULL,
    logged_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Indexes for analytical query performance
CREATE INDEX idx_fact_orders_status ON core.fact_orders(order_status);
CREATE INDEX idx_fact_orders_purchase ON core.fact_orders(order_purchase_ts);
CREATE INDEX idx_fact_orders_eligible ON core.fact_orders(is_sla_eval_eligible);
CREATE INDEX idx_fact_order_items_seller ON core.fact_order_items(seller_id);
CREATE INDEX idx_fact_order_items_product ON core.fact_order_items(product_id);
CREATE INDEX idx_dim_customers_state ON core.dim_customers(customer_state);
CREATE INDEX idx_dim_sellers_state ON core.dim_sellers(seller_state);
