from typing import Dict, Any
from decimal import Decimal
import json
from pathlib import Path
import pandas as pd
from psycopg2.extras import RealDictCursor

from src.config import REPORTS_DIR
from src.db.connection import get_pg_connection
from src.analytics.hypothesis_tests import run_hypothesis_tests, _query_df


def _to_native(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _to_native(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_native(v) for v in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


def compute_all_metrics(save_json: bool = True, conn=None) -> Dict[str, Any]:
    def _run_with_conn(active_conn) -> Dict[str, Any]:
        with active_conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM analytics.v_logistics_kpis_summary;")
            kpi_summary = _to_native(dict(cur.fetchone()))

            cur.execute("SELECT * FROM analytics.v_regional_sla_revenue_leakage;")
            state_kpis = _to_native([dict(r) for r in cur.fetchall()])

            cur.execute(
                """
                SELECT
                    customer_region,
                    SUM(evaluated_orders)::INT AS evaluated_orders,
                    SUM(severe_breach_orders)::INT AS severe_breach_orders,
                    ROUND(SUM(total_revenue_brl)::NUMERIC, 2)::FLOAT AS total_revenue_brl,
                    ROUND(SUM(severe_breach_revenue_brl)::NUMERIC, 2)::FLOAT AS severe_breach_revenue_brl,
                    ROUND(SUM(late_any_revenue_brl)::NUMERIC, 2)::FLOAT AS late_any_revenue_brl,
                    ROUND((100.0 * SUM(severe_breach_orders) / SUM(evaluated_orders))::NUMERIC, 2)::FLOAT AS severe_breach_rate_pct,
                    ROUND((100.0 * SUM(severe_breach_revenue_brl) / SUM(SUM(severe_breach_revenue_brl)) OVER ())::NUMERIC, 2)::FLOAT AS share_of_national_at_risk_rev_pct
                FROM analytics.v_regional_sla_revenue_leakage
                GROUP BY customer_region
                ORDER BY severe_breach_revenue_brl DESC;
                """
            )
            macro_region_kpis = _to_native([dict(r) for r in cur.fetchall()])

            cur.execute("SELECT * FROM analytics.v_seller_sla_risk LIMIT 25;")
            top_risk_sellers = _to_native([dict(r) for r in cur.fetchall()])

            cur.execute("SELECT * FROM analytics.v_category_sla_kpis LIMIT 15;")
            top_risk_categories = _to_native([dict(r) for r in cur.fetchall()])

            cur.execute(
                "SELECT anomaly_code, table_name, severity, affected_rows, resolution_rule "
                "FROM audit.dq_anomaly_log ORDER BY anomaly_id;"
            )
            anomalies = _to_native([dict(r) for r in cur.fetchall()])

        hypothesis_results = run_hypothesis_tests(conn=active_conn)
        seller_df = _query_df(active_conn, "SELECT * FROM analytics.v_seller_sla_risk;")
        return {
            "kpi_summary": kpi_summary,
            "state_kpis": state_kpis,
            "macro_region_kpis": macro_region_kpis,
            "top_risk_sellers": top_risk_sellers,
            "top_risk_categories": top_risk_categories,
            "anomalies": anomalies,
            "hypothesis_results": hypothesis_results,
            "seller_df": seller_df,
        }

    if conn is not None:
        raw = _run_with_conn(conn)
    else:
        with get_pg_connection() as owned_conn:
            raw = _run_with_conn(owned_conn)

    kpi_summary = raw["kpi_summary"]
    state_kpis = raw["state_kpis"]
    macro_region_kpis = raw["macro_region_kpis"]
    top_risk_sellers = raw["top_risk_sellers"]
    top_risk_categories = raw["top_risk_categories"]
    anomalies = raw["anomalies"]
    hypothesis_results = raw["hypothesis_results"]
    seller_df = raw["seller_df"]

    top20_at_risk_pct = float(seller_df.iloc[19]["cumulative_at_risk_rev_pct"]) if len(seller_df) >= 20 else 0.0

    payload = {
        "kpi_summary": kpi_summary,
        "macro_region_kpis": macro_region_kpis,
        "top_states_by_at_risk_revenue": state_kpis[:10],
        "all_states_kpis": state_kpis,
        "top_risk_sellers": top_risk_sellers,
        "seller_concentration": {
            "sellers_with_ge_10_orders": int(len(seller_df)),
            "top_20_sellers_at_risk_rev_share_pct": round(top20_at_risk_pct, 2),
        },
        "top_risk_categories": top_risk_categories,
        "hypothesis_tests": hypothesis_results,
        "data_quality_anomalies": anomalies,
    }

    if save_json:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        out_path = Path(REPORTS_DIR) / "metrics_summary.json"
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload


if __name__ == "__main__":
    data = compute_all_metrics(save_json=True)
    p = data["hypothesis_tests"]["primary"]
    k = data["kpi_summary"]
    print("=== VERIFIED HEADLINE METRICS ===")
    print(f"Total Orders: {k['total_orders']:,}")
    print(f"SLA-Evaluated Delivered Orders: {k['sla_evaluated_orders']:,}")
    print(f"Reviewed SLA Sample: {p['n_total']:,} (Control <=3d: {p['n_control']:,}, Severe Breach >3d: {p['n_breach']:,})")
    print(f"5-Star Share (<=3d): {p['control_five_star_pct']}% | (>3d): {p['breach_five_star_pct']}%")
    print(f"5-Star Share Drop: -{p['five_star_pp_drop']} percentage points (-{p['five_star_relative_drop_pct']}% relative drop)")
    print(f"Mann-Whitney U = {p['mann_whitney_u']:,.1f}, p = {p['mann_whitney_p_value']:.3e}, r = {p['rank_biserial_r']}")
    print(f"Chi-Square (2x2) = {p['chi2_2x2']:,.2f}, p = {p['chi2_2x2_p_value']:.3e}, Cramer's V = {p['cramers_v_2x2']}")
    print(f"Severe Breach (>3d) Direct At-Risk Revenue: R$ {k['severe_breach_at_risk_revenue_brl']:,.2f}")
    print(f"Any Late (>0d) Exposed Revenue: R$ {k['any_late_exposed_revenue_brl']:,.2f}")
    print(f"Top 2 States (RJ + SP) Severe Breach Revenue: R$ {data['top_states_by_at_risk_revenue'][0]['severe_breach_revenue_brl'] + data['top_states_by_at_risk_revenue'][1]['severe_breach_revenue_brl']:,.2f}")
