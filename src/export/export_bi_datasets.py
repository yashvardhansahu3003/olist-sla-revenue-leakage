import json
from pathlib import Path
import pandas as pd

from src.config import EXPORT_DIR, REPORTS_DIR, TABLEAU_DATA_DIR
from src.db.connection import get_pg_connection
from src.analytics.hypothesis_tests import _query_df


EXPORT_QUERIES = {
    "fact_orders_sla.csv": """
        SELECT
            order_id,
            customer_state,
            customer_region,
            primary_seller_id,
            seller_state,
            seller_region,
            is_interstate,
            is_cross_region,
            primary_category_en,
            order_status,
            delivery_timestamp_status,
            is_sla_eval_eligible,
            order_purchase_ts,
            purchase_month,
            order_delivered_customer_ts,
            order_estimated_delivery_ts,
            item_count,
            distinct_sellers,
            order_gmv,
            order_freight,
            order_revenue_brl,
            payment_row_count,
            has_split_payment,
            primary_payment_type,
            seller_handling_days,
            carrier_transit_days,
            total_delivery_days,
            promised_sla_days,
            sla_delay_calendar_days,
            sla_delay_days,
            is_seller_dispatch_late,
            sla_bucket,
            is_sla_breach_any,
            is_severe_sla_breach,
            review_score,
            is_five_star,
            is_one_star
        FROM analytics.v_order_sla_master;
    """,
    "agg_state_kpis.csv": "SELECT * FROM analytics.v_regional_sla_revenue_leakage;",
    "agg_macro_region_kpis.csv": """
        SELECT
            customer_region,
            SUM(evaluated_orders)::INT AS evaluated_orders,
            SUM(late_orders_any)::INT AS late_orders_any,
            SUM(severe_breach_orders)::INT AS severe_breach_orders,
            ROUND(SUM(total_revenue_brl)::NUMERIC, 2) AS total_revenue_brl,
            ROUND(SUM(total_gmv_brl)::NUMERIC, 2) AS total_gmv_brl,
            ROUND(SUM(total_freight_brl)::NUMERIC, 2) AS total_freight_brl,
            ROUND(SUM(late_any_revenue_brl)::NUMERIC, 2) AS late_any_revenue_brl,
            ROUND(SUM(severe_breach_revenue_brl)::NUMERIC, 2) AS severe_breach_revenue_brl,
            ROUND((100.0 * SUM(evaluated_orders - late_orders_any) / SUM(evaluated_orders))::NUMERIC, 2) AS on_time_rate_pct,
            ROUND((100.0 * SUM(severe_breach_orders) / SUM(evaluated_orders))::NUMERIC, 2) AS severe_breach_rate_pct,
            ROUND((100.0 * SUM(severe_breach_revenue_brl) / SUM(SUM(severe_breach_revenue_brl)) OVER ())::NUMERIC, 2) AS share_of_national_at_risk_rev_pct
        FROM analytics.v_regional_sla_revenue_leakage
        GROUP BY customer_region
        ORDER BY severe_breach_revenue_brl DESC;
    """,
    "agg_seller_risk.csv": "SELECT * FROM analytics.v_seller_sla_risk;",
    "agg_monthly_trends.csv": "SELECT * FROM analytics.v_monthly_sla_trends;",
    "agg_category_kpis.csv": "SELECT * FROM analytics.v_category_sla_kpis;",
    "dq_anomaly_audit.csv": "SELECT anomaly_id, anomaly_code, table_name, severity, affected_rows, resolution_rule FROM audit.dq_anomaly_log ORDER BY anomaly_id;",
}


def export_bi_datasets(conn=None) -> dict[str, Path]:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    TABLEAU_DATA_DIR.mkdir(parents=True, exist_ok=True)

    written: dict[str, Path] = {}

    def _run(active_conn):
        for fname, sql in EXPORT_QUERIES.items():
            df = _query_df(active_conn, sql)
            p_exp = EXPORT_DIR / fname
            p_tab = TABLEAU_DATA_DIR / fname
            df.to_csv(p_exp, index=False)
            df.to_csv(p_tab, index=False)
            written[fname] = p_tab

    if conn is not None:
        _run(conn)
    else:
        with get_pg_connection() as owned_conn:
            _run(owned_conn)

    # Also export hypothesis test summary & dose response CSVs for Tableau/Excel
    metrics_path = REPORTS_DIR / "metrics_summary.json"
    if metrics_path.exists():
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        dr_df = pd.DataFrame(metrics["hypothesis_tests"]["dose_response"])
        dr_df.to_csv(EXPORT_DIR / "hypothesis_dose_response.csv", index=False)
        dr_df.to_csv(TABLEAU_DATA_DIR / "hypothesis_dose_response.csv", index=False)
        written["hypothesis_dose_response.csv"] = TABLEAU_DATA_DIR / "hypothesis_dose_response.csv"

        ht_rows = [
            metrics["hypothesis_tests"]["primary"],
            metrics["hypothesis_tests"]["sensitivity_strict_ontime"],
            metrics["hypothesis_tests"]["sensitivity_continuous_ts"],
            *metrics["hypothesis_tests"]["regional_tests"],
        ]
        ht_df = pd.DataFrame(ht_rows)
        ht_df.to_csv(EXPORT_DIR / "hypothesis_test_summary.csv", index=False)
        ht_df.to_csv(TABLEAU_DATA_DIR / "hypothesis_test_summary.csv", index=False)
        written["hypothesis_test_summary.csv"] = TABLEAU_DATA_DIR / "hypothesis_test_summary.csv"

    return written


if __name__ == "__main__":
    files = export_bi_datasets()
    for name, path in files.items():
        print(f"Exported {name} -> {path}")
