from typing import Dict, Any, List, Optional
import math
import numpy as np
import pandas as pd
from scipy import stats

from src.db.connection import get_pg_connection


def _query_df(conn, query: str) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(query)
        cols = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
    return pd.DataFrame(rows, columns=cols)


def _wilson_ci(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def _two_prop_diff_ci(k1: int, n1: int, k2: int, n2: int, z: float = 1.959963984540054) -> tuple[float, float]:
    p1 = k1 / n1
    p2 = k2 / n2
    diff = p1 - p2
    se = math.sqrt((p1 * (1.0 - p1)) / n1 + (p2 * (1.0 - p2)) / n2)
    return ((diff - z * se) * 100.0, (diff + z * se) * 100.0)


def _run_cohort_comparison(df: pd.DataFrame, breach_mask: pd.Series, label: str) -> Dict[str, Any]:
    control = df.loc[~breach_mask]
    breach = df.loc[breach_mask]

    n_ctrl = int(len(control))
    n_breach = int(len(breach))

    ctrl_5star = int(control["is_five_star"].sum())
    breach_5star = int(breach["is_five_star"].sum())
    ctrl_1star = int(control["is_one_star"].sum())
    breach_1star = int(breach["is_one_star"].sum())

    p_ctrl_5 = ctrl_5star / n_ctrl
    p_breach_5 = breach_5star / n_breach
    pp_drop_5 = (p_ctrl_5 - p_breach_5) * 100.0
    rel_drop_5 = ((p_ctrl_5 - p_breach_5) / p_ctrl_5) * 100.0
    ci_low, ci_high = _two_prop_diff_ci(ctrl_5star, n_ctrl, breach_5star, n_breach)

    # Mann-Whitney U test on ordinal review scores (1..5)
    u_stat, mwu_p = stats.mannwhitneyu(
        control["review_score"].to_numpy(),
        breach["review_score"].to_numpy(),
        alternative="two-sided",
    )
    # Rank-biserial correlation: r = 2*U/(n1*n2) - 1 (positive => control scores higher)
    rank_biserial_r = (2.0 * float(u_stat) / (n_ctrl * n_breach)) - 1.0

    # Chi-Square test of independence on 2x2 (SLA Breach x 5-Star Review)
    contingency_2x2 = np.array([
        [ctrl_5star, n_ctrl - ctrl_5star],
        [breach_5star, n_breach - breach_5star],
    ])
    chi2_2x2, chi2_p_2x2, dof_2x2, _ = stats.chi2_contingency(contingency_2x2, correction=False)
    cramers_v_2x2 = math.sqrt(float(chi2_2x2) / (n_ctrl + n_breach))

    # Odds ratio for achieving a 5-star review (control vs breach)
    odds_ctrl = ctrl_5star / max(n_ctrl - ctrl_5star, 1)
    odds_breach = breach_5star / max(n_breach - breach_5star, 1)
    odds_ratio_5star = odds_ctrl / odds_breach

    # Chi-Square test on 2x5 full review score distribution (1..5)
    score_cols = [1, 2, 3, 4, 5]
    ctrl_counts = [int((control["review_score"] == s).sum()) for s in score_cols]
    breach_counts = [int((breach["review_score"] == s).sum()) for s in score_cols]
    chi2_2x5, chi2_p_2x5, dof_2x5, _ = stats.chi2_contingency(
        np.array([ctrl_counts, breach_counts]), correction=False
    )
    cramers_v_2x5 = math.sqrt(float(chi2_2x5) / (n_ctrl + n_breach))

    ctrl_ci = _wilson_ci(ctrl_5star, n_ctrl)
    breach_ci = _wilson_ci(breach_5star, n_breach)

    return {
        "comparison": label,
        "n_total": n_ctrl + n_breach,
        "n_control": n_ctrl,
        "n_breach": n_breach,
        "control_mean_review": round(float(control["review_score"].mean()), 4),
        "breach_mean_review": round(float(breach["review_score"].mean()), 4),
        "control_median_review": float(control["review_score"].median()),
        "breach_median_review": float(breach["review_score"].median()),
        "control_five_star_count": ctrl_5star,
        "breach_five_star_count": breach_5star,
        "control_five_star_pct": round(p_ctrl_5 * 100.0, 2),
        "control_five_star_ci95": [round(ctrl_ci[0] * 100.0, 2), round(ctrl_ci[1] * 100.0, 2)],
        "breach_five_star_pct": round(p_breach_5 * 100.0, 2),
        "breach_five_star_ci95": [round(breach_ci[0] * 100.0, 2), round(breach_ci[1] * 100.0, 2)],
        "five_star_pp_drop": round(pp_drop_5, 2),
        "five_star_pp_drop_ci95": [round(ci_low, 2), round(ci_high, 2)],
        "five_star_relative_drop_pct": round(rel_drop_5, 2),
        "control_one_star_pct": round((ctrl_1star / n_ctrl) * 100.0, 2),
        "breach_one_star_pct": round((breach_1star / n_breach) * 100.0, 2),
        "one_star_pp_surge": round(((breach_1star / n_breach) - (ctrl_1star / n_ctrl)) * 100.0, 2),
        "mann_whitney_u": float(u_stat),
        "mann_whitney_p_value": float(mwu_p),
        "mann_whitney_p_lt_001": bool(mwu_p < 0.01),
        "rank_biserial_r": round(rank_biserial_r, 4),
        "chi2_2x2": round(float(chi2_2x2), 2),
        "chi2_2x2_p_value": float(chi2_p_2x2),
        "chi2_2x2_p_lt_001": bool(chi2_p_2x2 < 0.01),
        "chi2_2x2_dof": int(dof_2x2),
        "cramers_v_2x2": round(cramers_v_2x2, 4),
        "odds_ratio_5star_control_vs_breach": round(odds_ratio_5star, 2),
        "chi2_2x5": round(float(chi2_2x5), 2),
        "chi2_2x5_p_value": float(chi2_p_2x5),
        "chi2_2x5_dof": int(dof_2x5),
        "cramers_v_2x5": round(cramers_v_2x5, 4),
    }


def run_hypothesis_tests(conn=None) -> Dict[str, Any]:
    query = """
        SELECT
            order_id,
            customer_region,
            customer_state,
            primary_category_en,
            order_revenue_brl::FLOAT AS order_revenue_brl,
            total_delivery_days::FLOAT AS total_delivery_days,
            sla_delay_calendar_days::INT AS sla_delay_calendar_days,
            sla_delay_days::FLOAT AS sla_delay_days,
            is_sla_breach_any,
            is_severe_sla_breach,
            review_score::INT AS review_score,
            is_five_star,
            is_one_star
        FROM analytics.v_hypothesis_test_sample;
    """
    if conn is not None:
        df = _query_df(conn, query)
    else:
        with get_pg_connection() as owned_conn:
            df = _query_df(owned_conn, query)

    # Primary hypothesis test: Severe SLA breach (>3 calendar days) vs <=3 days
    primary = _run_cohort_comparison(
        df,
        df["is_severe_sla_breach"].astype(bool),
        "Severe SLA Breach (>3 calendar days) vs Compliant/Minor (<=3 days)",
    )

    # Sensitivity 1: Strictly On-Time (<=0 calendar days) vs Severe SLA Breach (>3 calendar days)
    df_no_minor = df.loc[(~df["is_sla_breach_any"]) | (df["is_severe_sla_breach"])].copy()
    sensitivity_strict = _run_cohort_comparison(
        df_no_minor,
        df_no_minor["is_severe_sla_breach"].astype(bool),
        "Severe SLA Breach (>3 calendar days) vs Strictly On-Time (<=0 days)",
    )

    # Sensitivity 2: Continuous timestamp delay > 3.0 days
    sensitivity_continuous = _run_cohort_comparison(
        df,
        df["sla_delay_days"] > 3.0,
        "Severe SLA Breach (>3.0 continuous days) vs <=3.0 days",
    )

    # Macro-regional hypothesis tests
    regional_tests: List[Dict[str, Any]] = []
    for region, rdf in df.groupby("customer_region"):
        res = _run_cohort_comparison(
            rdf,
            rdf["is_severe_sla_breach"].astype(bool),
            f"Region: {region} (>3d breach vs <=3d)",
        )
        res["customer_region"] = region
        regional_tests.append(res)
    regional_tests.sort(key=lambda r: r["n_breach"], reverse=True)

    # Dose-response delay buckets
    bins = [-999, -4, 0, 3, 7, 14, 999]
    labels = [
        "Early (<= -4d)",
        "On-Time (-3 to 0d)",
        "Minor Breach (1 to 3d)",
        "Severe (4 to 7d)",
        "Severe (8 to 14d)",
        "Extreme (15+ d)",
    ]
    df["delay_bucket"] = pd.cut(df["sla_delay_calendar_days"], bins=bins, labels=labels)
    dose_response = []
    for bucket in labels:
        bdf = df.loc[df["delay_bucket"] == bucket]
        dose_response.append({
            "delay_bucket": bucket,
            "orders": int(len(bdf)),
            "share_of_orders_pct": round(len(bdf) / len(df) * 100.0, 2),
            "five_star_share_pct": round(float(bdf["is_five_star"].mean() * 100.0), 2),
            "one_star_share_pct": round(float(bdf["is_one_star"].mean() * 100.0), 2),
            "mean_review_score": round(float(bdf["review_score"].mean()), 3),
            "revenue_brl": round(float(bdf["order_revenue_brl"].sum()), 2),
        })

    return {
        "primary": primary,
        "sensitivity_strict_ontime": sensitivity_strict,
        "sensitivity_continuous_ts": sensitivity_continuous,
        "regional_tests": regional_tests,
        "dose_response": dose_response,
    }


if __name__ == "__main__":
    import json
    results = run_hypothesis_tests()
    print(json.dumps(results["primary"], indent=2))
    print("\n=== DOSE RESPONSE ===")
    for row in results["dose_response"]:
        print(row)
