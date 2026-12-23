import duckdb
import os

con = duckdb.connect("tomato.duckdb")

tables = [
    "ad_clicks",
    "ad_impressions",
    "calendar",
    "campaigns",
    "orders",
    "restaurants",
    "sessions",
]

for t in tables:
    csv_path = os.path.join("data", f"{t}.csv")
    con.execute(f"CREATE OR REPLACE TABLE {t} AS SELECT * FROM read_csv_auto('{csv_path}');")
    count = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cols = con.execute(f"DESCRIBE {t}").fetchall()
    col_names = [f"{c[0]} ({c[1]})" for c in cols]
    print(f"\n=== {t.upper()} | Rows: {count:,} ===")
    print("Columns:", ", ".join(col_names))

con.close()