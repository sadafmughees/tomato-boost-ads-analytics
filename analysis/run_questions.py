import duckdb

con = duckdb.connect("tomato.duckdb")

# 1. Deduplicate orders table
con.execute("CREATE OR REPLACE TABLE orders_clean AS SELECT DISTINCT * FROM orders;")
print("Clean orders check (total, distinct):", con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders_clean").fetchone())

# Q1: Total GMV (delivered orders)
print("\nQ1 (Total GMV - delivered):", con.execute("""
    SELECT ROUND(SUM(items_value_inr), 2) AS items_gmv,
           ROUND(SUM(items_value_inr + delivery_fee_inr - discount_inr), 2) AS net_gmv
    FROM orders_clean WHERE status = 'delivered'
""").fetchone())

# Q2: Restaurants that ran Boost at least once
print("Q2 (Restaurants ran Boost - campaigns vs impressions vs clicks):", con.execute("""
    SELECT (SELECT COUNT(DISTINCT restaurant_id) FROM campaigns),
           (SELECT COUNT(DISTINCT c.restaurant_id) FROM ad_impressions i JOIN campaigns c ON i.campaign_id = c.campaign_id WHERE i.impressions > 0),
           (SELECT COUNT(DISTINCT restaurant_id) FROM ad_clicks)
""").fetchone())

# Q3: Overall CTR (all impressions vs viewable impressions)
print("Q3 (CTR total_imp, CTR viewable_imp):", con.execute("""
    SELECT ROUND(100.0 * (SELECT COUNT(*) FROM ad_clicks) / SUM(impressions), 4),
           ROUND(100.0 * (SELECT COUNT(*) FROM ad_clicks) / SUM(viewable_impressions), 4)
    FROM ad_impressions
""").fetchone())

# Q4 & Q6: Click-to-order share & Sales ROAS (24h window)
print("Q4 & Q6 (24h Conv% delivered, 24h Conv% all, ROAS delivered, ROAS all):", con.execute("""
    WITH click_orders AS (
        SELECT c.click_id, c.cost_inr,
               MAX(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END) AS has_deliv,
               MAX(CASE WHEN o.order_id IS NOT NULL THEN 1 ELSE 0 END) AS has_any
        FROM ad_clicks c
        LEFT JOIN orders_clean o
          ON c.customer_id = o.customer_id
         AND c.restaurant_id = o.restaurant_id
         AND o.order_ts >= c.click_ts
         AND o.order_ts <= c.click_ts + INTERVAL '24 hours'
        GROUP BY 1, 2
    ),
    attr_orders AS (
        SELECT DISTINCT o.order_id, o.items_value_inr, o.status
        FROM orders_clean o
        JOIN ad_clicks c
          ON o.customer_id = c.customer_id
         AND o.restaurant_id = c.restaurant_id
         AND o.order_ts >= c.click_ts
         AND o.order_ts <= c.click_ts + INTERVAL '24 hours'
    )
    SELECT
        ROUND(100.0 * AVG(has_deliv), 4),
        ROUND(100.0 * AVG(has_any), 4),
        ROUND((SELECT SUM(CASE WHEN status='delivered' THEN items_value_inr ELSE 0 END) FROM attr_orders) / (SELECT SUM(cost_inr) FROM ad_clicks), 4),
        ROUND((SELECT SUM(items_value_inr) FROM attr_orders) / (SELECT SUM(cost_inr) FROM ad_clicks), 4)
    FROM click_orders
""").fetchone())

# Q5: Total Ad Spend
print("Q5 (Total Ad Spend):", con.execute("SELECT ROUND(SUM(cost_inr), 2) FROM ad_clicks").fetchone()[0])

# Q7: City with highest CTR
print("\nQ7 (City CTR):")
print(con.execute("""
    WITH imp AS (
        SELECT r.city, SUM(i.impressions) AS imps, SUM(i.viewable_impressions) AS v_imps
        FROM ad_impressions i
        JOIN campaigns c ON i.campaign_id = c.campaign_id
        JOIN restaurants r ON c.restaurant_id = r.restaurant_id
        GROUP BY 1
    ),
    clk AS (
        SELECT r.city, COUNT(*) AS clicks
        FROM ad_clicks k
        JOIN restaurants r ON k.restaurant_id = r.restaurant_id
        GROUP BY 1
    )
    SELECT imp.city, ROUND(100.0 * clk.clicks / imp.imps, 4) AS ctr_all,
           ROUND(100.0 * clk.clicks / imp.v_imps, 4) AS ctr_viewable
    FROM imp JOIN clk ON imp.city = clk.city
    ORDER BY ctr_all DESC
""").fetchall())

# Q8: Cuisine conversion rate (24h delivered)
print("\nQ8 (Cuisine Conversion 24h delivered):")
print(con.execute("""
    WITH click_conv AS (
        SELECT c.click_id, r.cuisine,
               MAX(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END) AS converted
        FROM ad_clicks c
        JOIN restaurants r ON c.restaurant_id = r.restaurant_id
        LEFT JOIN orders_clean o
          ON c.customer_id = o.customer_id
         AND c.restaurant_id = o.restaurant_id
         AND o.order_ts >= c.click_ts
         AND o.order_ts <= c.click_ts + INTERVAL '24 hours'
        GROUP BY 1, 2
    )
    SELECT cuisine, COUNT(*) AS clicks, ROUND(100.0 * AVG(converted), 4) AS conv_pct
    FROM click_conv GROUP BY 1 ORDER BY conv_pct DESC
""").fetchall())

# Q9: Post-launch AOV Boost vs Non-Boost
print("\nQ9 (Post-launch AOV Boost vs Non-Boost):")
print(con.execute("""
    WITH boost_rest AS (SELECT DISTINCT restaurant_id FROM campaigns)
    SELECT
        CASE WHEN b.restaurant_id IS NOT NULL THEN 'Boost' ELSE 'Non-Boost' END AS grp,
        ROUND(AVG(o.items_value_inr), 2) AS avg_aov,
        COUNT(*) AS deliv_orders
    FROM orders_clean o
    LEFT JOIN boost_rest b ON o.restaurant_id = b.restaurant_id
    WHERE o.status = 'delivered'
      AND ((o.city IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-06-01')
        OR (o.city NOT IN ('Bengaluru','Hyderabad','Pune','Chennai') AND o.order_ts >= '2026-07-27'))
    GROUP BY 1
""").fetchall())

# Q10 & Q14: Weekly GMV (Kolkata & All-India) - checking both dataset week (1-26) and ISO calendar week
print("\nQ10 (Kolkata lowest weeks - dataset_week, iso_week, week_start, gmv):")
print(con.execute("""
    SELECT
        1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS ds_week,
        EXTRACT('week' FROM order_ts) AS iso_week,
        DATE_TRUNC('week', order_ts)::DATE AS wk_start,
        ROUND(SUM(items_value_inr), 2) AS gmv
    FROM orders_clean
    WHERE city = 'Kolkata' AND status = 'delivered'
    GROUP BY 1, 2, 3 ORDER BY gmv ASC LIMIT 5
""").fetchall())

print("\nQ14 (All-India GMV around weeks 19-22):")
print(con.execute("""
    SELECT
        1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS ds_week,
        EXTRACT('week' FROM order_ts) AS iso_week,
        DATE_TRUNC('week', order_ts)::DATE AS wk_start,
        ROUND(SUM(items_value_inr), 2) AS gmv
    FROM orders_clean
    WHERE status = 'delivered'
    GROUP BY 1, 2, 3 ORDER BY ds_week
""").fetchall()[17:23])

# Q11: Cancelled & Payment Failed share
print("\nQ11 (Order status shares):", con.execute("""
    SELECT status, COUNT(*), ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 4) AS pct
    FROM orders_clean GROUP BY 1
""").fetchall())

# Q12 & Q13: Top spender & Top 10% share
print("\nQ12 (Top spender):", con.execute("""
    SELECT c.restaurant_id, r.name, r.city, ROUND(SUM(c.cost_inr), 2) AS spend
    FROM ad_clicks c JOIN restaurants r ON c.restaurant_id = r.restaurant_id
    GROUP BY 1, 2, 3 ORDER BY spend DESC LIMIT 1
""").fetchone())

print("Q13 (Top 10% spend share - among active spenders vs all restaurants):", con.execute("""
    WITH rest_spend AS (
        SELECT r.restaurant_id, COALESCE(SUM(c.cost_inr), 0) AS spend
        FROM restaurants r LEFT JOIN ad_clicks c ON r.restaurant_id = c.restaurant_id
        GROUP BY 1
    ),
    ranked_active AS (
        SELECT spend, NTILE(10) OVER (ORDER BY spend DESC) AS decile
        FROM rest_spend WHERE spend > 0
    ),
    ranked_all AS (
        SELECT spend, NTILE(10) OVER (ORDER BY spend DESC) AS decile
        FROM rest_spend
    )
    SELECT
        ROUND(100.0 * (SELECT SUM(spend) FROM ranked_active WHERE decile = 1) / (SELECT SUM(spend) FROM ranked_active), 4),
        ROUND(100.0 * (SELECT SUM(spend) FROM ranked_all WHERE decile = 1) / (SELECT SUM(spend) FROM ranked_all), 4)
""").fetchone())

# Q15: Distinct customers who clicked an ad and then ordered from that restaurant
print("Q15 (Distinct customers click->order any time vs 24h, delivered vs any):", con.execute("""
    SELECT
        COUNT(DISTINCT CASE WHEN o.status = 'delivered' THEN c.customer_id END) AS deliv_anytime,
        COUNT(DISTINCT c.customer_id) AS all_anytime,
        COUNT(DISTINCT CASE WHEN o.status = 'delivered' AND o.order_ts <= c.click_ts + INTERVAL '24 hours' THEN c.customer_id END) AS deliv_24h,
        COUNT(DISTINCT CASE WHEN o.order_ts <= c.click_ts + INTERVAL '24 hours' THEN c.customer_id END) AS all_24h
    FROM ad_clicks c
    JOIN orders_clean o
      ON c.customer_id = o.customer_id
     AND c.restaurant_id = o.restaurant_id
     AND o.order_ts >= c.click_ts
""").fetchone())

con.close()