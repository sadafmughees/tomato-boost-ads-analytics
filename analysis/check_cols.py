import duckdb

con = duckdb.connect("tomato.duckdb")

for t in ["ad_clicks", "ad_impressions", "calendar", "campaigns", "orders"]:
    cols = [c[0] for c in con.execute(f"DESCRIBE {t}").fetchall()]
    print(f"{t}: {cols}")

con.close()