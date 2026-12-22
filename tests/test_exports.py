import xml.etree.ElementTree as ET
import zipfile
from openpyxl import load_workbook

from src.config import EXCEL_DIR, EXPORT_DIR, FIGURES_DIR, PROJECT_ROOT, TABLEAU_DATA_DIR, TABLEAU_DIR


def test_bi_csv_exports_present():
    expected = [
        "fact_orders_sla.csv",
        "agg_state_kpis.csv",
        "agg_macro_region_kpis.csv",
        "agg_seller_risk.csv",
        "agg_monthly_trends.csv",
        "agg_category_kpis.csv",
        "dq_anomaly_audit.csv",
        "hypothesis_dose_response.csv",
        "hypothesis_test_summary.csv",
    ]
    for name in expected:
        assert (EXPORT_DIR / name).exists(), f"Missing export: {name}"
        assert (TABLEAU_DATA_DIR / name).exists(), f"Missing tableau extract: {name}"


def test_excel_workbook_structure_and_formulas():
    xlsx_path = EXCEL_DIR / "Olist_SLA_Revenue_Leakage_KPIs.xlsx"
    assert xlsx_path.exists()

    wb = load_workbook(xlsx_path, data_only=False)
    expected_sheets = {
        "Executive_KPI_Dashboard",
        "Regional_SLA_Matrix",
        "Seller_Risk_Pareto",
        "Category_SLA_Exposure",
        "Monthly_Trends",
        "Hypothesis_Tests",
        "Data_Dictionary_DQ",
    }
    assert expected_sheets.issubset(set(wb.sheetnames))

    dash = wb["Executive_KPI_Dashboard"]
    assert str(dash["G5"].value).startswith("=SUM(")
    assert str(dash["E8"].value).startswith("=Hypothesis_Tests!")
    assert len(dash._charts) == 3

    reg = wb["Regional_SLA_Matrix"]
    assert "tbl_MacroRegions" in reg.tables
    assert "tbl_StateKPIs" in reg.tables


def test_power_query_scripts_exist():
    pq_dir = EXCEL_DIR / "power_query"
    for fname in ["pq_fact_order_sla.pq", "pq_regional_revenue_leakage.pq", "pq_seller_sla_risk.pq"]:
        content = (pq_dir / fname).read_text(encoding="utf-8")
        assert "PostgreSQL.Database" in content
        assert "Table.TransformColumnTypes" in content


def test_tableau_twb_and_twbx_valid():
    twb_path = TABLEAU_DIR / "Olist_SLA_Revenue_Leakage.twb"
    twbx_path = TABLEAU_DIR / "Olist_SLA_Revenue_Leakage.twbx"
    assert twb_path.exists()
    assert twbx_path.exists()
    assert twbx_path.stat().st_size < 1_000_000

    tree = ET.parse(twb_path)
    root = tree.getroot()
    assert root.tag == "workbook"
    assert root.find("datasources") is not None
    assert root.find("worksheets") is not None
    assert root.find("dashboards") is not None

    with zipfile.ZipFile(twbx_path, "r") as zf:
        names = zf.namelist()
        assert "Olist_SLA_Revenue_Leakage.twb" in names
        assert "Data/tableau_data/agg_state_kpis.csv" in names


def test_visual_figures_generated():
    for fig_name in [
        "fig1_sla_review_cliff.png",
        "fig2_regional_revenue_leakage.png",
        "fig3_monthly_sla_trends.png",
        "fig4_seller_pareto_risk.png",
    ]:
        p = FIGURES_DIR / fig_name
        assert p.exists() and p.stat().st_size > 10_000


def test_github_pages_dashboard_and_cname():
    docs_dir = PROJECT_ROOT / "docs"
    index_html = docs_dir / "index.html"
    cname = docs_dir / "CNAME"

    assert index_html.exists()
    html_text = index_html.read_text(encoding="utf-8")
    assert "Olist Marketplace SLA" in html_text
    assert "856025.2" in html_text
    assert "51.94" in html_text

    assert cname.exists()
    assert cname.read_text(encoding="utf-8").strip() == "olist.dihh.in"
