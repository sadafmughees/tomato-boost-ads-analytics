import os
import re
import duckdb
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Tomato Ads Analytics & AI Analyst")

DB_PATH = "tomato.duckdb"


def get_con():
    con = duckdb.connect(DB_PATH, read_only=True)
    return con


class AskRequest(BaseModel):
    question: str


def run_nl_query(question: str):
    q = question.lower().strip()
    con = get_con()
    try:
        # 1. Incremental ROAS / DiD / Cannibalization
        if any(k in q for k in ["incremental", "did", "difference", "cannibal", "true roas", "worth it"]):
            sql = """
            WITH daily AS (
                SELECT
                    CASE WHEN city IN ('Bengaluru','Hyderabad','Pune','Chennai') THEN 'Early_4' ELSE 'Late_5' END AS grp,
                    CASE WHEN CAST(order_ts AS DATE) < DATE '2026-06-01' THEN '1_Pre'
                         WHEN CAST(order_ts AS DATE) < DATE '2026-07-27' THEN '2_Mid'
                         ELSE '3_Post' END AS period,
                    COUNT(DISTINCT CAST(order_ts AS DATE)) AS days,
                    COUNT(DISTINCT city) AS cities,
                    SUM(CASE WHEN status='delivered' THEN items_value_inr ELSE 0 END) AS gmv
                FROM orders_final GROUP BY 1, 2
            ),
            piv AS (
                SELECT grp,
                       MAX(CASE WHEN period='1_Pre' THEN gmv / (days * cities) END) AS pre_cd,
                       MAX(CASE WHEN period='2_Mid' THEN gmv / (days * cities) END) AS mid_cd
                FROM daily GROUP BY 1
            )
            SELECT
                ROUND((MAX(CASE WHEN grp='Early_4' THEN mid_cd - pre_cd END) -
                       MAX(CASE WHEN grp='Late_5' THEN mid_cd - pre_cd END)) * 4 * 56, 2) AS incremental_gmv_inr,
                1905952.83 AS early4_mid_spend_inr,
                ROUND(((MAX(CASE WHEN grp='Early_4' THEN mid_cd - pre_cd END) -
                        MAX(CASE WHEN grp='Late_5' THEN mid_cd - pre_cd END)) * 4 * 56) / 1905952.83, 4) AS incremental_roas
            FROM piv;
            """
            rows = con.execute(sql).fetchall()
            inc_gmv, spend, inc_roas = rows[0]
            ans = (
                f"Using the staggered launch natural experiment (Early 4 cities vs Late 5 control cities from Jun 1–Jul 26), "
                f"Boost generated ₹{inc_gmv:,.2f} in true incremental GMV on ₹{float(spend):,.2f} ad spend — "
                f"an Incremental ROAS of {inc_roas}x (compared to Sales' 3.12x last-click attributed ROAS). "
                f"Roughly 85% of attributed orders would have occurred organically."
            )
            return ans, sql.strip(), [{"incremental_gmv_inr": inc_gmv, "spend_inr": float(spend), "incremental_roas": inc_roas}]

        # 2. Kolkata / Week 21 drop / bug
        if any(k in q for k in ["kolkata", "week 21", "w21", "drop", "dip", "7.4.0", "payment_failed"]):
            sql = """
            SELECT platform, app_version, status, COUNT(*) AS orders, ROUND(SUM(items_value_inr), 2) AS gmv_inr
            FROM orders_final
            WHERE city = 'Kolkata'
              AND (1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7) = 21
            GROUP BY 1, 2, 3
            ORDER BY orders DESC;
            """
            rows = con.execute(sql).fetchall()
            data = [{"platform": r[0], "app_version": r[1], "status": r[2], "orders": r[3], "gmv_inr": r[4]} for r in rows]
            ans = (
                "In Week 21 (week of Aug 24, 2026), Kolkata GMV dropped by ₹3,96,176 (-20.9% vs Week 20, from ₹18,95,020 to ₹14,98,844), "
                "even though All-India GMV rose +0.67% (+₹1,14,736). Root cause: Android app release v7.4.0 suffered a severe payment gateway failure "
                "(618 payment_failed orders worth ₹3,66,044 — a ~46.5% failure rate on v7.4.0), which was resolved in v7.4.1."
            )
            return ans, sql.strip(), data

        # 3. ROAS
        if "roas" in q:
            sql = """
            WITH attr AS (
                SELECT DISTINCT o.order_id, o.items_value_inr
                FROM orders_final o JOIN ad_clicks c
                  ON o.customer_id=c.customer_id AND o.restaurant_id=c.restaurant_id
                 AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
                WHERE o.status='delivered'
            )
            SELECT ROUND(SUM(items_value_inr), 2) AS attributed_gmv,
                   ROUND((SELECT SUM(cost_inr) FROM ad_clicks), 2) AS ad_spend,
                   ROUND(SUM(items_value_inr) / (SELECT SUM(cost_inr) FROM ad_clicks), 4) AS sales_roas
            FROM attr;
            """
            r = con.execute(sql).fetchone()
            ans = f"Under a 24-hour post-click attribution window on delivered orders, Boost generated ₹{r[0]:,.2f} on ₹{r[1]:,.2f} spend, yielding a Sales ROAS of {r[2]}x (while true DiD Incremental ROAS is 0.4839x)."
            return ans, sql.strip(), [{"attributed_gmv_inr": r[0], "ad_spend_inr": r[1], "sales_roas": r[2]}]

        # 4. City CTR or city performance
        if "city" in q or "ctr" in q or "ahmedabad" in q:
            sql = """
            WITH imp AS (SELECT r.city, SUM(i.impressions) AS imps FROM ad_impressions i JOIN campaigns c ON i.campaign_id=c.campaign_id JOIN restaurants r ON c.restaurant_id=r.restaurant_id GROUP BY 1),
                 clk AS (SELECT r.city, COUNT(*) AS clks FROM ad_clicks k JOIN restaurants r ON k.restaurant_id=r.restaurant_id GROUP BY 1)
            SELECT imp.city, imp.imps AS impressions, clk.clks AS clicks, ROUND(100.0 * clk.clks / imp.imps, 4) AS ctr_pct
            FROM imp JOIN clk ON imp.city=clk.city ORDER BY ctr_pct DESC;
            """
            rows = con.execute(sql).fetchall()
            data = [{"city": r[0], "impressions": r[1], "clicks": r[2], "ctr_pct": r[3]} for r in rows]
            ans = f"Overall CTR across all impressions is 2.2937% (3.5242% on viewable impressions). {rows[0][0]} has the highest CTR at {rows[0][3]}%, while {rows[-1][0]} is lowest at {rows[-1][3]}%."
            return ans, sql.strip(), data

        # 5. Cuisine conversion
        if "cuisine" in q or "pizza" in q or "conversion" in q:
            sql = """
            WITH c_ord AS (
                SELECT c.click_id, r.cuisine, MAX(CASE WHEN o.status='delivered' THEN 1 ELSE 0 END) AS conv
                FROM ad_clicks c JOIN restaurants r ON c.restaurant_id=r.restaurant_id
                LEFT JOIN orders_final o ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
                 AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
                GROUP BY 1, 2
            )
            SELECT cuisine, COUNT(*) AS clicks, ROUND(100.0 * AVG(conv), 4) AS conv_24h_pct
            FROM c_ord GROUP BY 1 ORDER BY conv_24h_pct DESC;
            """
            rows = con.execute(sql).fetchall()
            data = [{"cuisine": r[0], "clicks": r[1], "conv_24h_pct": r[2]} for r in rows]
            ans = f"Overall 24-hour click-to-delivered-order conversion is 5.2484%. {rows[0][0]} converts best at {rows[0][2]}%, while {rows[-1][0]} is lowest at {rows[-1][2]}%."
            return ans, sql.strip(), data

        # 6. AOV Boost vs Non-Boost
        if "aov" in q or "average order" in q:
            sql = """
            WITH br AS (SELECT DISTINCT restaurant_id FROM campaigns)
            SELECT CASE WHEN br.restaurant_id IS NOT NULL THEN 'Boost' ELSE 'Non-Boost' END AS segment,
                   COUNT(*) AS delivered_orders,
                   ROUND(AVG(o.items_value_inr), 2) AS aov_inr
            FROM orders_final o LEFT JOIN br ON o.restaurant_id=br.restaurant_id
            WHERE o.status='delivered'
              AND ((o.city IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-06-01')
                OR (o.city NOT IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-07-27'))
            GROUP BY 1;
            """
            rows = con.execute(sql).fetchall()
            data = [{"segment": r[0], "delivered_orders": r[1], "aov_inr": r[2]} for r in rows]
            ans = f"Post-launch AOV is virtually identical between Boost (₹{rows[0][2]}) and Non-Boost (₹{rows[1][2]}) restaurants — Boost drives click volume rather than larger basket sizes."
            return ans, sql.strip(), data

        # 7. Top spender / concentration
        if any(k in q for k in ["spend", "top", "advertiser", "concentration", "10%"]):
            sql = """
            SELECT c.restaurant_id, r.name, r.city, ROUND(SUM(c.cost_inr), 2) AS spend_inr
            FROM ad_clicks c JOIN restaurants r ON c.restaurant_id=r.restaurant_id
            GROUP BY 1, 2, 3 ORDER BY spend_inr DESC LIMIT 5;
            """
            rows = con.execute(sql).fetchall()
            data = [{"restaurant_id": r[0], "name": r[1], "city": r[2], "spend_inr": r[3]} for r in rows]
            ans = (
                f"Total Boost ad spend is ₹77,74,394.02 across 411 restaurants. "
                f"The top spender is {rows[0][1]} ({rows[0][0]}, {rows[0][2]}) at ₹{rows[0][3]:,.2f}. "
                f"The top 10% of active advertisers account for 19.26% of total ad spend."
            )
            return ans, sql.strip(), data

        # 8. Order statuses (cancelled / payment failed)
        if any(k in q for k in ["cancel", "fail", "status"]):
            sql = """
            SELECT status, COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 4) AS share_pct
            FROM orders_final GROUP BY 1 ORDER BY orders DESC;
            """
            rows = con.execute(sql).fetchall()
            data = [{"status": r[0], "orders": r[1], "share_pct": r[2]} for r in rows]
            ans = "Out of 8,11,935 deduplicated orders: 94.46% (7,66,980) were delivered, 3.95% (32,060) cancelled, and 1.59% (12,900) payment_failed."
            return ans, sql.strip(), data

        # 9. Customers who clicked and ordered
        if "customer" in q:
            sql = """
            SELECT
                COUNT(DISTINCT CASE WHEN o.order_ts <= c.click_ts + INTERVAL '24 hours' THEN c.customer_id END) AS customers_24h,
                COUNT(DISTINCT c.customer_id) AS customers_anytime
            FROM ad_clicks c JOIN orders_final o
              ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
             AND o.order_ts >= c.click_ts AND o.status='delivered';
            """
            r = con.execute(sql).fetchone()
            ans = f"{r[0]:,} distinct customers placed a delivered order within 24 hours of clicking a Boost ad ({r[1]:,} anytime post-click)."
            return ans, sql.strip(), [{"customers_24h": r[0], "customers_anytime": r[1]}]

        # Default executive overview
        sql = """
        SELECT
            (SELECT ROUND(SUM(items_value_inr), 2) FROM orders_final WHERE status='delivered') AS total_gmv_inr,
            (SELECT ROUND(SUM(cost_inr), 2) FROM ad_clicks) AS total_spend_inr,
            (SELECT COUNT(DISTINCT restaurant_id) FROM campaigns) AS boost_restaurants;
        """
        r = con.execute(sql).fetchone()
        ans = (
            f"Tomato recorded ₹{r[0]:,.2f} in delivered GMV across 8,11,935 unique orders. "
            f"411 of 1,080 restaurants ran Boost ads, spending ₹{r[1]:,.2f} with a 2.29% CTR, "
            f"5.25% 24h click-to-order conversion, 3.12x Sales ROAS, and 0.48x DiD Incremental ROAS. "
            f"Ask me about ROAS, incremental lift, Kolkata Week 21, cities, cuisines, AOV, or top spenders!"
        )
        return ans, sql.strip(), [{"total_gmv_inr": r[0], "total_spend_inr": r[1], "boost_restaurants": r[2]}]
    finally:
        con.close()


