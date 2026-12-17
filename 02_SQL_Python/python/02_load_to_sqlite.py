"""
02_load_to_sqlite.py
Loads the four CSV files into one SQLite database: data/payments.db
SQLite is built into Python, so this works in Google Colab with no install.

Run:  !python 02_load_to_sqlite.py
"""

import sqlite3
import pandas as pd

DB_PATH = "data/payments.db"
conn = sqlite3.connect(DB_PATH)

tables = {
    "customers": "data/customers.csv",
    "channels": "data/channels.csv",
    "transactions": "data/transactions.csv",
    "nudges": "data/nudges.csv",
}

for name, path in tables.items():
    df = pd.read_csv(path, keep_default_na=False, na_values=[""])
    df.to_sql(name, conn, if_exists="replace", index=False)
    print(f"{name:<13} {len(df):>7,} rows loaded")

# Indexes make the KPI queries fast
cur = conn.cursor()
cur.execute("CREATE INDEX IF NOT EXISTS ix_txn_customer ON transactions(customer_id)")
cur.execute("CREATE INDEX IF NOT EXISTS ix_txn_ts ON transactions(txn_ts)")
cur.execute("CREATE INDEX IF NOT EXISTS ix_nudge_customer ON nudges(customer_id)")
conn.commit()
conn.close()
print(f"Database saved: {DB_PATH}")
