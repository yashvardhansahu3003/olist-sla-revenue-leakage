import json
from src.config import REPORTS_DIR
from src.db.connection import get_pg_connection


def test_metrics_summary_exists_and_reconciles():
    metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    k = metrics["kpi_summary"]
    p = metrics["hypothesis_tests"]["primary"]

    assert p["mann_whitney_p_lt_001"] is True
    assert p["chi2_2x2_p_lt_001"] is True
    assert p["mann_whitney_p_value"] < 0.01
    assert p["chi2_2x2_p_value"] < 0.01

    assert p["control_five_star_pct"] > p["breach_five_star_pct"]
    assert p["five_star_pp_drop"] > 50.0
    assert p["five_star_relative_drop_pct"] > 80.0

    state_sum = round(sum(s["severe_breach_revenue_brl"] for s in metrics["all_states_kpis"]), 2)
    macro_sum = round(sum(m["severe_breach_revenue_brl"] for m in metrics["macro_region_kpis"]), 2)
    assert abs(state_sum - k["severe_breach_at_risk_revenue_brl"]) < 0.05
    assert abs(macro_sum - k["severe_breach_at_risk_revenue_brl"]) < 0.05

    assert 0.0 < k["on_time_delivery_rate_pct"] < 100.0
    assert 0.0 < k["severe_sla_breach_rate_pct"] < 15.0
    assert k["mean_delivery_days"] > k["median_delivery_days"] > 0
    assert k["freight_to_gmv_pct"] > 0


def test_dose_response_monotonic_drop():
    metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))
    dr = metrics["hypothesis_tests"]["dose_response"]
    shares = [row["five_star_share_pct"] for row in dr[:5]]
    assert shares == sorted(shares, reverse=True)


def test_state_kpi_view_covers_all_27_states():
    with get_pg_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM analytics.v_regional_sla_revenue_leakage;")
            cnt = cur.fetchone()[0]
    assert cnt == 27