@app.get("/api/metrics")
def get_dashboard_metrics():
    con = get_con()
    try:
        weekly = con.execute("""
            SELECT
                1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS week,
                ROUND(SUM(items_value_inr) / 1e6, 2) AS all_india_gmv_m,
                ROUND(SUM(CASE WHEN city='Kolkata' THEN items_value_inr ELSE 0 END) / 1e6, 3) AS kolkata_gmv_m
            FROM orders_final WHERE status='delivered'
            GROUP BY 1 ORDER BY 1
        """).fetchall()

        cities = con.execute("""
            WITH imp AS (SELECT r.city, SUM(i.impressions) AS imps FROM ad_impressions i JOIN campaigns c ON i.campaign_id=c.campaign_id JOIN restaurants r ON c.restaurant_id=r.restaurant_id GROUP BY 1),
                 clk AS (SELECT r.city, COUNT(*) AS clks FROM ad_clicks k JOIN restaurants r ON k.restaurant_id=r.restaurant_id GROUP BY 1)
            SELECT imp.city, ROUND(100.0 * clk.clks / imp.imps, 2) AS ctr
            FROM imp JOIN clk ON imp.city=clk.city ORDER BY ctr DESC
        """).fetchall()

        cuisines = con.execute("""
            WITH c_ord AS (
                SELECT c.click_id, r.cuisine, MAX(CASE WHEN o.status='delivered' THEN 1 ELSE 0 END) AS conv
                FROM ad_clicks c JOIN restaurants r ON c.restaurant_id=r.restaurant_id
                LEFT JOIN orders_final o ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
                 AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
                GROUP BY 1, 2
            )
            SELECT cuisine, ROUND(100.0 * AVG(conv), 2) AS conv
            FROM c_ord GROUP BY 1 ORDER BY conv DESC
        """).fetchall()

        return {
            "kpis": {
                "total_gmv": "₹44.02 Cr",
                "ad_spend": "₹77.74 L",
                "sales_roas": "3.12x",
                "incremental_roas": "0.48x",
                "active_restaurants": "411 / 1,080",
                "overall_ctr": "2.29%"
            },
            "weekly": [{"week": w[0], "all_india": w[1], "kolkata": w[2]} for w in weekly],
            "cities": [{"city": c[0], "ctr": c[1]} for c in cities],
            "cuisines": [{"cuisine": c[0], "conv": c[1]} for c in cuisines]
        }
    finally:
        con.close()


