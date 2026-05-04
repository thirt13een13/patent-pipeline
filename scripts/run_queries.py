"""
Step 4 — run_queries.py
========================
Runs all 7 required SQL queries against patents.db and prints results.

Queries:
  Q1 — Top Inventors      Which inventor has the most patents?
  Q2 — Top Companies      Which company owns the most patents?
  Q3 — Countries          Which countries produce the most inventors?
  Q4 — Trends Over Time   How many patents were filed each year?
  Q5 — JOIN Query         Combine patents + inventors + companies
  Q6 — CTE Query          Use WITH statement to break query into steps
  Q7 — Ranking Query      Rank inventors using RANK() window function

HOW TO RUN:
    python scripts/run_queries.py
"""

import os
import sqlite3
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "patents.db")

# ── Query Definitions ─────────────────────────────────────────────────────────

QUERIES = {

    # ── Q1: Who has filed the most patents? ──────────────────────────────────
    # Joins relationships (which holds patent_id + inventor_id) to inventors
    # table, counts patents per inventor, returns top 10.
    "Q1 — Top 10 Inventors by Patent Count": """
        SELECT
            i.name                 AS inventor_name,
            i.country,
            COUNT(r.patent_id)     AS total_patents
        FROM relationships r
        JOIN inventors i ON r.inventor_id = i.inventor_id
        GROUP BY r.inventor_id
        ORDER BY total_patents DESC
        LIMIT 10;
    """,

    # ── Q2: Which companies own the most patents? ────────────────────────────
    # Same structure as Q1 but joins to companies table via company_id.
    # COALESCE handles NULL company names gracefully.
    "Q2 — Top 10 Companies by Patent Count": """
        SELECT
            c.name                 AS company_name,
            COUNT(r.patent_id)     AS total_patents
        FROM relationships r
        JOIN companies c ON r.company_id = c.company_id
        WHERE c.name IS NOT NULL
          AND c.name != ''
        GROUP BY r.company_id
        ORDER BY total_patents DESC
        LIMIT 10;
    """,

    # ── Q3: Which countries have the most inventors? ─────────────────────────
    # Groups the inventors table by country, counts unique inventors.
    # Country is resolved from location_id during clean_data.py.
    "Q3 — Top 15 Countries by Inventor Count": """
        SELECT
            country,
            COUNT(DISTINCT inventor_id) AS inventor_count
        FROM inventors
        WHERE country IS NOT NULL
          AND country != ''
        GROUP BY country
        ORDER BY inventor_count DESC
        LIMIT 15;
    """,

    # ── Q4: How many patents were filed each year? ───────────────────────────
    # Groups the patents table by year to show filing trends over time.
    "Q4 — Patent Filings Per Year (1980–2025)": """
        SELECT
            year,
            COUNT(*)               AS patents_filed
        FROM patents
        WHERE year IS NOT NULL
          AND year BETWEEN 1980 AND 2025
        GROUP BY year
        ORDER BY year ASC;
    """,

    # ── Q5: JOIN — patents with inventors and companies ──────────────────────
    # Three-table JOIN: patents → relationships → inventors + companies.
    # LEFT JOIN on companies so patents with no assignee are still shown.
    "Q5 — Combined View: Patents + Inventors + Companies (JOIN)": """
        SELECT
            p.patent_id,
            p.title,
            p.year,
            i.name                        AS inventor_name,
            i.country                     AS inventor_country,
            COALESCE(c.name, 'Unassigned') AS company_name
        FROM patents p
        JOIN  relationships r ON p.patent_id   = r.patent_id
        JOIN  inventors i     ON r.inventor_id = i.inventor_id
        LEFT JOIN companies c ON r.company_id  = c.company_id
        WHERE p.title IS NOT NULL
        ORDER BY p.year DESC
        LIMIT 25;
    """,

    # ── Q6: CTE — break complex logic into readable steps ───────────────────
    # WITH (CTE) lets us name sub-queries like variables, making complex
    # queries easier to read, debug, and explain to a grader.
    "Q6 — Prolific Inventors using CTE (WITH statement)": """
        WITH
        -- Step 1: Count how many patents each inventor appears on
        patent_counts AS (
            SELECT
                inventor_id,
                COUNT(patent_id) AS total_patents
            FROM relationships
            GROUP BY inventor_id
        ),
        -- Step 2: Keep only inventors with more than 5 patents
        prolific AS (
            SELECT inventor_id, total_patents
            FROM patent_counts
            WHERE total_patents > 5
        )
        -- Step 3: Join back to inventors to retrieve names and countries
        SELECT
            i.name          AS inventor_name,
            i.country,
            p.total_patents
        FROM prolific p
        JOIN inventors i ON p.inventor_id = i.inventor_id
        ORDER BY p.total_patents DESC
        LIMIT 15;
    """,

    # ── Q7: Window Function — RANK() all inventors ───────────────────────────
    # RANK() assigns a position to each inventor ordered by patent count.
    # Inventors with the same count receive the same rank (ties allowed).
    # This is a window function — it runs across the result set without
    # collapsing rows the way GROUP BY does.
    "Q7 — Inventor Rankings using RANK() Window Function": """
        SELECT
            rank_pos        AS rank,
            inventor_name,
            country,
            patent_count
        FROM (
            SELECT
                i.name                                           AS inventor_name,
                i.country,
                COUNT(r.patent_id)                              AS patent_count,
                RANK() OVER (ORDER BY COUNT(r.patent_id) DESC)  AS rank_pos
            FROM relationships r
            JOIN inventors i ON r.inventor_id = i.inventor_id
            GROUP BY r.inventor_id
        ) ranked
        WHERE rank_pos <= 20
        ORDER BY rank_pos;
    """,
}


# ── Runner ────────────────────────────────────────────────────────────────────

def run_all_queries(conn):
    for title, sql in QUERIES.items():
        print(f"\n{'=' * 65}")
        print(f"  {title}")
        print("=" * 65)
        try:
            df = pd.read_sql_query(sql, conn)
            if df.empty:
                print("  (no results returned — verify data loaded correctly)")
            else:
                print(df.to_string(index=False))
                print(f"\n  {len(df)} row(s) returned.")
        except Exception as e:
            print(f"  [ERROR] {e}")
        print("-" * 65)


def main():
    if not os.path.exists(DB_PATH):
        print("[X] patents.db not found.")
        print("    Run  python scripts/load_to_db.py  first.")
        return

    print("=" * 65)
    print("  Patent Intelligence — SQL Query Results")
    print("=" * 65)

    conn = sqlite3.connect(DB_PATH)
    run_all_queries(conn)
    conn.close()

    print("\nAll queries complete.")
    print("Next step -> python scripts/generate_reports.py")


if __name__ == "__main__":
    main()