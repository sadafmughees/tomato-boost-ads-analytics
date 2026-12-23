import duckdb

con = duckdb.connect("tomato.duckdb")

print("Orders (total, distinct):", con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders").fetchone())
print("Clicks (total, distinct):", con.execute("SELECT COUNT(*), COUNT(DISTINCT click_id) FROM ad_clicks").fetchone())
print("Impressions (total, distinct):", con.execute("SELECT COUNT(*), COUNT(DISTINCT (campaign_id, date)) FROM ad_impressions").fetchone())
print("Restaurants (total, distinct):", con.execute("SELECT COUNT(*), COUNT(DISTINCT restaurant_id) FROM restaurants").fetchone())
print("Negative/Zero items_value:", con.execute("SELECT COUNT(*) FROM orders WHERE items_value_inr <= 0").fetchone()[0])
print("Negative/Zero cost_inr:", con.execute("SELECT COUNT(*) FROM ad_clicks WHERE cost_inr <= 0").fetchone()[0])
print("Viewable > Impressions:", con.execute("SELECT COUNT(*) FROM ad_impressions WHERE viewable_impressions > impressions").fetchone()[0])
print("Nulls in orders:", con.execute("SELECT COUNT(*) FROM orders WHERE items_value_inr IS NULL OR order_ts IS NULL").fetchone()[0])

con.close()