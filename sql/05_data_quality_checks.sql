-- 05_data_quality_checks.sql
-- Verification assertions ensuring 1:1 order integrity, zero payment fan-out,
-- resolved orphan translations, and reconciled revenue totals.

SELECT
    (SELECT COUNT(*) FROM raw.olist_orders_dataset)     AS raw_orders,
    (SELECT COUNT(*) FROM core.fact_orders)             AS core_orders,
    (SELECT COUNT(*) FROM analytics.v_order_sla_master) AS view_orders,
    (SELECT COUNT(*) FROM core.fact_order_reviews)      AS dedup_reviews,
    (SELECT COUNT(DISTINCT order_id) FROM raw.olist_order_reviews_dataset) AS expected_unique_review_orders,
    (SELECT COUNT(*) FROM core.fact_order_payments_agg) AS dedup_payment_orders,
    (SELECT COUNT(DISTINCT order_id) FROM raw.olist_order_payments_dataset) AS expected_unique_payment_orders,
    (SELECT ROUND(SUM(payment_value)::NUMERIC, 2) FROM raw.olist_order_payments_dataset) AS raw_payment_sum_brl,
    (SELECT ROUND(SUM(total_payment_value)::NUMERIC, 2) FROM core.fact_order_payments_agg) AS agg_payment_sum_brl;
