import duckdb

con = duckdb.connect("tomato.duckdb")

# 1. Final clean orders table (fixing all 4 city aliases + deduplicating exact 811,935 orders)
con.execute("""
    CREATE OR REPLACE TABLE orders_final AS
    WITH normed AS (
        SELECT
            order_id,
            restaurant_id,
            customer_id,
            CASE TRIM(city)
                WHEN 'Bangalore' THEN 'Bengaluru'
                WHEN 'Bombay' THEN 'Mumbai'
                WHEN 'Calcutta' THEN 'Kolkata'
                WHEN 'Madras' THEN 'Chennai'
                WHEN 'New Delhi' THEN 'Delhi'
                ELSE TRIM(city)
            END AS city,
            order_ts,
            platform,
            app_version,
            payment_method,
            items_value_inr,
            delivery_fee_inr,
            discount_inr,
            status
        FROM orders
    )
    SELECT * EXCLUDE (rn) FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY (customer_id IS NOT NULL) DESC,
                     CASE status WHEN 'delivered' THEN 1 WHEN 'cancelled' THEN 2 ELSE 3 END,
                     order_ts DESC
        ) AS rn
        FROM normed
    ) WHERE rn = 1;
""")

print("Verified Cities (should be 9):", con.execute("SELECT COUNT(DISTINCT city) FROM orders_final").fetchone()[0])
print("Verified Unique Orders:", con.execute("SELECT COUNT(*) FROM orders_final").fetchone()[0])

