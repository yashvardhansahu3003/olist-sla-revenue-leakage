-- 01_raw_schema.sql
-- Staging schema for the 9 raw Olist Brazilian E-Commerce CSV tables.
-- Uses TEXT/NUMERIC staging types where appropriate so raw ingestion never
-- silently drops malformed rows before audit checks run.

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS audit;

DROP TABLE IF EXISTS raw.olist_customers_dataset CASCADE;
CREATE TABLE raw.olist_customers_dataset (
    customer_id              TEXT,
    customer_unique_id       TEXT,
    customer_zip_code_prefix TEXT,
    customer_city            TEXT,
    customer_state           TEXT
);

DROP TABLE IF EXISTS raw.olist_geolocation_dataset CASCADE;
CREATE TABLE raw.olist_geolocation_dataset (
    geolocation_zip_code_prefix TEXT,
    geolocation_lat             DOUBLE PRECISION,
    geolocation_lng             DOUBLE PRECISION,
    geolocation_city            TEXT,
    geolocation_state           TEXT
);

DROP TABLE IF EXISTS raw.olist_order_items_dataset CASCADE;
CREATE TABLE raw.olist_order_items_dataset (
    order_id            TEXT,
    order_item_id       INTEGER,
    product_id          TEXT,
    seller_id           TEXT,
    shipping_limit_date TIMESTAMP,
    price               NUMERIC(12, 2),
    freight_value       NUMERIC(12, 2)
);

DROP TABLE IF EXISTS raw.olist_order_payments_dataset CASCADE;
CREATE TABLE raw.olist_order_payments_dataset (
    order_id             TEXT,
    payment_sequential   INTEGER,
    payment_type         TEXT,
    payment_installments INTEGER,
    payment_value        NUMERIC(12, 2)
);

DROP TABLE IF EXISTS raw.olist_order_reviews_dataset CASCADE;
CREATE TABLE raw.olist_order_reviews_dataset (
    review_id               TEXT,
    order_id                TEXT,
    review_score            INTEGER,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP
);

DROP TABLE IF EXISTS raw.olist_orders_dataset CASCADE;
CREATE TABLE raw.olist_orders_dataset (
    order_id                      TEXT,
    customer_id                   TEXT,
    order_status                  TEXT,
    order_purchase_timestamp      TIMESTAMP,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP
);

DROP TABLE IF EXISTS raw.olist_products_dataset CASCADE;
CREATE TABLE raw.olist_products_dataset (
    product_id                 TEXT,
    product_category_name      TEXT,
    product_name_lenght        NUMERIC(10, 1),
    product_description_lenght NUMERIC(10, 1),
    product_photos_qty         NUMERIC(10, 1),
    product_weight_g           NUMERIC(12, 2),
    product_length_cm          NUMERIC(10, 2),
    product_height_cm          NUMERIC(10, 2),
    product_width_cm           NUMERIC(10, 2)
);

DROP TABLE IF EXISTS raw.olist_sellers_dataset CASCADE;
CREATE TABLE raw.olist_sellers_dataset (
    seller_id              TEXT,
    seller_zip_code_prefix TEXT,
    seller_city            TEXT,
    seller_state           TEXT
);

DROP TABLE IF EXISTS raw.product_category_name_translation CASCADE;
CREATE TABLE raw.product_category_name_translation (
    product_category_name         TEXT,
    product_category_name_english TEXT
);
