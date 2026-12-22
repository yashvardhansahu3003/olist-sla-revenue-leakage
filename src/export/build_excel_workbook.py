import json
from pathlib import Path
from typing import List, Tuple
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from src.config import EXCEL_DIR, EXPORT_DIR, REPORTS_DIR


NAVY_HEADER = PatternFill("solid", fgColor="1B365D")
SLATE_SUBHEADER = PatternFill("solid", fgColor="2C5282")
KPI_CARD_BG = PatternFill("solid", fgColor="EDF2F7")
ACCENT_RED_BG = PatternFill("solid", fgColor="FFF5F5")
WHITE_FILL = PatternFill("solid", fgColor="FFFFFF")

FONT_TITLE = Font(name="Calibri", size=16, bold=True, color="1B365D")
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="4A5568")
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_SECTION = Font(name="Calibri", size=12, bold=True, color="1B365D")
FONT_KPI_LABEL = Font(name="Calibri", size=9, bold=True, color="4A5568")
FONT_KPI_VAL = Font(name="Calibri", size=14, bold=True, color="1B365D")
FONT_KPI_ALERT = Font(name="Calibri", size=14, bold=True, color="C53030")
FONT_BODY = Font(name="Calibri", size=10, color="1A202C")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E0"),
    right=Side(style="thin", color="CBD5E0"),
    top=Side(style="thin", color="CBD5E0"),
    bottom=Side(style="thin", color="CBD5E0"),
)

BRL_FMT = '"R$ "#,##0.00'
INT_FMT = "#,##0"
DEC2_FMT = "0.00"
DEC3_FMT = "0.000"
SCI_FMT = "0.00E+00"


def _write_dataframe_table(
    ws,
    df: pd.DataFrame,
    table_name: str,
    start_row: int = 1,
    start_col: int = 1,
    col_formats: dict = None,
) -> Tuple[int, int]:
    col_formats = col_formats or {}
    ncols = len(df.columns)
    nrows = len(df)

    for c_idx, col_name in enumerate(df.columns, start=start_col):
        cell = ws.cell(row=start_row, column=c_idx, value=str(col_name))
        cell.font = FONT_HEADER
        cell.fill = NAVY_HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[start_row].height = 24

    for r_offset, row_vals in enumerate(df.itertuples(index=False), start=1):
        r_idx = start_row + r_offset
        for c_offset, val in enumerate(row_vals):
            c_idx = start_col + c_offset
            col_name = df.columns[c_offset]
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = FONT_BODY
            if col_name in col_formats:
                cell.number_format = col_formats[col_name]

    end_row = start_row + nrows
    start_ref = f"{get_column_letter(start_col)}{start_row}"
    end_ref = f"{get_column_letter(start_col + ncols - 1)}{end_row}"
    tab = Table(displayName=table_name, ref=f"{start_ref}:{end_ref}")
    tab.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(tab)

    for c_offset, col_name in enumerate(df.columns):
        c_idx = start_col + c_offset
        col_letter = get_column_letter(c_idx)
        max_len = max([len(str(col_name))] + [len(str(v)) for v in df[col_name].head(50)])
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 13), 42)

    return start_row, end_row