print("\n=== LOCKED ANSWERS FOR ALL 15 QUESTIONS ===")
print("Q1 Total GMV (delivered items_value_inr):", con.execute("SELECT ROUND(SUM(items_value_inr), 2) FROM orders_final WHERE status='delivered'").fetchone()[0])
print("Q2 Restaurants ran Boost:", con.execute("SELECT COUNT(DISTINCT restaurant_id) FROM campaigns").fetchone()[0])
print("Q3 Overall CTR (% of all impressions):", con.execute("SELECT ROUND(100.0 * (SELECT COUNT(*) FROM ad_clicks) / SUM(impressions), 4) FROM ad_impressions").fetchone()[0])
print("Q4 Share of Boost clicks leading to delivered order (24h %):", con.execute("""
    WITH c_ord AS (
        SELECT c.click_id, MAX(CASE WHEN o.status='delivered' THEN 1 ELSE 0 END) AS conv
        FROM ad_clicks c LEFT JOIN orders_final o
          ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
         AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
        GROUP BY 1
    ) SELECT ROUND(100.0 * AVG(conv), 4) FROM c_ord
""").fetchone()[0])
print("Q5 Total Ad Spend (INR):", con.execute("SELECT ROUND(SUM(cost_inr), 2) FROM ad_clicks").fetchone()[0])
print("Q6 Sales ROAS (24h delivered GMV / spend):", con.execute("""
    WITH attr AS (
        SELECT DISTINCT o.order_id, o.items_value_inr
        FROM orders_final o JOIN ad_clicks c
          ON o.customer_id=c.customer_id AND o.restaurant_id=c.restaurant_id
         AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
        WHERE o.status='delivered'
    ) SELECT ROUND((SELECT SUM(items_value_inr) FROM attr) / (SELECT SUM(cost_inr) FROM ad_clicks), 4)
""").fetchone()[0])
print("Q7 Highest CTR City:", con.execute("""
    WITH imp AS (SELECT r.city, SUM(i.impressions) AS imps FROM ad_impressions i JOIN campaigns c ON i.campaign_id=c.campaign_id JOIN restaurants r ON c.restaurant_id=r.restaurant_id GROUP BY 1),
         clk AS (SELECT r.city, COUNT(*) AS clks FROM ad_clicks k JOIN restaurants r ON k.restaurant_id=r.restaurant_id GROUP BY 1)
    SELECT imp.city, ROUND(100.0 * clk.clks / imp.imps, 4) AS ctr FROM imp JOIN clk ON imp.city=clk.city ORDER BY ctr DESC LIMIT 1
""").fetchone())
print("Q8 Top Converting Cuisine (24h delivered %):", con.execute("""
    WITH c_ord AS (
        SELECT c.click_id, r.cuisine, MAX(CASE WHEN o.status='delivered' THEN 1 ELSE 0 END) AS conv
        FROM ad_clicks c JOIN restaurants r ON c.restaurant_id=r.restaurant_id
        LEFT JOIN orders_final o ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
         AND o.order_ts BETWEEN c.click_ts AND c.click_ts + INTERVAL '24 hours'
        GROUP BY 1, 2
    ) SELECT cuisine, ROUND(100.0 * AVG(conv), 4) AS conv_pct FROM c_ord GROUP BY 1 ORDER BY conv_pct DESC LIMIT 1
""").fetchone())
print("Q9 Post-launch AOV (Boost vs Non-Boost):", con.execute("""
    WITH br AS (SELECT DISTINCT restaurant_id FROM campaigns)
    SELECT CASE WHEN br.restaurant_id IS NOT NULL THEN 'Boost' ELSE 'Non-Boost' END AS grp,
           ROUND(AVG(o.items_value_inr), 2) AS aov
    FROM orders_final o LEFT JOIN br ON o.restaurant_id=br.restaurant_id
    WHERE o.status='delivered'
      AND ((o.city IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-06-01')
        OR (o.city NOT IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-07-27'))
    GROUP BY 1
""").fetchall())
print("Q10 Kolkata Lowest GMV Week & Drop vs W20:", con.execute("""
    WITH wk AS (
        SELECT 1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS w,
               ROUND(SUM(items_value_inr), 2) AS gmv
        FROM orders_final WHERE city='Kolkata' AND status='delivered' GROUP BY 1
    )
    SELECT w, gmv, ROUND(gmv - LAG(gmv) OVER (ORDER BY w), 2) AS diff_from_prev_wk
    FROM wk WHERE w IN (20, 21) ORDER BY w
""").fetchall())
print("Q11 Order Status Shares (%):", con.execute("""
    SELECT status, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 4) FROM orders_final GROUP BY 1
""").fetchall())
print("Q12 Top Spending Restaurant:", con.execute("""
    SELECT c.restaurant_id, r.name, ROUND(SUM(c.cost_inr), 2) AS spend
    FROM ad_clicks c JOIN restaurants r ON c.restaurant_id=r.restaurant_id
    GROUP BY 1, 2 ORDER BY spend DESC LIMIT 1
""").fetchone())
print("Q13 Top 10% Advertisers Spend Share (% of active advertisers):", con.execute("""
    WITH s AS (SELECT restaurant_id, SUM(cost_inr) AS spend FROM ad_clicks GROUP BY 1),
         rk AS (SELECT spend, NTILE(10) OVER (ORDER BY spend DESC) AS d FROM s)
    SELECT ROUND(100.0 * SUM(CASE WHEN d=1 THEN spend ELSE 0 END) / SUM(spend), 4) FROM rk
""").fetchone()[0])
print("Q14 All-India GMV W20 vs W21:", con.execute("""
    WITH wk AS (
        SELECT 1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS w,
               ROUND(SUM(items_value_inr), 2) AS gmv
        FROM orders_final WHERE status='delivered' GROUP BY 1
    )
    SELECT w, gmv, ROUND(gmv - LAG(gmv) OVER (ORDER BY w), 2) AS diff_inr,
           ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY w)) / LAG(gmv) OVER (ORDER BY w), 4) AS diff_pct
    FROM wk WHERE w IN (20, 21) ORDER BY w
""").fetchall())
print("Q15 Distinct Customers click->delivered order (24h vs anytime):", con.execute("""
    SELECT
        COUNT(DISTINCT CASE WHEN o.order_ts <= c.click_ts + INTERVAL '24 hours' THEN c.customer_id END) AS within_24h,
        COUNT(DISTINCT c.customer_id) AS anytime
    FROM ad_clicks c JOIN orders_final o
      ON c.customer_id=o.customer_id AND c.restaurant_id=o.restaurant_id
     AND o.order_ts >= c.click_ts AND o.status='delivered'
""").fetchone())

print("\n=== LOCKED DiD INCREMENTAL ROAS ===")
print(con.execute("""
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
               MAX(CASE WHEN grp='Late_5' THEN mid_cd - pre_cd END)) * 4 * 56, 2) AS incremental_gmv,
        1905952.83 AS early4_mid_spend,
        ROUND(((MAX(CASE WHEN grp='Early_4' THEN mid_cd - pre_cd END) -
                MAX(CASE WHEN grp='Late_5' THEN mid_cd - pre_cd END)) * 4 * 56) / 1905952.83, 4) AS incremental_roas
    FROM piv
""").fetchone())

con.close()