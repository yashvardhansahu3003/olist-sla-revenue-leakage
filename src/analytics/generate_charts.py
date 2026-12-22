import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

from src.config import FIGURES_DIR, REPORTS_DIR
from src.db.connection import get_pg_connection
from src.analytics.hypothesis_tests import _query_df


def generate_all_charts(metrics: dict = None, conn=None) -> list[Path]:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    if metrics is None:
        metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })

    def _fetch_tables(active_conn):
        monthly = _query_df(active_conn, "SELECT * FROM analytics.v_monthly_sla_trends ORDER BY purchase_month;")
        sellers = _query_df(active_conn, "SELECT * FROM analytics.v_seller_sla_risk ORDER BY risk_rank, at_risk_revenue_brl DESC;")
        return monthly, sellers

    if conn is not None:
        monthly_df, sellers_df = _fetch_tables(conn)
    else:
        with get_pg_connection() as owned_conn:
            monthly_df, sellers_df = _fetch_tables(owned_conn)

    paths: list[Path] = []

    # 1. SLA Delay Dose-Response Cliff (5-Star Share vs 1-Star Surge)
    dr = pd.DataFrame(metrics["hypothesis_tests"]["dose_response"])
    primary = metrics["hypothesis_tests"]["primary"]

    fig, ax = plt.subplots(figsize=(10.5, 5.8), dpi=200)
    x = range(len(dr))
    w = 0.36
    bars5 = ax.bar([i - w / 2 for i in x], dr["five_star_share_pct"], width=w, color="#1B6CA8", label="5-Star Review Share (%)")
    bars1 = ax.bar([i + w / 2 for i in x], dr["one_star_share_pct"], width=w, color="#D64550", label="1-Star Review Share (%)")

    for b in bars5:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.2, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#1B6CA8")
    for b in bars1:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.2, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#D64550")

    ax.axvline(2.5, color="#333333", linestyle="--", linewidth=1.3)
    ax.text(2.58, 76, "Severe SLA Breach Threshold (>3 Days Late)", fontsize=9, fontweight="bold", color="#333333")

    ax.set_xticks(list(x))
    ax.set_xticklabels(dr["delay_bucket"], fontsize=9, rotation=12, ha="right")
    ax.set_ylim(0, 85)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylabel("Share of Order Reviews (%)", fontsize=10, fontweight="bold")
    ax.set_title(
        f"Customer Satisfaction Cliff Across Delivery SLA Buckets (n = {primary['n_total']:,})\n"
        f"5-Star Share Drops {primary['five_star_pp_drop']} pp ({primary['five_star_relative_drop_pct']}% Relative Drop) Beyond +3 Days | "
        f"Mann-Whitney p < 0.001, Chi² = {primary['chi2_2x2']:,.0f}",
        fontsize=11, fontweight="bold", pad=12,
    )
    ax.legend(loc="upper left", frameon=True)
    fig.tight_layout()
    p1 = FIGURES_DIR / "fig1_sla_review_cliff.png"
    fig.savefig(p1)
    plt.close(fig)
    paths.append(p1)

    # 2. Top 12 States by Severe SLA Breach (>3d) At-Risk Revenue
    states = pd.DataFrame(metrics["all_states_kpis"]).head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10.5, 6.2), dpi=200)
    region_colors = {
        "Southeast": "#1B6CA8",
        "Northeast": "#E07A5F",
        "South": "#3D9970",
        "Center-West": "#8E6C88",
        "North": "#D9A441",
    }
    colors = [region_colors.get(r, "#555555") for r in states["customer_region"]]
    bars = ax.barh(states["customer_state"], states["severe_breach_revenue_brl"], color=colors)
    for b, (_, row) in zip(bars, states.iterrows()):
        ax.text(
            b.get_width() + 2500,
            b.get_y() + b.get_height() / 2,
            f"R$ {row['severe_breach_revenue_brl']:,.0f} ({row['severe_breach_rate_pct']:.1f}% breach)",
            va="center", fontsize=8.5, color="#222222",
        )
    ax.set_xlim(0, states["severe_breach_revenue_brl"].max() * 1.32)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"R$ {v/1000:,.0f}k"))
    ax.set_xlabel("Direct At-Risk Revenue from >3-Day SLA Breaches (BRL)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Customer State", fontsize=10, fontweight="bold")
    total_risk = metrics["kpi_summary"]["severe_breach_at_risk_revenue_brl"]
    ax.set_title(
        f"Top 12 Brazilian States by Severe SLA Breach (>3d) At-Risk Revenue\n"
        f"National Total Exposed: R$ {total_risk:,.2f} | RJ & SP Drive 47.6% of National Exposure",
        fontsize=11, fontweight="bold", pad=12,
    )
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in region_colors.values()]
    ax.legend(handles, region_colors.keys(), title="Macro-Region", loc="lower right", frameon=True)
    fig.tight_layout()
    p2 = FIGURES_DIR / "fig2_regional_revenue_leakage.png"
    fig.savefig(p2)
    plt.close(fig)
    paths.append(p2)

    # 3. Monthly SLA Breach Rate & At-Risk Revenue Trend
    monthly_df["purchase_month"] = pd.to_datetime(monthly_df["purchase_month"])
    monthly_df = monthly_df.loc[monthly_df["evaluated_orders"] >= 100].copy()
    fig, ax1 = plt.subplots(figsize=(10.5, 5.4), dpi=200)
    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)

    ax1.bar(monthly_df["purchase_month"], monthly_df["severe_breach_revenue_brl"].astype(float), width=20, color="#90BEDE", alpha=0.85, label="At-Risk Revenue (R$)")
    ax2.plot(monthly_df["purchase_month"], monthly_df["severe_breach_rate_pct"].astype(float), color="#C0392B", marker="o", linewidth=2.2, label="Severe Breach Rate (>3d %)")

    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"R$ {v/1000:,.0f}k"))
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax1.set_ylabel("Severe Breach At-Risk Revenue (BRL)", fontsize=10, fontweight="bold", color="#1B6CA8")
    ax2.set_ylabel("Severe SLA Breach Rate (%)", fontsize=10, fontweight="bold", color="#C0392B")
    ax1.set_title(
        "Monthly Severe SLA Breach Rate (>3d) & Exposed Revenue Trend\n"
        "Logistics Stress Peaks During Nov 2017 Black Friday & Q1 2018 Carrier Disruptions",
        fontsize=11, fontweight="bold", pad=12,
    )
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True)
    fig.tight_layout()
    p3 = FIGURES_DIR / "fig3_monthly_sla_trends.png"
    fig.savefig(p3)
    plt.close(fig)
    paths.append(p3)

    # 4. Seller SLA Risk Pareto Curve
    sellers_df = sellers_df.copy()
    sellers_df["rank_idx"] = range(1, len(sellers_df) + 1)
    sellers_df["seller_pct"] = sellers_df["rank_idx"] / len(sellers_df) * 100.0
    fig, ax = plt.subplots(figsize=(10.0, 5.4), dpi=200)
    ax.plot(sellers_df["seller_pct"], sellers_df["cumulative_at_risk_rev_pct"].astype(float), color="#1B6CA8", linewidth=2.5)
    ax.fill_between(sellers_df["seller_pct"], sellers_df["cumulative_at_risk_rev_pct"].astype(float), alpha=0.12, color="#1B6CA8")
    top20_share = metrics["seller_concentration"]["top_20_sellers_at_risk_rev_share_pct"]
    top20_x = 20 / len(sellers_df) * 100.0
    ax.scatter([top20_x], [top20_share], color="#D64550", zorder=5, s=60)
    ax.annotate(
        f"Top 20 Sellers ({top20_x:.1f}% of cohort)\n= {top20_share:.1f}% of At-Risk Revenue",
        xy=(top20_x, top20_share),
        xytext=(top20_x + 12, top20_share + 8),
        arrowprops=dict(arrowstyle="->", color="#D64550"),
        fontsize=9.5, fontweight="bold", color="#D64550",
    )
    ax.xaxis.set_major_formatter(mtick.PercentFormatter())
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_xlabel("Share of Active Sellers (>=10 Evaluated Orders, Ranked by At-Risk Revenue)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Cumulative Share of Severe-Breach Revenue (%)", fontsize=10, fontweight="bold")
    ax.set_title(
        f"Third-Party Seller SLA Risk Concentration (n = {len(sellers_df):,} Sellers)",
        fontsize=11, fontweight="bold", pad=12,
    )
    fig.tight_layout()
    p4 = FIGURES_DIR / "fig4_seller_pareto_risk.png"
    fig.savefig(p4)
    plt.close(fig)
    paths.append(p4)

    return paths


if __name__ == "__main__":
    out = generate_all_charts()
    print("Generated charts:", [str(p) for p in out])
