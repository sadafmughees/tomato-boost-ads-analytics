import os
import duckdb

# 1. Clean database copy (only keeping orders_final + 6 core tables)
if os.path.exists("tomato_clean.duckdb"):
    os.remove("tomato_clean.duckdb")

con = duckdb.connect("tomato.duckdb")
con.execute("ATTACH 'tomato_clean.duckdb' AS clean_db;")

tables_to_keep = [
    "orders_final",
    "ad_clicks",
    "ad_impressions",
    "calendar",
    "campaigns",
    "restaurants",
    "sessions",
]

for tbl in tables_to_keep:
    con.execute(f"CREATE TABLE clean_db.{tbl} AS SELECT * FROM {tbl};")

con.execute("DETACH clean_db;")
con.close()

# 2. Replace old bloated DB with compact DB
os.replace("tomato_clean.duckdb", "tomato.duckdb")

new_size = round(os.path.getsize("tomato.duckdb") / (1024 * 1024), 2)
print(f"New tomato.duckdb size: {new_size} MB")