import duckdb

con = duckdb.connect("tomato.duckdb")

tables = ["ad_clicks", "ad_impressions", "calendar", "campaigns", "orders"]

for t in tables:
    cols = con.execute(f"DESCRIBE {t}").fetchall()
    col_names = [f"{c[0]} ({c[1]})" for c in cols]
    print(f"\n=== {t.upper()} ===")
    print(", ".join(col_names))

# Data quality quick check (duplicates, statuses, dates)
print("\n=== ORDER STATUSES ===")
print(con.execute("SELECT status, COUNT(*) FROM orders GROUP BY 1").fetchall())

con.close()