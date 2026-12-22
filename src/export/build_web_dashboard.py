import json
from pathlib import Path
import pandas as pd

from src.config import EXPORT_DIR, PROJECT_ROOT, REPORTS_DIR

DOCS_DIR = PROJECT_ROOT / "docs"


def build_web_dashboard(metrics: dict = None) -> Path:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    if metrics is None:
        metrics = json.loads((REPORTS_DIR / "metrics_summary.json").read_text(encoding="utf-8"))

    monthly_df = pd.read_csv(EXPORT_DIR / "agg_monthly_trends.csv")
    monthly_df = monthly_df.loc[monthly_df["evaluated_orders"] >= 100].copy()
    monthly_records = monthly_df.to_dict(orient="records")

    cat_df = pd.read_csv(EXPORT_DIR / "agg_category_kpis.csv").head(15)
    category_records = cat_df.to_dict(orient="records")

    dashboard_payload = {
        "kpi_summary": metrics["kpi_summary"],
        "macro_region_kpis": metrics["macro_region_kpis"],
        "all_states_kpis": metrics["all_states_kpis"],
        "top_risk_sellers": metrics["top_risk_sellers"],
        "seller_concentration": metrics["seller_concentration"],
        "top_risk_categories": category_records,
        "monthly_trends": monthly_records,
        "hypothesis_tests": metrics["hypothesis_tests"],
        "data_quality_anomalies": metrics["data_quality_anomalies"],
    }

    payload_json = json.dumps(dashboard_payload)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Olist Marketplace SLA &amp; Revenue Leakage Analytics</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --navy: #0f172a;
      --slate: #475569;
      --muted: #64748b;
      --blue: #1d4ed8;
      --blue-soft: #eff6ff;
      --red: #dc2626;
      --red-soft: #fef2f2;
      --green: #059669;
      --green-soft: #ecfdf5;
      --amber: #d97706;
      --radius: 12px;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--navy);
      line-height: 1.5;
    }}
    header {{
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
      color: #ffffff;
      padding: 28px 24px 24px;
      border-bottom: 4px solid #3b82f6;
    }}
    .container {{ max-width: 1280px; margin: 0 auto; }}
    .header-top {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 16px;
    }}
    h1 {{ font-size: 1.65rem; font-weight: 700; letter-spacing: -0.02em; }}
    .subtitle {{ color: #cbd5e1; font-size: 0.92rem; margin-top: 6px; max-width: 820px; }}
    .header-links {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 6px;
      padding: 8px 14px; border-radius: 8px; text-decoration: none;
      font-size: 0.85rem; font-weight: 600; transition: opacity .15s;
    }}
    .btn:hover {{ opacity: 0.9; }}
    .btn-primary {{ background: #3b82f6; color: #fff; }}
    .btn-outline {{ background: rgba(255,255,255,0.12); color: #fff; border: 1px solid rgba(255,255,255,0.28); }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
    .badge {{
      background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.2);
      color: #e2e8f0; padding: 3px 10px; border-radius: 999px; font-size: 0.76rem; font-weight: 600;
    }}
    main {{ padding: 24px; }}
    .filter-bar {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 12px 16px; margin-bottom: 20px;
    }}
    .pill-group {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pill {{
      border: 1px solid var(--border); background: #fff; color: var(--slate);
      padding: 6px 14px; border-radius: 999px; font-size: 0.83rem; font-weight: 600;
      cursor: pointer; transition: all .15s;
    }}
    .pill:hover {{ border-color: var(--blue); color: var(--blue); }}
    .pill.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px; margin-bottom: 22px;
    }}
    .kpi-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 16px 18px; position: relative;
    }}
    .kpi-card.alert {{ border-left: 4px solid var(--red); background: linear-gradient(180deg, #fff 0%, var(--red-soft) 100%); }}
    .kpi-card.good {{ border-left: 4px solid var(--green); }}
    .kpi-label {{ font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
    .kpi-value {{ font-size: 1.55rem; font-weight: 800; margin-top: 6px; color: var(--navy); }}
    .kpi-card.alert .kpi-value {{ color: var(--red); }}
    .kpi-sub {{ font-size: 0.8rem; color: var(--slate); margin-top: 4px; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; margin-bottom: 20px; }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 18px 20px; margin-bottom: 20px;
    }}
    .panel-header {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }}
    .panel-title {{ font-size: 1.02rem; font-weight: 700; color: var(--navy); }}
    .panel-note {{ font-size: 0.8rem; color: var(--muted); }}
    .svg-wrap {{ width: 100%; overflow-x: auto; }}
    svg {{ display: block; width: 100%; height: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
    th, td {{ padding: 9px 10px; text-align: left; border-bottom: 1px solid var(--border); }}
    th {{ background: #f1f5f9; color: var(--slate); font-weight: 700; font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.03em; position: sticky; top: 0; }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    tr:hover td {{ background: #f8fafc; }}
    .table-scroll {{ max-height: 360px; overflow-y: auto; border: 1px solid var(--border); border-radius: 8px; }}
    .search-input {{
      padding: 6px 12px; border: 1px solid var(--border); border-radius: 8px; font-size: 0.84rem; min-width: 220px;
    }}
    .tag {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; }}
    .tag-red {{ background: var(--red-soft); color: var(--red); }}
    .tag-green {{ background: var(--green-soft); color: var(--green); }}
    .tag-blue {{ background: var(--blue-soft); color: var(--blue); }}
    .tooltip {{
      position: fixed; pointer-events: none; background: rgba(15,23,42,0.95); color: #fff;
      padding: 8px 11px; border-radius: 8px; font-size: 0.78rem; z-index: 999; display: none;
      box-shadow: 0 8px 20px rgba(0,0,0,0.25);
    }}
    footer {{ text-align: center; color: var(--muted); font-size: 0.82rem; padding: 18px 24px 36px; }}
    @media (max-width: 600px) {{
      .grid-2 {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div id="tooltip" class="tooltip"></div>
  <header>
    <div class="container">
      <div class="header-top">
        <div>
          <h1>Olist Marketplace SLA &amp; Revenue Leakage Analytics</h1>
          <p class="subtitle">
            Normalized PostgreSQL 16 warehouse across 9 Brazilian e-commerce tables (99,441 orders, R$ 16.01M payment volume),
            SciPy Mann-Whitney U &amp; Chi-Square hypothesis testing, and regional revenue exposure tracking.
          </p>
        </div>
        <div class="header-links">
          <a class="btn btn-primary" href="https://github.com/yashvardhansahu3003/olist-sla-revenue-leakage" target="_blank" rel="noopener">GitHub Repository</a>
          <a class="btn btn-outline" href="https://github.com/yashvardhansahu3003/olist-sla-revenue-leakage/blob/main/reports/executive_summary.md" target="_blank" rel="noopener">Executive Report</a>
        </div>
      </div>
      <div class="badges">
        <span class="badge">PostgreSQL 16 (3NF + Window Functions)</span>
        <span class="badge">SciPy Mann-Whitney U &amp; Chi-Square (p &lt; 0.01)</span>
        <span class="badge">15 Logistics KPIs</span>
        <span class="badge">Excel Power Query &amp; Tableau Public Ready</span>
      </div>
    </div>
  </header>

  <main class="container">
    <div class="filter-bar">
      <div>
        <strong style="font-size:0.85rem;color:var(--slate);margin-right:8px;">Filter Macro-Region:</strong>
        <span id="region-pills" class="pill-group" style="display:inline-flex;"></span>
      </div>
      <div id="active-scope-note" class="panel-note">Showing National Marketplace (All 27 States)</div>
    </div>

    <section id="kpi-grid" class="kpi-grid"></section>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">SLA Delay Dose-Response Cliff (n = 95,824 Reviewed Orders)</div>
          <div class="panel-note">5-star share drops -51.94 pp (-84.21% relative) past +3 days</div>
        </div>
        <div id="chart-dose" class="svg-wrap"></div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">State At-Risk Revenue (&gt;3d Severe SLA Breach, R$)</div>
          <div id="state-chart-note" class="panel-note">Top states in selected region</div>
        </div>
        <div id="chart-states" class="svg-wrap"></div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-title">Monthly Severe SLA Breach Rate (%) &amp; Exposed Revenue (R$)</div>
        <div class="panel-note">Nov 2017 Black Friday &amp; Q1 2018 carrier disruptions</div>
      </div>
      <div id="chart-monthly" class="svg-wrap"></div>
    </div>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">State SLA &amp; Revenue Leakage Matrix</div>
          <input id="state-search" class="search-input" type="text" placeholder="Filter state code (e.g. RJ, SP, BA)..." />
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>State</th><th>Region</th><th class="num">Orders</th><th class="num">On-Time %</th>
                <th class="num">Breach &gt;3d %</th><th class="num">5-Star Drop</th><th class="num">At-Risk Rev (R$)</th>
              </tr>
            </thead>
            <tbody id="state-tbody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">Top Third-Party Sellers Driving SLA Risk (26.22% in Top 20)</div>
          <input id="seller-search" class="search-input" type="text" placeholder="Filter seller ID or state..." />
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Rank</th><th>Seller</th><th>State</th><th class="num">Orders</th>
                <th class="num">Breach %</th><th class="num">At-Risk (R$)</th><th class="num">Cum. %</th>
              </tr>
            </thead>
            <tbody id="seller-tbody"></tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">SciPy Hypothesis Testing Summary</div>
          <div class="panel-note">Mann-Whitney U (ordinal 1-5) &amp; Chi-Square (2x2)</div>
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Cohort Comparison</th><th class="num">n</th><th class="num">&lt;=3d 5★</th>
                <th class="num">&gt;3d 5★</th><th class="num">Drop (pp)</th><th class="num">Chi²</th><th class="num">p-value</th>
              </tr>
            </thead>
            <tbody id="ht-tbody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-header">
          <div class="panel-title">PostgreSQL Data Quality Audit Log</div>
          <div class="panel-note">Anomalies resolved cleanly without revenue fan-out</div>
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr><th>Anomaly Code</th><th class="num">Rows</th><th>Resolution Rule</th></tr>
            </thead>
            <tbody id="dq-tbody"></tbody>
          </table>
        </div>
      </div>
    </div>
  </main>

  <footer>
    Olist Marketplace SLA &amp; Revenue Leakage Analytics &middot; Verified on 99,441 PostgreSQL orders &middot;
    <a href="https://olist.dihh.in" style="color:var(--blue);text-decoration:none;">olist.dihh.in</a>
  </footer>

  <script>
    const DATA = {payload_json};

    const fmtInt = n => Number(n).toLocaleString("en-US");
    const fmtBRL = n => "R$ " + Number(n).toLocaleString("en-US", {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
    const fmtPct = n => Number(n).toFixed(2) + "%";

    const tooltip = document.getElementById("tooltip");
    function showTip(evt, html) {{
      tooltip.innerHTML = html;
      tooltip.style.display = "block";
      tooltip.style.left = Math.min(evt.clientX + 14, window.innerWidth - 260) + "px";
      tooltip.style.top = Math.min(evt.clientY + 14, window.innerHeight - 100) + "px";
    }}
    function hideTip() {{ tooltip.style.display = "none"; }}

    let selectedRegion = "All";

    function renderRegionPills() {{
      const regions = ["All", ...DATA.macro_region_kpis.map(r => r.customer_region)];
      const wrap = document.getElementById("region-pills");
      wrap.innerHTML = regions.map(r =>
        `<button class="pill ${{r === selectedRegion ? 'active' : ''}}" data-region="${{r}}">${{r === 'All' ? 'All Regions' : r}}</button>`
      ).join("");
      wrap.querySelectorAll(".pill").forEach(btn => {{
        btn.addEventListener("click", () => {{
          selectedRegion = btn.dataset.region;
          renderAll();
        }});
      }});
    }}

    function renderKPIs() {{
      const k = DATA.kpi_summary;
      const p = DATA.hypothesis_tests.primary;
      const grid = document.getElementById("kpi-grid");

      if (selectedRegion === "All") {{
        document.getElementById("active-scope-note").textContent = "Showing National Marketplace (All 27 States)";
        grid.innerHTML = `
          <div class="kpi-card"><div class="kpi-label">Total Marketplace Orders</div><div class="kpi-value">${{fmtInt(k.total_orders)}}</div><div class="kpi-sub">${{fmtInt(k.sla_evaluated_orders)}} SLA-evaluated delivered</div></div>
          <div class="kpi-card good"><div class="kpi-label">On-Time Delivery Rate</div><div class="kpi-value">${{fmtPct(k.on_time_delivery_rate_pct)}}</div><div class="kpi-sub">Mean ${{k.mean_delivery_days}}d | Median ${{k.median_delivery_days}}d</div></div>
          <div class="kpi-card alert"><div class="kpi-label">At-Risk Revenue (&gt;3d Breach)</div><div class="kpi-value">${{fmtBRL(k.severe_breach_at_risk_revenue_brl)}}</div><div class="kpi-sub">${{fmtBRL(k.any_late_exposed_revenue_brl)}} across all late (&gt;0d)</div></div>
          <div class="kpi-card alert"><div class="kpi-label">5-Star Review Share Drop</div><div class="kpi-value">-${{p.five_star_pp_drop}} pp</div><div class="kpi-sub">${{p.control_five_star_pct}}% &rarr; ${{p.breach_five_star_pct}}% (-${{p.five_star_relative_drop_pct}}% relative)</div></div>
          <div class="kpi-card"><div class="kpi-label">Mann-Whitney U &amp; Chi-Square</div><div class="kpi-value">p &lt; 0.01</div><div class="kpi-sub">&chi;&sup2; = ${{fmtInt(Math.round(p.chi2_2x2))}} | Cram&eacute;r's V = ${{p.cramers_v_2x2}}</div></div>
          <div class="kpi-card"><div class="kpi-label">Severe SLA Breach Rate</div><div class="kpi-value">${{fmtPct(k.severe_sla_breach_rate_pct)}}</div><div class="kpi-sub">Seller late dispatch: ${{fmtPct(k.seller_dispatch_late_rate_pct)}}</div></div>
          <div class="kpi-card"><div class="kpi-label">Freight-to-GMV Ratio</div><div class="kpi-value">${{fmtPct(k.freight_to_gmv_pct)}}</div><div class="kpi-sub">Cross-region orders: ${{fmtPct(k.cross_region_share_pct)}}</div></div>
          <div class="kpi-card"><div class="kpi-label">Top-20 Seller Risk Share</div><div class="kpi-value">${{fmtPct(DATA.seller_concentration.top_20_sellers_at_risk_rev_share_pct)}}</div><div class="kpi-sub">Across ${{fmtInt(DATA.seller_concentration.sellers_with_ge_10_orders)}} sellers (&ge;10 orders)</div></div>
        `;
      }} else {{
        const reg = DATA.macro_region_kpis.find(r => r.customer_region === selectedRegion);
        const rTest = DATA.hypothesis_tests.regional_tests.find(r => r.customer_region === selectedRegion);
        const states = DATA.all_states_kpis.filter(s => s.customer_region === selectedRegion);
        document.getElementById("active-scope-note").textContent = `Filtered to ${{selectedRegion}} (${{states.length}} States)`;
        grid.innerHTML = `
          <div class="kpi-card"><div class="kpi-label">${{selectedRegion}} Evaluated Orders</div><div class="kpi-value">${{fmtInt(reg.evaluated_orders)}}</div><div class="kpi-sub">${{fmtInt(reg.severe_breach_orders)}} severe breaches (&gt;3d)</div></div>
          <div class="kpi-card"><div class="kpi-label">${{selectedRegion}} Total Revenue</div><div class="kpi-value">${{fmtBRL(reg.total_revenue_brl)}}</div><div class="kpi-sub">Delivered SLA-evaluated volume</div></div>
          <div class="kpi-card alert"><div class="kpi-label">${{selectedRegion}} At-Risk Revenue (&gt;3d)</div><div class="kpi-value">${{fmtBRL(reg.severe_breach_revenue_brl)}}</div><div class="kpi-sub">${{reg.share_of_national_at_risk_rev_pct}}% of national exposure</div></div>
          <div class="kpi-card alert"><div class="kpi-label">${{selectedRegion}} Severe Breach Rate</div><div class="kpi-value">${{fmtPct(reg.severe_breach_rate_pct)}}</div><div class="kpi-sub">National avg: ${{fmtPct(k.severe_sla_breach_rate_pct)}}</div></div>
          <div class="kpi-card alert"><div class="kpi-label">${{selectedRegion}} 5-Star Drop</div><div class="kpi-value">-${{rTest.five_star_pp_drop}} pp</div><div class="kpi-sub">${{rTest.control_five_star_pct}}% &rarr; ${{rTest.breach_five_star_pct}}% (-${{rTest.five_star_relative_drop_pct}}% rel.)</div></div>
          <div class="kpi-card"><div class="kpi-label">Regional Chi-Square / MWU</div><div class="kpi-value">p &lt; 0.01</div><div class="kpi-sub">&chi;&sup2; = ${{rTest.chi2_2x2.toFixed(1)}} | Rank-bis. r = ${{rTest.rank_biserial_r}}</div></div>
        `;
      }}
    }}

    function renderDoseChart() {{
      const rows = DATA.hypothesis_tests.dose_response;
      const W = 620, H = 290, padL = 44, padR = 16, padT = 22, padB = 56;
      const cw = W - padL - padR, ch = H - padT - padB;
      const step = cw / rows.length, bw = step * 0.34;
      const yPos = v => padT + ch - (v / 80) * ch;

      let svg = `<svg viewBox="0 0 ${{W}} ${{H}}">`;
      [0, 20, 40, 60, 80].forEach(t => {{
        const y = yPos(t);
        svg += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#e2e8f0" stroke-dasharray="3 3"/>`;
        svg += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" font-size="11" fill="#64748b">${{t}}%</text>`;
      }});

      const splitX = padL + 3 * step;
      svg += `<line x1="${{splitX}}" y1="${{padT}}" x2="${{splitX}}" y2="${{padT + ch}}" stroke="#0f172a" stroke-width="1.5" stroke-dasharray="5 4"/>`;
      svg += `<text x="${{splitX + 6}}" y="${{padT + 12}}" font-size="10.5" font-weight="700" fill="#0f172a">&gt;3d Severe Breach</text>`;

      rows.forEach((r, i) => {{
        const cx = padL + i * step + step / 2;
        const y5 = yPos(r.five_star_share_pct), h5 = padT + ch - y5;
        const y1 = yPos(r.one_star_share_pct), h1 = padT + ch - y1;
        const tip = `<strong>${{r.delay_bucket}}</strong><br>Orders: ${{fmtInt(r.orders)}} (${{r.share_of_orders_pct}}%)<br>5-Star: ${{r.five_star_share_pct}}% | 1-Star: ${{r.one_star_share_pct}}%<br>Mean Score: ${{r.mean_review_score}}`;

        svg += `<rect class="tip-bar" data-tip="${{tip.replace(/"/g, '&quot;')}}" x="${{cx - bw - 1}}" y="${{y5}}" width="${{bw}}" height="${{h5}}" rx="3" fill="#1d4ed8"/>`;
        svg += `<text x="${{cx - bw/2 - 1}}" y="${{y5 - 5}}" text-anchor="middle" font-size="10" font-weight="700" fill="#1d4ed8">${{r.five_star_share_pct.toFixed(0)}}%</text>`;
        svg += `<rect class="tip-bar" data-tip="${{tip.replace(/"/g, '&quot;')}}" x="${{cx + 1}}" y="${{y1}}" width="${{bw}}" height="${{h1}}" rx="3" fill="#dc2626"/>`;
        svg += `<text x="${{cx + bw/2 + 1}}" y="${{y1 - 5}}" text-anchor="middle" font-size="10" font-weight="700" fill="#dc2626">${{r.one_star_share_pct.toFixed(0)}}%</text>`;
        svg += `<text x="${{cx}}" y="${{padT + ch + 18}}" text-anchor="middle" font-size="10" fill="#475569">${{r.delay_bucket.replace('Severe ', '').replace('Extreme ', '')}}</text>`;
      }});

      svg += `<rect x="${{padL}}" y="4" width="10" height="10" rx="2" fill="#1d4ed8"/><text x="${{padL + 14}}" y="13" font-size="11" font-weight="600" fill="#0f172a">5-Star %</text>`;
      svg += `<rect x="${{padL + 84}}" y="4" width="10" height="10" rx="2" fill="#dc2626"/><text x="${{padL + 98}}" y="13" font-size="11" font-weight="600" fill="#0f172a">1-Star %</text>`;
      svg += `</svg>`;
      document.getElementById("chart-dose").innerHTML = svg;
    }}

    function renderStateChart() {{
      const rows = (selectedRegion === "All"
        ? DATA.all_states_kpis
        : DATA.all_states_kpis.filter(s => s.customer_region === selectedRegion)
      ).slice(0, 10);

      document.getElementById("state-chart-note").textContent =
        selectedRegion === "All" ? "Top 10 states nationally" : `All ${{rows.length}} states in ${{selectedRegion}}`;

      const W = 620, H = 290, padL = 42, padR = 135, padT = 14, padB = 24;
      const ch = H - padT - padB, cw = W - padL - padR;
      const maxRev = Math.max(...rows.map(r => r.severe_breach_revenue_brl), 1);
      const rowH = ch / rows.length, bh = Math.min(rowH * 0.68, 22);
      const colors = {{ Southeast: "#1d4ed8", Northeast: "#ea580c", South: "#059669", "Center-West": "#7c3aed", North: "#d97706" }};

      let svg = `<svg viewBox="0 0 ${{W}} ${{H}}">`;
      rows.forEach((r, i) => {{
        const y = padT + i * rowH + (rowH - bh) / 2;
        const w = (r.severe_breach_revenue_brl / maxRev) * cw;
        const col = colors[r.customer_region] || "#334155";
        const tip = `<strong>${{r.customer_state}} (${{r.customer_region}})</strong><br>At-Risk Rev: ${{fmtBRL(r.severe_breach_revenue_brl)}}<br>Breach Rate: ${{r.severe_breach_rate_pct}}% (${{fmtInt(r.severe_breach_orders)}} orders)<br>5-Star: ${{r.five_star_non_breach_pct}}% &rarr; ${{r.five_star_severe_breach_pct}}%`;
        svg += `<text x="${{padL - 8}}" y="${{y + bh/2 + 4}}" text-anchor="end" font-size="11.5" font-weight="700" fill="#0f172a">${{r.customer_state}}</text>`;
        svg += `<rect class="tip-bar" data-tip="${{tip.replace(/"/g, '&quot;')}}" x="${{padL}}" y="${{y}}" width="${{Math.max(w, 3)}}" height="${{bh}}" rx="3" fill="${{col}}"/>`;
        svg += `<text x="${{padL + w + 6}}" y="${{y + bh/2 + 4}}" font-size="10.5" fill="#334155">${{fmtBRL(r.severe_breach_revenue_brl)}} (${{r.severe_breach_rate_pct}}%)</text>`;
      }});
      svg += `</svg>`;
      document.getElementById("chart-states").innerHTML = svg;
    }}

    function renderMonthlyChart() {{
      const rows = DATA.monthly_trends;
      const W = 1200, H = 260, padL = 62, padR = 56, padT = 22, padB = 40;
      const cw = W - padL - padR, ch = H - padT - padB;
      const maxRev = Math.max(...rows.map(r => r.severe_breach_revenue_brl), 1);
      const maxRate = Math.max(...rows.map(r => r.severe_breach_rate_pct), 16);
      const step = cw / rows.length, bw = step * 0.56;

      let svg = `<svg viewBox="0 0 ${{W}} ${{H}}">`;
      [0, 0.25, 0.5, 0.75, 1].forEach(f => {{
        const y = padT + ch - f * ch;
        svg += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#e2e8f0" stroke-dasharray="3 3"/>`;
        svg += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" font-size="10.5" fill="#1d4ed8">R$ ${{Math.round((f * maxRev) / 1000)}}k</text>`;
        svg += `<text x="${{W - padR + 8}}" y="${{y + 4}}" text-anchor="start" font-size="10.5" fill="#dc2626">${{(f * maxRate).toFixed(1)}}%</text>`;
      }});

      let linePts = [];
      rows.forEach((r, i) => {{
        const cx = padL + i * step + step / 2;
        const barH = (r.severe_breach_revenue_brl / maxRev) * ch;
        const yBar = padT + ch - barH;
        const yLine = padT + ch - (r.severe_breach_rate_pct / maxRate) * ch;
        linePts.push(`${{cx}},${{yLine}}`);
        const ym = String(r.purchase_month).slice(0, 7);
        const tip = `<strong>${{ym}}</strong><br>Orders: ${{fmtInt(r.evaluated_orders)}}<br>Breach Rate: ${{r.severe_breach_rate_pct}}%<br>At-Risk Rev: ${{fmtBRL(r.severe_breach_revenue_brl)}}`;

        svg += `<rect class="tip-bar" data-tip="${{tip.replace(/"/g, '&quot;')}}" x="${{cx - bw/2}}" y="${{yBar}}" width="${{bw}}" height="${{barH}}" rx="2" fill="#93c5fd"/>`;
        if (i % 2 === 0) {{
          svg += `<text x="${{cx}}" y="${{padT + ch + 18}}" text-anchor="middle" font-size="10" fill="#475569">${{ym}}</text>`;
        }}
      }});

      svg += `<polyline fill="none" stroke="#dc2626" stroke-width="2.5" points="${{linePts.join(' ')}}"/>`;
      rows.forEach((r, i) => {{
        const cx = padL + i * step + step / 2;
        const yLine = padT + ch - (r.severe_breach_rate_pct / maxRate) * ch;
        const ym = String(r.purchase_month).slice(0, 7);
        const tip = `<strong>${{ym}}</strong><br>Breach Rate: ${{r.severe_breach_rate_pct}}%<br>At-Risk Rev: ${{fmtBRL(r.severe_breach_revenue_brl)}}`;
        svg += `<circle class="tip-bar" data-tip="${{tip.replace(/"/g, '&quot;')}}" cx="${{cx}}" cy="${{yLine}}" r="4" fill="#dc2626" stroke="#fff" stroke-width="1.2"/>`;
      }});
      svg += `</svg>`;
      document.getElementById("chart-monthly").innerHTML = svg;
    }}

    function renderTables() {{
      const stateFilter = document.getElementById("state-search").value.trim().toUpperCase();
      const states = DATA.all_states_kpis.filter(s =>
        (selectedRegion === "All" || s.customer_region === selectedRegion) &&
        (!stateFilter || s.customer_state.includes(stateFilter) || s.customer_region.toUpperCase().includes(stateFilter))
      );
      document.getElementById("state-tbody").innerHTML = states.map(s => {{
        const drop = (s.five_star_non_breach_pct - s.five_star_severe_breach_pct).toFixed(1);
        return `<tr>
          <td><strong>${{s.customer_state}}</strong></td>
          <td>${{s.customer_region}}</td>
          <td class="num">${{fmtInt(s.evaluated_orders)}}</td>
          <td class="num">${{s.on_time_rate_pct.toFixed(1)}}%</td>
          <td class="num"><span class="tag ${{s.severe_breach_rate_pct >= 8 ? 'tag-red' : 'tag-blue'}}">${{s.severe_breach_rate_pct.toFixed(2)}}%</span></td>
          <td class="num">-${{drop}} pp</td>
          <td class="num"><strong>${{fmtBRL(s.severe_breach_revenue_brl)}}</strong></td>
        </tr>`;
      }}).join("");

      const sellerFilter = document.getElementById("seller-search").value.trim().toLowerCase();
      const sellers = DATA.top_risk_sellers.filter(s =>
        (selectedRegion === "All" || s.seller_region === selectedRegion) &&
        (!sellerFilter || s.seller_id.toLowerCase().includes(sellerFilter) || s.seller_state.toLowerCase().includes(sellerFilter))
      );
      document.getElementById("seller-tbody").innerHTML = sellers.map(s => `<tr>
        <td>#${{s.risk_rank}}</td>
        <td><code>${{s.seller_id.slice(0, 10)}}&hellip;</code></td>
        <td>${{s.seller_state}}</td>
        <td class="num">${{fmtInt(s.evaluated_orders)}}</td>
        <td class="num"><span class="tag tag-red">${{s.severe_breach_rate_pct.toFixed(1)}}%</span></td>
        <td class="num"><strong>${{fmtBRL(s.at_risk_revenue_brl)}}</strong></td>
        <td class="num">${{s.cumulative_at_risk_rev_pct.toFixed(1)}}%</td>
      </tr>`).join("");
    }}

    function renderStaticTables() {{
      const htRows = [
        DATA.hypothesis_tests.primary,
        DATA.hypothesis_tests.sensitivity_strict_ontime,
        DATA.hypothesis_tests.sensitivity_continuous_ts,
        ...DATA.hypothesis_tests.regional_tests,
      ];
      document.getElementById("ht-tbody").innerHTML = htRows.map(r => `<tr>
        <td>${{r.comparison}}</td>
        <td class="num">${{fmtInt(r.n_total)}}</td>
        <td class="num">${{r.control_five_star_pct.toFixed(2)}}%</td>
        <td class="num">${{r.breach_five_star_pct.toFixed(2)}}%</td>
        <td class="num"><span class="tag tag-red">-${{r.five_star_pp_drop.toFixed(2)}} pp</span></td>
        <td class="num">${{fmtInt(Math.round(r.chi2_2x2))}}</td>
        <td class="num"><span class="tag tag-green">${{r.chi2_2x2_p_value < 0.001 ? '&lt; 0.001' : r.chi2_2x2_p_value.toExponential(2)}}</span></td>
      </tr>`).join("");

      document.getElementById("dq-tbody").innerHTML = DATA.data_quality_anomalies.map(a => `<tr>
        <td><code>${{a.anomaly_code}}</code></td>
        <td class="num">${{fmtInt(a.affected_rows)}}</td>
        <td>${{a.resolution_rule}}</td>
      </tr>`).join("");
    }}

    function bindTooltips() {{
      document.querySelectorAll(".tip-bar").forEach(el => {{
        el.addEventListener("mousemove", evt => showTip(evt, el.dataset.tip));
        el.addEventListener("mouseleave", hideTip);
      }});
    }}

    function renderAll() {{
      renderRegionPills();
      renderKPIs();
      renderDoseChart();
      renderStateChart();
      renderMonthlyChart();
      renderTables();
      bindTooltips();
    }}

    document.getElementById("state-search").addEventListener("input", renderTables);
    document.getElementById("seller-search").addEventListener("input", renderTables);
    renderStaticTables();
    renderAll();
  </script>
</body>
</html>
"""

    out_path = DOCS_DIR / "index.html"
    out_path.write_text(html, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = build_web_dashboard()
    print(f"Built web dashboard: {p}")
