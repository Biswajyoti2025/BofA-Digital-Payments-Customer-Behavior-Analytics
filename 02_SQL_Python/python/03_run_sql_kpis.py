"""
03_run_sql_kpis.py
Runs every query in sql/kpi_queries.sql against data/payments.db,
prints each result and saves it as outputs/sql/<query_name>.csv

Run:  !python 03_run_sql_kpis.py
"""

import os
import re
import sqlite3
import pandas as pd

SQL_FILE = "sql/kpi_queries.sql"
DB_PATH = "data/payments.db"
OUT_DIR = "outputs/sql"
os.makedirs(OUT_DIR, exist_ok=True)

text = open(SQL_FILE, encoding="utf-8").read()
# Split the file on the "-- @name: <id>" markers
parts = re.split(r"^-- @name:\s*(\S+)\s*$", text, flags=re.MULTILINE)
queries = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

conn = sqlite3.connect(DB_PATH)
for name, sql in queries.items():
    df = pd.read_sql_query(sql, conn)
    df.to_csv(f"{OUT_DIR}/{name}.csv", index=False)
    print(f"\n=== {name} ({len(df)} rows) ===")
    print(df.head(15).to_string(index=False))
conn.close()
print(f"\nSaved {len(queries)} result files in {OUT_DIR}/")
