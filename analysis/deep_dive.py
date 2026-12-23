import duckdb

con = duckdb.connect("tomato.duckdb")

print("=== 1. 5 CONFLICTING DUPLICATE ORDER_IDS ===")
print(con.execute("""
    SELECT * FROM orders
    WHERE order_id IN (
        SELECT order_id FROM (SELECT DISTINCT * FROM orders)
        GROUP BY order_id HAVING COUNT(*) > 1
    )
    ORDER BY order_id
""").fetchall())

# Proper deduplication (1 row per order_id)
con.execute("""
    CREATE OR REPLACE TABLE orders_dedup AS
    SELECT * EXCLUDE (rn) FROM (
        SELECT *, ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE status WHEN 'delivered' THEN 1 WHEN 'cancelled' THEN 2 ELSE 3 END, order_ts DESC
        ) AS rn
        FROM orders
    ) WHERE rn = 1;
""")

print("\n=== 2. KOLKATA WEEK 21 DROP INVESTIGATION (WEEKS 19-22) ===")
print(con.execute("""
    WITH wk_orders AS (
        SELECT 1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS wk,
               COUNT(*) AS total_orders,
               SUM(CASE WHEN status='delivered' THEN 1 ELSE 0 END) AS deliv_orders,
               ROUND(SUM(CASE WHEN status='delivered' THEN items_value_inr ELSE 0 END), 2) AS gmv
        FROM orders_dedup
        WHERE city = 'Kolkata'
        GROUP BY 1
    ),
    wk_sessions AS (
        SELECT 1 + DATE_DIFF('day', DATE '2026-04-06', date) // 7 AS wk,
               SUM(sessions) AS total_sessions,
               SUM(CASE WHEN platform='android' THEN sessions ELSE 0 END) AS android_sess,
               SUM(CASE WHEN platform='ios' THEN sessions ELSE 0 END) AS ios_sess
        FROM sessions
        WHERE city = 'Kolkata'
        GROUP BY 1
    ),
    wk_cal AS (
        SELECT 1 + DATE_DIFF('day', DATE '2026-04-06', date) // 7 AS wk,
               ROUND(SUM(rain_mm), 1) AS rain_mm,
               SUM(CASE WHEN is_festival THEN 1 ELSE 0 END) AS fest_days
        FROM calendar
        WHERE city = 'Kolkata'
        GROUP BY 1
    )
    SELECT o.wk, o.gmv, o.deliv_orders, s.total_sessions, s.android_sess, s.ios_sess, c.rain_mm, c.fest_days
    FROM wk_orders o
    LEFT JOIN wk_sessions s ON o.wk = s.wk
    LEFT JOIN wk_cal c ON o.wk = c.wk
    WHERE o.wk BETWEEN 19 AND 22
    ORDER BY o.wk
""").fetchall())

print("\n=== 3. NATURAL EXPERIMENT (DiD): EARLY 4 CITIES vs LATE 5 CITIES ===")
print(con.execute("""
    WITH daily AS (
        SELECT
            CASE WHEN city IN ('Bengaluru','Hyderabad','Pune','Chennai') THEN 'Early_4' ELSE 'Late_5' END AS grp,
            CASE WHEN CAST(order_ts AS DATE) < DATE '2026-06-01' THEN '1_Pre_Jun1'
                 WHEN CAST(order_ts AS DATE) < DATE '2026-07-27' THEN '2_Mid_Jun1_Jul26'
                 ELSE '3_Post_Jul27' END AS period,
            COUNT(DISTINCT CAST(order_ts AS DATE)) AS days,
            COUNT(DISTINCT city) AS cities,
            SUM(CASE WHEN status='delivered' THEN items_value_inr ELSE 0 END) AS gmv
        FROM orders_dedup
        GROUP BY 1, 2
    )
    SELECT grp, period, days, cities,
           ROUND(gmv / (days * cities), 2) AS avg_daily_gmv_per_city
    FROM daily
    ORDER BY period, grp
""").fetchall())

con.close()