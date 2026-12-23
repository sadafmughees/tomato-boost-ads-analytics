import duckdb

con = duckdb.connect("tomato.duckdb")

print("=== 1. ALL DISTINCT CITY VALUES ACROSS TABLES ===")
print("Orders cities:", con.execute("SELECT city, COUNT(*) FROM orders GROUP BY 1 ORDER BY 2 DESC").fetchall())
print("Restaurants cities:", con.execute("SELECT DISTINCT city FROM restaurants").fetchall())
print("Sessions cities:", con.execute("SELECT DISTINCT city FROM sessions").fetchall())
print("Calendar cities:", con.execute("SELECT DISTINCT city FROM calendar").fetchall())

# Create clean normalized orders table (fixing city names & removing duplicates)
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

print("\nClean orders count:", con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders_final").fetchone())

print("\n=== 2. KOLKATA WEEK 20 vs 21 (STATUS, APP VERSION, PAYMENT) ===")
print(con.execute("""
    SELECT
        1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7 AS wk,
        status,
        platform,
        app_version,
        COUNT(*) AS cnt,
        ROUND(SUM(items_value_inr), 2) AS val
    FROM orders_final
    WHERE city = 'Kolkata'
      AND (1 + DATE_DIFF('day', DATE '2026-04-06', CAST(order_ts AS DATE)) // 7) IN (20, 21)
    GROUP BY 1, 2, 3, 4
    ORDER BY 1, 2, 3, 4
""").fetchall())

print("\n=== 3. EXACT DiD & INCREMENTAL ROAS (EARLY 4 vs LATE 5) ===")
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
        FROM orders_final
        GROUP BY 1, 2
    )
    SELECT grp, period, days, cities,
           ROUND(gmv, 2) AS total_gmv,
           ROUND(gmv / (days * cities), 2) AS avg_daily_gmv_per_city
    FROM daily
    ORDER BY period, grp
""").fetchall())

print("\nAd spend in Early 4 cities during Jun 1 - Jul 26:")
print(con.execute("""
    SELECT ROUND(SUM(k.cost_inr), 2)
    FROM ad_clicks k
    JOIN restaurants r ON k.restaurant_id = r.restaurant_id
    WHERE r.city IN ('Bengaluru','Hyderabad','Pune','Chennai')
      AND CAST(k.click_ts AS DATE) >= DATE '2026-06-01'
      AND CAST(k.click_ts AS DATE) < DATE '2026-07-27'
""").fetchone()[0])

con.close()