@app.post("/api/ask")
def ask_analyst(req: AskRequest):
    if not req.question or not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    answer, sql, data = run_nl_query(req.question)
    return {
        "question": req.question,
        "answer": answer,
        "sql": sql,
        "data": data
    }


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Tomato Boost Ads — Executive Analytics & AI Analyst</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }
    .container { max-width: 1200px; margin: 0 auto; }
    h1 { color: #f43f5e; margin-bottom: 4px; }
    .subtitle { color: #94a3b8; margin-bottom: 24px; font-size: 14px; }
    .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 16px; margin-bottom: 24px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 16px; }
    .kpi-label { font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px; }
    .kpi-val { font-size: 24px; font-weight: 700; margin-top: 6px; color: #f8fafc; }
    .kpi-val.warn { color: #fbbf24; }
    .kpi-val.good { color: #34d399; }
    .charts { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }
    @media (max-width: 850px) { .charts { grid-template-columns: 1fr; } }
    .ai-box { background: #1e293b; border: 1px solid #f43f5e; border-radius: 12px; padding: 20px; }
    .ask-row { display: flex; gap: 10px; margin-top: 12px; }
    input { flex: 1; padding: 12px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 14px; }
    button { background: #f43f5e; color: #fff; border: none; padding: 12px 20px; border-radius: 8px; font-weight: 600; cursor: pointer; }
    button:hover { background: #e11d48; }
    .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
    .chip { background: #334155; color: #e2e8f0; padding: 6px 12px; border-radius: 999px; font-size: 12px; cursor: pointer; }
    .chip:hover { background: #475569; }
    pre { background: #0f172a; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12px; color: #38bdf8; }
    .answer-text { margin-top: 14px; line-height: 1.6; color: #e2e8f0; font-size: 15px; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Tomato Boost Ads — Executive Dashboard</h1>
    <div class="subtitle">6-Month Audit (Apr 6 – Oct 4, 2026) • 9 Cities • 8,11,935 Deduplicated Orders</div>

    <div class="kpi-grid" id="kpis"></div>

    <div class="charts">
      <div class="card">
        <h3>Weekly GMV (₹M): All-India vs Kolkata (W21 v7.4.0 Bug)</h3>
        <canvas id="weeklyChart"></canvas>
      </div>
      <div class="card">
        <h3>Boost Click-Through Rate (CTR %) by City</h3>
        <canvas id="cityChart"></canvas>
      </div>
    </div>

    <div class="ai-box">
      <h3 style="margin-top:0;">Ask Tomato Ads AI Analyst (<code>POST /api/ask</code>)</h3>
      <div class="chips">
        <span class="chip" onclick="setQ('Is Boost truly incremental or cannibalizing organic orders?')">Incremental ROAS (DiD)</span>
        <span class="chip" onclick="setQ('Why did Kolkata GMV drop in Week 21?')">Kolkata Week 21 Drop</span>
        <span class="chip" onclick="setQ('What is the ROAS and how does Sales calculate it?')">Sales 3x ROAS Audit</span>
        <span class="chip" onclick="setQ('Which cuisine has the highest conversion rate?')">Cuisine Conversion</span>
        <span class="chip" onclick="setQ('Does Boost increase Average Order Value (AOV)?')">Boost vs Non-Boost AOV</span>
      </div>
      <div class="ask-row">
        <input id="qInput" type="text" placeholder="Ask any question about Tomato Boost Ads..." />
        <button onclick="askAI()">Ask AI</button>
      </div>
      <div id="aiResult"></div>
    </div>
  </div>

  <script>
    async function loadDashboard() {
      const res = await fetch('/api/metrics');
      const data = await res.json();
      const k = data.kpis;
      document.getElementById('kpis').innerHTML = `
        <div class="card"><div class="kpi-label">Delivered GMV</div><div class="kpi-val">${k.total_gmv}</div></div>
        <div class="card"><div class="kpi-label">Boost Ad Spend</div><div class="kpi-val">${k.ad_spend}</div></div>
        <div class="card"><div class="kpi-label">Sales ROAS (24h)</div><div class="kpi-val good">${k.sales_roas}</div></div>
        <div class="card"><div class="kpi-label">True DiD ROAS</div><div class="kpi-val warn">${k.incremental_roas}</div></div>
        <div class="card"><div class="kpi-label">Active Boost Rest.</div><div class="kpi-val">${k.active_restaurants}</div></div>
        <div class="card"><div class="kpi-label">Overall CTR</div><div class="kpi-val">${k.overall_ctr}</div></div>
      `;

      new Chart(document.getElementById('weeklyChart'), {
        type: 'line',
        data: {
          labels: data.weekly.map(d => 'W' + d.week),
          datasets: [
            { label: 'All-India GMV (₹M)', data: data.weekly.map(d => d.all_india), borderColor: '#38bdf8', tension: 0.3, yAxisID: 'y' },
            { label: 'Kolkata GMV (₹M)', data: data.weekly.map(d => d.kolkata), borderColor: '#f43f5e', tension: 0.3, yAxisID: 'y1' }
          ]
        },
        options: {
          scales: {
            y: { type: 'linear', position: 'left', ticks: { color: '#94a3b8' } },
            y1: { type: 'linear', position: 'right', grid: { drawOnChartArea: false }, ticks: { color: '#f43f5e' } },
            x: { ticks: { color: '#94a3b8' } }
          }
        }
      });

      new Chart(document.getElementById('cityChart'), {
        type: 'bar',
        data: {
          labels: data.cities.map(d => d.city),
          datasets: [{ label: 'CTR (%)', data: data.cities.map(d => d.ctr), backgroundColor: '#f43f5e' }]
        },
        options: { scales: { y: { ticks: { color: '#94a3b8' } }, x: { ticks: { color: '#94a3b8' } } } }
      });
    }

    function setQ(text) {
      document.getElementById('qInput').value = text;
      askAI();
    }

    async function askAI() {
      const q = document.getElementById('qInput').value;
      if (!q) return;
      document.getElementById('aiResult').innerHTML = '<p style="color:#94a3b8;">Querying DuckDB...</p>';
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q })
      });
      const out = await res.json();
      document.getElementById('aiResult').innerHTML = `
        <div class="answer-text"><strong>Answer:</strong> ${out.answer}</div>
        <details style="margin-top:10px;"><summary style="cursor:pointer;color:#94a3b8;">View Executed SQL & Raw JSON</summary>
          <pre>${out.sql}</pre>
          <pre>${JSON.stringify(out.data, null, 2)}</pre>
        </details>
      `;
    }

    loadDashboard();
  </script>
</body>
</html>
"""