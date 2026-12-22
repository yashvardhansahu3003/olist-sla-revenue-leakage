import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from src.config import REPORTS_DIR, TABLEAU_DATA_DIR, TABLEAU_DIR


def _build_twb_xml(data_prefix: str, metrics: dict) -> str:
    k = metrics["kpi_summary"]
    p = metrics["hypothesis_tests"]["primary"]

    workbook = ET.Element(
        "workbook",
        {
            "source-build": "2024.1.0 (20241.24.0312.1422)",
            "source-platform": "mac",
            "version": "18.1",
            "xmlns:user": "http://www.tableausoftware.com/xml/user",
        },
    )

    preferences = ET.SubElement(workbook, "preferences")
    ET.SubElement(preferences, "preference", {"name": "ui.encoding.shelf.height", "value": "24"})
    ET.SubElement(preferences, "preference", {"name": "ui.shelf.height", "value": "26"})

    datasources = ET.SubElement(workbook, "datasources")

    def _add_csv_datasource(ds_name: str, caption: str, filename: str, columns: list[tuple[str, str, str]]):
        ds = ET.SubElement(datasources, "datasource", {"caption": caption, "inline": "true", "name": ds_name, "version": "18.1"})
        conn = ET.SubElement(ds, "connection", {"class": "federated"})
        named_conns = ET.SubElement(conn, "named-connections")
        nc = ET.SubElement(named_conns, "named-connection", {"caption": filename, "name": f"textscan.{ds_name}"})
        ET.SubElement(
            nc,
            "connection",
            {
                "class": "textscan",
                "directory": data_prefix,
                "filename": filename,
                "password": "",
                "server": "",
            },
        )
        rel = ET.SubElement(
            conn,
            "relation",
            {
                "connection": f"textscan.{ds_name}",
                "name": filename,
                "table": f"[{filename}]",
                "type": "table",
            },
        )
        cols_node = ET.SubElement(rel, "columns", {"character-set": "UTF-8", "header": "yes", "locale": "en_US", "separator": ","})
        for idx, (col_name, dtype, _role) in enumerate(columns):
            ET.SubElement(cols_node, "column", {"datatype": dtype, "name": col_name, "ordinal": str(idx)})

        for col_name, dtype, role in columns:
            ET.SubElement(
                ds,
                "column",
                {
                    "datatype": dtype,
                    "name": f"[{col_name}]",
                    "role": role,
                    "type": "quantitative" if role == "measure" else "nominal",
                },
            )
        ET.SubElement(ds, "layout", {"dim-ordering": "alphabetic", "measure-ordering": "alphabetic", "show-structure": "true"})

    _add_csv_datasource(
        "federated.state_kpis",
        "Regional & State SLA KPIs",
        "agg_state_kpis.csv",
        [
            ("customer_region", "string", "dimension"),
            ("customer_state", "string", "dimension"),
            ("evaluated_orders", "integer", "measure"),
            ("total_revenue_brl", "real", "measure"),
            ("severe_breach_orders", "integer", "measure"),
            ("severe_breach_revenue_brl", "real", "measure"),
            ("severe_breach_rate_pct", "real", "measure"),
            ("on_time_rate_pct", "real", "measure"),
            ("five_star_non_breach_pct", "real", "measure"),
            ("five_star_severe_breach_pct", "real", "measure"),
            ("avg_delivery_days", "real", "measure"),
        ],
    )

    _add_csv_datasource(
        "federated.dose_response",
        "SLA Delay Dose-Response",
        "hypothesis_dose_response.csv",
        [
            ("delay_bucket", "string", "dimension"),
            ("orders", "integer", "measure"),
            ("share_of_orders_pct", "real", "measure"),
            ("five_star_share_pct", "real", "measure"),
            ("one_star_share_pct", "real", "measure"),
            ("mean_review_score", "real", "measure"),
            ("revenue_brl", "real", "measure"),
        ],
    )

    _add_csv_datasource(
        "federated.monthly_trends",
        "Monthly SLA & Revenue Trends",
        "agg_monthly_trends.csv",
        [
            ("purchase_month", "date", "dimension"),
            ("evaluated_orders", "integer", "measure"),
            ("total_revenue_brl", "real", "measure"),
            ("severe_breach_revenue_brl", "real", "measure"),
            ("on_time_rate_pct", "real", "measure"),
            ("severe_breach_rate_pct", "real", "measure"),
            ("avg_delivery_days", "real", "measure"),
            ("five_star_share_pct", "real", "measure"),
        ],
    )

    _add_csv_datasource(
        "federated.seller_risk",
        "Third-Party Seller SLA Risk",
        "agg_seller_risk.csv",
        [
            ("seller_id", "string", "dimension"),
            ("seller_state", "string", "dimension"),
            ("seller_region", "string", "dimension"),
            ("evaluated_orders", "integer", "measure"),
            ("severe_breach_orders", "integer", "measure"),
            ("severe_breach_rate_pct", "real", "measure"),
            ("at_risk_revenue_brl", "real", "measure"),
            ("cumulative_at_risk_rev_pct", "real", "measure"),
            ("risk_rank", "integer", "measure"),
        ],
    )

    worksheets = ET.SubElement(workbook, "worksheets")

    def _add_worksheet(name: str, ds_name: str, rows_field: str, cols_field: str, mark_type: str, color_field: str = None):
        ws = ET.SubElement(worksheets, "worksheet", {"name": name})
        table = ET.SubElement(ws, "table")
        view = ET.SubElement(table, "view")
        ds_refs = ET.SubElement(view, "datasources")
        ET.SubElement(ds_refs, "datasource", {"name": ds_name})
        ds_deps = ET.SubElement(view, "datasource-dependencies", {"datasource": ds_name})
        for f_name in {rows_field, cols_field, color_field} - {None}:
            clean = f_name.strip("[]")
            ET.SubElement(ds_deps, "column", {"name": f"[{clean}]"})
        ET.SubElement(view, "aggregation", {"value": "true"})
        panes = ET.SubElement(table, "panes")
        pane = ET.SubElement(panes, "pane")
        ET.SubElement(pane, "mark", {"class": mark_type})
        if color_field:
            encs = ET.SubElement(pane, "encodings")
            ET.SubElement(encs, "color", {"column": f"[{ds_name}].{color_field}"})
        ET.SubElement(table, "rows").text = f"[{ds_name}].{rows_field}"
        ET.SubElement(table, "cols").text = f"[{ds_name}].{cols_field}"

    _add_worksheet(
        "Regional At-Risk Revenue",
        "federated.state_kpis",
        "[none:customer_state:nk]",
        "[sum:severe_breach_revenue_brl:qk]",
        "Bar",
        "[none:customer_region:nk]",
    )
    _add_worksheet(
        "SLA Breach vs 5-Star Cliff",
        "federated.dose_response",
        "[sum:five_star_share_pct:qk]",
        "[none:delay_bucket:nk]",
        "Bar",
        "[sum:one_star_share_pct:qk]",
    )
    _add_worksheet(
        "Monthly SLA Breach Trend",
        "federated.monthly_trends",
        "[sum:severe_breach_rate_pct:qk]",
        "[tqr:purchase_month:ok]",
        "Line",
        "[sum:severe_breach_revenue_brl:qk]",
    )
    _add_worksheet(
        "Seller Risk Pareto",
        "federated.seller_risk",
        "[sum:at_risk_revenue_brl:qk]",
        "[none:seller_id:nk]",
        "Bar",
        "[none:seller_region:nk]",
    )

    dashboards = ET.SubElement(workbook, "dashboards")
    dash = ET.SubElement(dashboards, "dashboard", {"name": "Olist SLA & Revenue Leakage Executive Dashboard"})
    ET.SubElement(dash, "size", {"maxheight": "900", "maxwidth": "1400", "minheight": "900", "minwidth": "1400"})
    zones = ET.SubElement(dash, "zones")
    root_zone = ET.SubElement(zones, "zone", {"h": "100000", "id": "1", "type-v2": "layout-basic", "w": "100000", "x": "0", "y": "0"})
    banner = ET.SubElement(root_zone, "zone", {"h": "10000", "id": "2", "type-v2": "text", "w": "100000", "x": "0", "y": "0"})
    fmt = ET.SubElement(banner, "formatted-text")
    ET.SubElement(fmt, "run", {"bold": "true", "fontsize": "14"}).text = (
        f"Olist Marketplace SLA & Revenue Leakage | "
        f"R$ {k['severe_breach_at_risk_revenue_brl']:,.2f} At-Risk Revenue | "
        f"-{p['five_star_pp_drop']} pp 5-Star Drop (>3d Breach, p < 0.01)"
    )

    grid_zones = [
        ("3", "Regional At-Risk Revenue", "0", "10000", "50000", "45000"),
        ("4", "SLA Breach vs 5-Star Cliff", "50000", "10000", "50000", "45000"),
        ("5", "Monthly SLA Breach Trend", "0", "55000", "50000", "45000"),
        ("6", "Seller Risk Pareto", "50000", "55000", "50000", "45000"),
    ]
    for zid, wname, zx, zy, zw, zh in grid_zones:
        ET.SubElement(root_zone, "zone", {"h": zh, "id": zid, "name": wname, "w": zw, "x": zx, "y": zy})

    ET.indent(workbook, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(workbook, encoding="unicode")


def build_tableau_workbooks() -> tuple[Path, Path]:
    TABLEAU_DIR.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))

    twb_path = TABLEAU_DIR / "Olist_SLA_Revenue_Leakage.twb"
    twb_path.write_text(_build_twb_xml("data", metrics), encoding="utf-8")

    # Exclude raw-grain fact_orders_sla.csv from the packaged archive to keep it lightweight.
    twbx_path = TABLEAU_DIR / "Olist_SLA_Revenue_Leakage.twbx"
    twb_packaged_xml = _build_twb_xml("Data/tableau_data", metrics)
    with zipfile.ZipFile(twbx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Olist_SLA_Revenue_Leakage.twb", twb_packaged_xml)
        for csv_path in sorted(TABLEAU_DATA_DIR.glob("*.csv")):
            if csv_path.name == "fact_orders_sla.csv":
                continue
            zf.write(csv_path, arcname=f"Data/tableau_data/{csv_path.name}")

    return twb_path, twbx_path


if __name__ == "__main__":
    twb, twbx = build_tableau_workbooks()
    print(f"Built Tableau workbooks: {twb} and {twbx}")
