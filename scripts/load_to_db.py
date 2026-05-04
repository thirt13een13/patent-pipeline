"""
Step 3 — load_to_db.py
=======================
Reads the four clean CSVs produced by clean_data.py and loads them
into a SQLite database file: patents.db

SQLite is a file-based database — no server or installation needed.
The entire database lives in a single file at the project root.

Tables created and loaded:
  patents        <- clean_patents.csv
  inventors      <- clean_inventors.csv
  companies      <- clean_companies.csv
  relationships  <- clean_relationships.csv

What this script does:
  1. Reads sql/schema.sql and creates all tables + indexes
  2. Loads each clean CSV into the matching table
  3. Prints a row-count summary to confirm everything loaded correctly

HOW TO RUN:
    python scripts/load_to_db.py
"""

import os
import sqlite3
import pandas as pd

# ── Paths ────────────────────────────────────────────────────────────────────
BASE      = os.path.join(os.path.dirname(__file__), "..")
CLEAN_DIR = os.path.join(BASE, "clean_data")
DB_PATH   = os.path.join(BASE, "patents.db")
SCHEMA    = os.path.join(BASE, "sql", "schema.sql")

# DB table name → clean CSV filename (order matters for foreign key integrity)
TABLES = {
    "patents":       "clean_patents.csv",
    "inventors":     "clean_inventors.csv",
    "companies":     "clean_companies.csv",
    "relationships": "clean_relationships.csv",
}


def apply_schema(conn):
    """Execute schema.sql to create all tables and indexes."""
    with open(SCHEMA, "r") as f:
        sql = f.read()
    conn.executescript(sql)
    conn.commit()
    print("  [OK] Schema applied — all tables and indexes created.")


def load_table(conn, table, csv_file):
    """
    Load a clean CSV into its SQLite table.
    Uses if_exists='replace' so re-running the script refreshes the data.
    """
    path = os.path.join(CLEAN_DIR, csv_file)

    if not os.path.exists(path):
        print(f"  [SKIP] {csv_file} not found — run clean_data.py first.")
        return

    print(f"  Loading {csv_file} -> table '{table}' ...", end=" ", flush=True)
    df = pd.read_csv(path, low_memory=False)
    df.to_sql(table, conn, if_exists="replace", index=False)

    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{count:,} rows.")


def main():
    print("=" * 60)
    print("  Patent Database Loader")
    print("=" * 60)

    conn = sqlite3.connect(DB_PATH)   # creates patents.db if it doesn't exist

    print("\n  Applying schema ...")
    apply_schema(conn)

    print("\n  Loading tables ...")
    for table, csv_file in TABLES.items():
        load_table(conn, table, csv_file)

    # Summary
    print("\n  Row count summary:")
    for table in TABLES:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"    {table:<16} {count:>10,} rows")

    conn.close()

    print("\n" + "=" * 60)
    print(f"  Database ready: {os.path.abspath(DB_PATH)}")
    print("  Next step -> python scripts/run_queries.py")
    print("=" * 60)


if __name__ == "__main__":
    main()