def build_excel_workbook() -> Path:
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))

    state_df = pd.read_csv(EXPORT_DIR / "agg_state_kpis.csv")
    macro_df = pd.read_csv(EXPORT_DIR / "agg_macro_region_kpis.csv")
    seller_df = pd.read_csv(EXPORT_DIR / "agg_seller_risk.csv").head(250)
    category_df = pd.read_csv(EXPORT_DIR / "agg_category_kpis.csv")
    monthly_df = pd.read_csv(EXPORT_DIR / "agg_monthly_trends.csv")
    monthly_df = monthly_df.loc[monthly_df["evaluated_orders"] >= 100].reset_index(drop=True)
    dr_df = pd.read_csv(EXPORT_DIR / "hypothesis_dose_response.csv")
    ht_df = pd.read_csv(EXPORT_DIR / "hypothesis_test_summary.csv")
    dq_df = pd.read_csv(EXPORT_DIR / "dq_anomaly_audit.csv")

    wb = Workbook()
    ws_dash = wb.active
    ws_dash.title = "Executive_KPI_Dashboard"
    ws_dash.views.sheetView[0].showGridLines = False

    # -------------------------------------------------------------------------
    # Sheet 2: Regional_SLA_Matrix
    # -------------------------------------------------------------------------
    ws_reg = wb.create_sheet("Regional_SLA_Matrix")
    ws_reg["A1"] = "Olist Macro-Regional & State SLA Revenue Leakage Matrix"
    ws_reg["A1"].font = FONT_TITLE
    ws_reg["A2"] = "Source: PostgreSQL analytics.v_regional_sla_revenue_leakage (Delivered, SLA-evaluated orders)"
    ws_reg["A2"].font = FONT_SUBTITLE

    macro_fmt = {
        "evaluated_orders": INT_FMT,
        "late_orders_any": INT_FMT,
        "severe_breach_orders": INT_FMT,
        "total_revenue_brl": BRL_FMT,
        "total_gmv_brl": BRL_FMT,
        "total_freight_brl": BRL_FMT,
        "late_any_revenue_brl": BRL_FMT,
        "severe_breach_revenue_brl": BRL_FMT,
        "on_time_rate_pct": DEC2_FMT,
        "severe_breach_rate_pct": DEC2_FMT,
        "share_of_national_at_risk_rev_pct": DEC2_FMT,
    }
    _write_dataframe_table(ws_reg, macro_df, "tbl_MacroRegions", start_row=4, start_col=1, col_formats=macro_fmt)

    state_start_row = 4 + len(macro_df) + 3
    ws_reg.cell(row=state_start_row - 1, column=1, value="27-State SLA Breach & At-Risk Revenue Breakdown").font = FONT_SECTION
    state_fmt = {
        "evaluated_orders": INT_FMT,
        "total_revenue_brl": BRL_FMT,
        "total_gmv_brl": BRL_FMT,
        "total_freight_brl": BRL_FMT,
        "late_orders_any": INT_FMT,
        "severe_breach_orders": INT_FMT,
        "late_any_revenue_brl": BRL_FMT,
        "severe_breach_revenue_brl": BRL_FMT,
        "avg_delivery_days": DEC2_FMT,
        "avg_carrier_transit_days": DEC2_FMT,
        "avg_sla_buffer_days": DEC2_FMT,
        "on_time_rate_pct": DEC2_FMT,
        "severe_breach_rate_pct": DEC2_FMT,
        "cross_region_pct": DEC2_FMT,
        "freight_to_gmv_pct": DEC2_FMT,
        "five_star_share_pct": DEC2_FMT,
        "five_star_non_breach_pct": DEC2_FMT,
        "five_star_severe_breach_pct": DEC2_FMT,
        "avg_review_score": DEC3_FMT,
        "share_of_national_at_risk_rev_pct": DEC2_FMT,
        "at_risk_revenue_rank": INT_FMT,
        "breach_rate_rank": INT_FMT,
    }
    st_hdr, st_end = _write_dataframe_table(
        ws_reg, state_df, "tbl_StateKPIs", start_row=state_start_row, start_col=1, col_formats=state_fmt
    )
    # Conditional formatting heatmaps on severe_breach_revenue_brl (col J) & severe_breach_rate_pct (col O)
    ws_reg.conditional_formatting.add(
        f"J{st_hdr + 1}:J{st_end}",
        ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="E53E3E"),
    )
    ws_reg.conditional_formatting.add(
        f"O{st_hdr + 1}:O{st_end}",
        ColorScaleRule(start_type="min", start_color="F0FFF4", mid_type="percentile", mid_value=50, mid_color="FEFCBF", end_type="max", end_color="FC8181"),
    )
    ws_reg.freeze_panes = f"A{st_hdr + 1}"

    # -------------------------------------------------------------------------
    # Sheet 3: Seller_Risk_Pareto
    # -------------------------------------------------------------------------
    ws_sel = wb.create_sheet("Seller_Risk_Pareto")
    ws_sel["A1"] = "Third-Party Seller SLA Risk Leaderboard (Top 250 by At-Risk Revenue)"
    ws_sel["A1"].font = FONT_TITLE
    ws_sel["A2"] = "Filterable Excel Table for PivotTables & Slicers (sellers with >=10 evaluated orders)"
    ws_sel["A2"].font = FONT_SUBTITLE

    seller_fmt = {
        "evaluated_orders": INT_FMT,
        "total_revenue_brl": BRL_FMT,
        "severe_breach_orders": INT_FMT,
        "any_late_orders": INT_FMT,
        "late_dispatch_orders": INT_FMT,
        "severe_breach_rate_pct": DEC2_FMT,
        "late_dispatch_rate_pct": DEC2_FMT,
        "at_risk_revenue_brl": BRL_FMT,
        "avg_handling_days": DEC2_FMT,
        "avg_delivery_days": DEC2_FMT,
        "avg_review_score": DEC3_FMT,
        "five_star_share_pct": DEC2_FMT,
        "cumulative_at_risk_rev_pct": DEC2_FMT,
        "risk_rank": INT_FMT,
    }
    _write_dataframe_table(ws_sel, seller_df, "tbl_SellerRisk", start_row=4, start_col=1, col_formats=seller_fmt)
    ws_sel.freeze_panes = "A5"

    # -------------------------------------------------------------------------
    # Sheet 4: Category_SLA_Exposure
    # -------------------------------------------------------------------------
    ws_cat = wb.create_sheet("Category_SLA_Exposure")
    ws_cat["A1"] = "Product Category SLA Breach & Freight Ratio Breakdown"
    ws_cat["A1"].font = FONT_TITLE
    cat_fmt = {
        "evaluated_orders": INT_FMT,
        "total_revenue_brl": BRL_FMT,
        "severe_breach_revenue_brl": BRL_FMT,
        "severe_breach_rate_pct": DEC2_FMT,
        "avg_delivery_days": DEC2_FMT,
        "freight_to_gmv_pct": DEC2_FMT,
        "five_star_share_pct": DEC2_FMT,
        "avg_review_score": DEC3_FMT,
    }
    _write_dataframe_table(ws_cat, category_df, "tbl_CategoryKPIs", start_row=3, start_col=1, col_formats=cat_fmt)
    ws_cat.freeze_panes = "A4"

    # -------------------------------------------------------------------------
    # Sheet 5: Monthly_Trends
    # -------------------------------------------------------------------------
    ws_mon = wb.create_sheet("Monthly_Trends")
    ws_mon["A1"] = "Monthly Delivery SLA Performance & Revenue Exposure Trends"
    ws_mon["A1"].font = FONT_TITLE
    mon_fmt = {
        "evaluated_orders": INT_FMT,
        "total_revenue_brl": BRL_FMT,
        "severe_breach_revenue_brl": BRL_FMT,
        "on_time_rate_pct": DEC2_FMT,
        "severe_breach_rate_pct": DEC2_FMT,
        "avg_delivery_days": DEC2_FMT,
        "five_star_share_pct": DEC2_FMT,
        "avg_review_score": DEC3_FMT,
    }
    mon_hdr, mon_end = _write_dataframe_table(ws_mon, monthly_df, "tbl_MonthlyTrends", start_row=3, start_col=1, col_formats=mon_fmt)
    ws_mon.freeze_panes = "A4"

    # -------------------------------------------------------------------------
    # Sheet 6: Hypothesis_Tests
    # -------------------------------------------------------------------------
    ws_ht = wb.create_sheet("Hypothesis_Tests")
    ws_ht["A1"] = "SciPy Statistical Hypothesis Tests & Delivery Delay Dose-Response"
    ws_ht["A1"].font = FONT_TITLE
    ws_ht["A2"] = "Mann-Whitney U & Pearson Chi-Square Independence Tests across National & Regional Cohorts"
    ws_ht["A2"].font = FONT_SUBTITLE

    dr_fmt = {
        "orders": INT_FMT,
        "share_of_orders_pct": DEC2_FMT,
        "five_star_share_pct": DEC2_FMT,
        "one_star_share_pct": DEC2_FMT,
        "mean_review_score": DEC3_FMT,
        "revenue_brl": BRL_FMT,
    }
    dr_hdr, dr_end = _write_dataframe_table(ws_ht, dr_df, "tbl_DoseResponse", start_row=4, start_col=1, col_formats=dr_fmt)

    ht_compact = ht_df[
        [
            "comparison",
            "n_total",
            "n_control",
            "n_breach",
            "control_five_star_pct",
            "breach_five_star_pct",
            "five_star_pp_drop",
            "five_star_relative_drop_pct",
            "mann_whitney_u",
            "mann_whitney_p_value",
            "rank_biserial_r",
            "chi2_2x2",
            "chi2_2x2_p_value",
            "cramers_v_2x2",
            "odds_ratio_5star_control_vs_breach",
        ]
    ].copy()
    ht_start = dr_end + 3
    ws_ht.cell(row=ht_start - 1, column=1, value="Mann-Whitney U & Chi-Square Test Results Summary").font = FONT_SECTION
    ht_fmt = {
        "n_total": INT_FMT,
        "n_control": INT_FMT,
        "n_breach": INT_FMT,
        "control_five_star_pct": DEC2_FMT,
        "breach_five_star_pct": DEC2_FMT,
        "five_star_pp_drop": DEC2_FMT,
        "five_star_relative_drop_pct": DEC2_FMT,
        "mann_whitney_u": INT_FMT,
        "mann_whitney_p_value": SCI_FMT,
        "rank_biserial_r": DEC3_FMT,
        "chi2_2x2": DEC2_FMT,
        "chi2_2x2_p_value": SCI_FMT,
        "cramers_v_2x2": DEC3_FMT,
        "odds_ratio_5star_control_vs_breach": DEC2_FMT,
    }
    _write_dataframe_table(ws_ht, ht_compact, "tbl_HypothesisTests", start_row=ht_start, start_col=1, col_formats=ht_fmt)
    ws_ht.freeze_panes = "A5"

    # -------------------------------------------------------------------------
    # Sheet 7: Data_Dictionary_DQ
    # -------------------------------------------------------------------------
    ws_dq = wb.create_sheet("Data_Dictionary_DQ")
    ws_dq["A1"] = "Data Quality Audit Log, KPI Definitions & Power Query Setup"
    ws_dq["A1"].font = FONT_TITLE
    _write_dataframe_table(ws_dq, dq_df, "tbl_DQAnomalies", start_row=3, start_col=1, col_formats={"affected_rows": INT_FMT})

    kpi_defs = pd.DataFrame([
        ("Severe SLA Breach (>3d)", "sla_delay_calendar_days > 3", "Orders delivered more than 3 calendar days past order_estimated_delivery_date"),
        ("Direct At-Risk Revenue (R$)", "SUM(order_revenue_brl) WHERE is_severe_sla_breach", "Total payment/order value across orders breaching SLA by >3 days"),
        ("Any-Late Exposed Revenue (R$)", "SUM(order_revenue_brl) WHERE sla_delay_calendar_days > 0", "Total revenue across all late deliveries (>0 days past estimated date)"),
        ("On-Time Delivery Rate (%)", "COUNT(delay <= 0) / COUNT(evaluated)", "Share of SLA-evaluated delivered orders arriving on or before promised date"),
        ("5-Star Review Share Drop", "P(5-star | <=3d) - P(5-star | >3d)", "Percentage-point and relative drop tested via Mann-Whitney U & Chi-Square"),
        ("Freight-to-GMV Ratio (%)", "SUM(order_freight) / SUM(order_gmv)", "Shipping cost burden relative to merchandise value"),
        ("Seller Dispatch Late Rate (%)", "delivered_carrier_ts > max(shipping_limit_ts)", "Share of orders handed to carrier after seller SLA dispatch deadline"),
    ], columns=["KPI / Metric", "Formula / SQL Logic", "Business Definition"])
    _write_dataframe_table(ws_dq, kpi_defs, "tbl_KPIDictionary", start_row=3 + len(dq_df) + 3, start_col=1)

    # -------------------------------------------------------------------------
    # Sheet 1: Executive_KPI_Dashboard (Live Formulas + Native Charts)
    # -------------------------------------------------------------------------
    ws_dash["A1"] = "OLIST MARKETPLACE SLA & REVENUE LEAKAGE ANALYTICS"
    ws_dash["A1"].font = FONT_TITLE
    ws_dash["A2"] = (
        "Executive KPI Workbook | PostgreSQL 16 + SciPy Hypothesis Verification | "
        "Dynamic formulas linked to Regional, Monthly, and Hypothesis Tables"
    )
    ws_dash["A2"].font = FONT_SUBTITLE

    k = metrics["kpi_summary"]
    p = metrics["hypothesis_tests"]["primary"]

    # Helper to draw a styled KPI card block (2 rows tall, 2 cols wide)
    def _kpi_card(col_idx: int, row_idx: int, label: str, formula_or_val, num_fmt: str, alert: bool = False):
        c1 = ws_dash.cell(row=row_idx, column=col_idx, value=label)
        c2 = ws_dash.cell(row=row_idx + 1, column=col_idx, value=formula_or_val)
        ws_dash.merge_cells(start_row=row_idx, start_column=col_idx, end_row=row_idx, end_column=col_idx + 1)
        ws_dash.merge_cells(start_row=row_idx + 1, start_column=col_idx, end_row=row_idx + 1, end_column=col_idx + 1)
        fill = ACCENT_RED_BG if alert else KPI_CARD_BG
        for r in (row_idx, row_idx + 1):
            for c in (col_idx, col_idx + 1):
                cell = ws_dash.cell(row=r, column=c)
                cell.fill = fill
                cell.border = THIN_BORDER
        c1.font = FONT_KPI_LABEL
        c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        c2.font = FONT_KPI_ALERT if alert else FONT_KPI_VAL
        c2.number_format = num_fmt
        c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws_dash.row_dimensions[row_idx].height = 18
        ws_dash.row_dimensions[row_idx + 1].height = 26

    # Row 4-5: Financial & Volume KPI Cards (live formulas referencing Regional_SLA_Matrix!tbl_MacroRegions rows 5..9)
    _kpi_card(1, 4, "TOTAL MARKETPLACE ORDERS", k["total_orders"], INT_FMT)
    _kpi_card(3, 4, "SLA-EVALUATED DELIVERED ORDERS", "=SUM(Regional_SLA_Matrix!B5:B9)", INT_FMT)
    _kpi_card(5, 4, "EVALUATED DELIVERED REVENUE (R$)", "=SUM(Regional_SLA_Matrix!E5:E9)", BRL_FMT)
    _kpi_card(7, 4, "AT-RISK REVENUE (>3D BREACH, R$)", "=SUM(Regional_SLA_Matrix!I5:I9)", BRL_FMT, alert=True)
    _kpi_card(9, 4, "ANY-LATE EXPOSED REVENUE (>0D, R$)", "=SUM(Regional_SLA_Matrix!H5:H9)", BRL_FMT, alert=True)

    # Row 7-8: Logistics & Statistical KPI Cards
    _kpi_card(1, 7, "ON-TIME DELIVERY RATE (%)", "=100*(1 - SUM(Regional_SLA_Matrix!C5:C9)/SUM(Regional_SLA_Matrix!B5:B9))", DEC2_FMT)
    _kpi_card(3, 7, "SEVERE BREACH RATE (>3D %)", "=100*(SUM(Regional_SLA_Matrix!D5:D9)/SUM(Regional_SLA_Matrix!B5:B9))", DEC2_FMT, alert=True)
    _kpi_card(5, 7, "5-STAR SHARE DROP (>3D BREACH, PP)", f"=Hypothesis_Tests!G{ht_start + 1}", DEC2_FMT, alert=True)
    _kpi_card(7, 7, "5-STAR RELATIVE DROP (%)", f"=Hypothesis_Tests!H{ht_start + 1}", DEC2_FMT, alert=True)
    _kpi_card(9, 7, "MANN-WHITNEY U / CHI2 P-VALUE", f"=Hypothesis_Tests!J{ht_start + 1}", SCI_FMT)

    # Row 10-11: Operational Lead Time KPIs
    _kpi_card(1, 10, "MEAN / MEDIAN DELIVERY (DAYS)", f"{k['mean_delivery_days']} / {k['median_delivery_days']}", "@")
    _kpi_card(3, 10, "CARRIER TRANSIT / HANDLING (DAYS)", f"{k['mean_carrier_transit_days']} / {k['mean_seller_handling_days']}", "@")
    _kpi_card(5, 10, "SELLER DISPATCH LATE RATE (%)", k["seller_dispatch_late_rate_pct"], DEC2_FMT)
    _kpi_card(7, 10, "FREIGHT-TO-GMV RATIO (%)", "=100*(SUM(Regional_SLA_Matrix!G5:G9)/SUM(Regional_SLA_Matrix!F5:F9))", DEC2_FMT)
    _kpi_card(9, 10, "TOP-20 SELLER AT-RISK SHARE (%)", metrics["seller_concentration"]["top_20_sellers_at_risk_rev_share_pct"], DEC2_FMT)

    # Compact Regional Summary Table directly on Dashboard (rows 14..20, cols A..G)
    ws_dash["A13"] = "Macro-Region Revenue Leakage Summary (Formula-Driven)"
    ws_dash["A13"].font = FONT_SECTION
    reg_headers = ["Macro-Region", "Evaluated Orders", "Severe Breaches (>3d)", "Breach Rate (%)", "Total Revenue (R$)", "At-Risk Revenue (R$)", "Share of Risk (%)"]
    for idx, h in enumerate(reg_headers, start=1):
        c = ws_dash.cell(row=14, column=idx, value=h)
        c.font = FONT_HEADER
        c.fill = SLATE_SUBHEADER
        c.alignment = Alignment(horizontal="center", vertical="center")
    for r_i in range(5, 10):
        dest_r = 10 + r_i
        ws_dash.cell(row=dest_r, column=1, value=f"=Regional_SLA_Matrix!A{r_i}").font = FONT_BODY
        c_ord = ws_dash.cell(row=dest_r, column=2, value=f"=Regional_SLA_Matrix!B{r_i}")
        c_br = ws_dash.cell(row=dest_r, column=3, value=f"=Regional_SLA_Matrix!D{r_i}")
        c_rt = ws_dash.cell(row=dest_r, column=4, value=f"=Regional_SLA_Matrix!K{r_i}")
        c_rev = ws_dash.cell(row=dest_r, column=5, value=f"=Regional_SLA_Matrix!E{r_i}")
        c_risk = ws_dash.cell(row=dest_r, column=6, value=f"=Regional_SLA_Matrix!I{r_i}")
        c_sh = ws_dash.cell(row=dest_r, column=7, value=f"=Regional_SLA_Matrix!L{r_i}")
        c_ord.number_format, c_br.number_format = INT_FMT, INT_FMT
        c_rt.number_format, c_sh.number_format = DEC2_FMT, DEC2_FMT
        c_rev.number_format, c_risk.number_format = BRL_FMT, BRL_FMT
        for col_k in range(1, 8):
            ws_dash.cell(row=dest_r, column=col_k).border = THIN_BORDER

    # Totals row 20
    ws_dash.cell(row=20, column=1, value="National Total").font = Font(name="Calibri", size=10, bold=True)
    ws_dash.cell(row=20, column=2, value="=SUM(B15:B19)").number_format = INT_FMT
    ws_dash.cell(row=20, column=3, value="=SUM(C15:C19)").number_format = INT_FMT
    ws_dash.cell(row=20, column=4, value="=100*C20/B20").number_format = DEC2_FMT
    ws_dash.cell(row=20, column=5, value="=SUM(E15:E19)").number_format = BRL_FMT
    ws_dash.cell(row=20, column=6, value="=SUM(F15:F19)").number_format = BRL_FMT
    ws_dash.cell(row=20, column=7, value="=SUM(G15:G19)").number_format = DEC2_FMT
    for col_k in range(1, 8):
        c = ws_dash.cell(row=20, column=col_k)
        c.font = Font(name="Calibri", size=10, bold=True)
        c.fill = KPI_CARD_BG
        c.border = THIN_BORDER

    # Set clean column widths on dashboard
    for c_i in range(1, 11):
        ws_dash.column_dimensions[get_column_letter(c_i)].width = 18

    # Chart 1: Top 10 States Severe Breach Revenue (BarChart) -> placed at A22
    c_states = BarChart()
    c_states.type = "bar"
    c_states.title = "Top 10 States by Severe Breach (>3d) At-Risk Revenue (R$)"
    c_states.y_axis.title = "State"
    c_states.x_axis.title = "At-Risk Revenue (BRL)"
    data_ref = Reference(ws_reg, min_col=10, min_row=st_hdr, max_row=st_hdr + 10)
    cats_ref = Reference(ws_reg, min_col=2, min_row=st_hdr + 1, max_row=st_hdr + 10)
    c_states.add_data(data_ref, titles_from_data=True)
    c_states.set_categories(cats_ref)
    c_states.legend = None
    c_states.width = 18
    c_states.height = 11
    ws_dash.add_chart(c_states, "A22")

    # Chart 2: Dose-Response 5-Star vs 1-Star Share across Delay Buckets -> placed at F22
    c_dose = BarChart()
    c_dose.type = "col"
    c_dose.title = "5-Star Collapse vs 1-Star Surge by Delivery Delay Bucket"
    c_dose.y_axis.title = "Review Share (%)"
    dose_data = Reference(ws_ht, min_col=4, max_col=5, min_row=dr_hdr, max_row=dr_end)
    dose_cats = Reference(ws_ht, min_col=1, min_row=dr_hdr + 1, max_row=dr_end)
    c_dose.add_data(dose_data, titles_from_data=True)
    c_dose.set_categories(dose_cats)
    c_dose.width = 18
    c_dose.height = 11
    ws_dash.add_chart(c_dose, "F22")

    # Chart 3: Monthly Severe Breach Rate (%) Trend -> placed at A44
    c_mon = LineChart()
    c_mon.title = "Monthly Severe SLA Breach Rate (>3d %)"
    c_mon.y_axis.title = "Severe Breach Rate (%)"
    mon_data = Reference(ws_mon, min_col=6, min_row=mon_hdr, max_row=mon_end)
    mon_cats = Reference(ws_mon, min_col=1, min_row=mon_hdr + 1, max_row=mon_end)
    c_mon.add_data(mon_data, titles_from_data=True)
    c_mon.set_categories(mon_cats)
    c_mon.width = 36
    c_mon.height = 10
    ws_dash.add_chart(c_mon, "A44")

    out_path = EXCEL_DIR / "Olist_SLA_Revenue_Leakage_KPIs.xlsx"
    wb.save(out_path)
    return out_path


if __name__ == "__main__":
    p = build_excel_workbook()
    print("Built Excel workbook:", p)
