import pytest
from src.db.connection import get_pg_connection


@pytest.fixture(scope="module")
def pg_conn():
    with get_pg_connection() as conn:
        yield conn


def test_order_row_count_preserved(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM raw.olist_orders_dataset;")
        raw_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM core.fact_orders;")
        core_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM analytics.v_order_sla_master;")
        view_cnt = cur.fetchone()[0]

    assert raw_cnt == 99441
    assert core_cnt == raw_cnt
    assert view_cnt == raw_cnt


def test_payment_deduplication_zero_fanout(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("SELECT ROUND(SUM(payment_value)::NUMERIC, 2) FROM raw.olist_order_payments_dataset;")
        raw_sum = cur.fetchone()[0]
        cur.execute("SELECT ROUND(SUM(total_payment_value)::NUMERIC, 2) FROM core.fact_order_payments_agg;")
        agg_sum = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM core.fact_order_payments_agg;")
        agg_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(DISTINCT order_id) FROM raw.olist_order_payments_dataset;")
        distinct_cnt = cur.fetchone()[0]

    assert agg_sum == raw_sum
    assert agg_cnt == distinct_cnt


def test_review_deduplication_one_per_order(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM core.fact_order_reviews;")
        dedup_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(DISTINCT order_id) FROM raw.olist_order_reviews_dataset;")
        distinct_cnt = cur.fetchone()[0]

    assert dedup_cnt == distinct_cnt


def test_null_delivery_timestamps_and_orphans_logged(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute(
            "SELECT anomaly_code, affected_rows FROM audit.dq_anomaly_log;"
        )
        logged = dict(cur.fetchall())

    assert logged["NULL_DELIVERY_TS_DELIVERED"] == 8
    assert logged["NON_DELIVERED_WITH_DELIVERY_TS"] == 6
    assert logged["ORPHAN_ORDERS_NO_ITEMS"] == 775
    assert logged["ORPHAN_ORDERS_NO_PAYMENTS"] == 1
    assert logged["ORPHAN_PRODUCT_CATEGORIES"] == 3
    assert logged["MULTI_ROW_SPLIT_PAYMENTS"] == 2961
    assert logged["MULTI_REVIEW_ORDERS"] == 547

    with pg_conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM analytics.v_order_sla_master "
            "WHERE is_sla_eval_eligible AND order_delivered_customer_ts IS NULL;"
        )
        invalid_eligible = cur.fetchone()[0]
    assert invalid_eligible == 0
