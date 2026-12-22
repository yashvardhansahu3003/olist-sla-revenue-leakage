import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.db.connection import get_pg_connection
from src.db.pipeline import run_db_pipeline
from src.analytics.kpi_engine import compute_all_metrics
from src.analytics.generate_charts import generate_all_charts
from src.export.export_bi_datasets import export_bi_datasets
from src.export.build_excel_workbook import build_excel_workbook
from src.export.build_tableau_workbook import build_tableau_workbooks
from src.export.build_web_dashboard import build_web_dashboard


def main() -> None:
    print("[1/6] Setting up PostgreSQL schema, loading CSVs via COPY, and running ETL...")
    db_summary = run_db_pipeline()
    print(
        f"      Loaded {db_summary['dq_checks']['raw_orders']:,} raw orders -> "
        f"{db_summary['dq_checks']['core_orders']:,} core orders "
        f"(R$ {db_summary['dq_checks']['agg_payment_sum_brl']:,.2f} reconciled)."
    )

    with get_pg_connection() as conn:
        print("[2/6] Running SciPy Mann-Whitney U & Chi-Square tests + extracting KPIs...")
        metrics = compute_all_metrics(save_json=True, conn=conn)

        print("[3/6] Exporting clean BI CSV marts...")
        bi_files = export_bi_datasets(conn=conn)
        print(f"      Exported {len(bi_files)} datasets.")

        print("[4/6] Generating static matplotlib PNG charts...")
        chart_paths = generate_all_charts(metrics=metrics, conn=conn)
        print(f"      Saved {len(chart_paths)} charts.")

    print("[5/6] Building Excel KPI workbook and Tableau .twb/.twbx...")
    xlsx_path = build_excel_workbook()
    twb_path, twbx_path = build_tableau_workbooks()

    print("[6/6] Building static GitHub Pages dashboard (docs/index.html)...")
    web_path = build_web_dashboard(metrics=metrics)

    p = metrics["hypothesis_tests"]["primary"]
    k = metrics["kpi_summary"]
    print("\nPipeline complete:")
    print(f"  Excel Workbook : {xlsx_path.relative_to(PROJECT_ROOT)}")
    print(f"  Tableau TWB/X  : {twb_path.relative_to(PROJECT_ROOT)} | {twbx_path.relative_to(PROJECT_ROOT)}")
    print(f"  Web Dashboard  : {web_path.relative_to(PROJECT_ROOT)}")
    print(
        f"  5-Star Drop    : {p['control_five_star_pct']}% -> {p['breach_five_star_pct']}% "
        f"(-{p['five_star_pp_drop']} pp / -{p['five_star_relative_drop_pct']}% relative, "
        f"MWU p={p['mann_whitney_p_value']:.2e}, Chi2={p['chi2_2x2']:,.2f} p={p['chi2_2x2_p_value']:.2e})"
    )
    print(
        f"  At-Risk Revenue: R$ {k['severe_breach_at_risk_revenue_brl']:,.2f} (>3d breach) | "
        f"R$ {k['any_late_exposed_revenue_brl']:,.2f} (>0d late)"
    )


if __name__ == "__main__":
    main()
