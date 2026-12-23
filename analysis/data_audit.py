import duckdb

con = duckdb.connect("tomato.duckdb")

print("=== 1. DUPLICATE CHECKS ===")
print("Orders total vs distinct order_id:", con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders").fetchone())
print("Clicks total vs distinct click_id:", con.execute("SELECT COUNT(*), COUNT(DISTINCT click_id) FROM ad_clicks").fetchone())
print("Impressions total vs distinct (campaign_id, date):", con.execute("SELECT COUNT(*), COUNT(DISTINCT (campaign_id, date)) FROM ad_impressions").fetchone())
print("Restaurants total vs distinct restaurant_id:", con.execute("SELECT COUNT(*), COUNT(DISTINCT restaurant_id) FROM restaurants").fetchone())

print("\n=== 2. DATA ANOMALIES CHECK ===")
print("Negative/Zero items_value_inr:", con.execute("SELECT COUNT(*) FROM orders WHERE items_value_inr <= 0").fetchone()[0])
print("Negative/Zero cost_inr:", con.execute("SELECT COUNT(*) FROM ad_clicks WHERE cost_inr <= 0").fetchone()[0])
print("Viewable > Impressions:", con.execute("SELECT COUNT(*) FROM ad_impressions WHERE viewable_impressions > impressions").fetchone()[0])

print("\n=== 3. REVERSE-ENGINEERING SALES 3x ROAS ===")
total_spend = con.execute("SELECT SUM(cost_inr) FROM ad_clicks").fetchone()[0]
print("Total Ad Spend:", round(total_spend, 2))

for hrs in [1, 24, 168, 99999]:
    q = f"""
    WITH attr AS (
        SELECT DISTINCT o.order_id, o.items_value_inr, o.delivery_fee_inr, o.discount_inr, o.status
        FROM orders o
        JOIN ad_clicks c
          ON o.customer_id = c.customer_id
         AND o.restaurant_id = c.restaurant_id
         AND o.order_ts >= c.click_ts
         AND o.order_ts <= c.click_ts + INTERVAL '{hrs} hours'
    )
    SELECT
        SUM(CASE WHEN status='delivered' THEN items_value_inr ELSE 0 END) / {total_spend} AS roas_deliv_items,
        SUM(items_value_inr) / {total_spend} AS roas_all_items,
        SUM(CASE WHEN status='delivered' THEN (items_value_inr + delivery_fee_inr - discount_inr) ELSE 0 END) / {total_spend} AS roas_deliv_net
    FROM attr
    """
    print(f"Window {hrs}h:", con.execute(q).fetchone())

con.close()