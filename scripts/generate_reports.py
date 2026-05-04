"""
Step 5 — generate_reports.py
=============================
Queries patents.db and produces three required report types:

  A. Console Report  — formatted terminal output with totals + rankings
  B. CSV Reports     — reports/top_inventors.csv
                       reports/top_companies.csv
                       reports/country_trends.csv
  C. JSON Report     — reports/report.json

  D. Charts [BONUS]  — reports/chart_top_inventors.png
                       reports/chart_top_companies.png
                       reports/chart_trends_over_time.png
                       reports/chart_top_countries.png
                       (requires matplotlib — install with: pip install matplotlib)

HOW TO RUN:
    python scripts/generate_reports.py
"""

import os
import json
import sqlite3
import pandas as pd

try:
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
    CHARTS_ENABLED = True
except ImportError:
    CHARTS_ENABLED = False
    print("  [!] matplotlib not installed. Charts will be skipped.")
    print("      Install with:  pip install matplotlib\n")

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE        = os.path.join(os.path.dirname(__file__), "..")
DB_PATH     = os.path.join(BASE, "patents.db")
REPORTS_DIR = os.path.join(BASE, "reports")


# ── Data Fetchers ─────────────────────────────────────────────────────────────

def fetch_total_patents(conn):
    return conn.execute("SELECT COUNT(*) FROM patents").fetchone()[0]

def fetch_total_inventors(conn):
    return conn.execute("SELECT COUNT(DISTINCT inventor_id) FROM inventors").fetchone()[0]

def fetch_total_companies(conn):
    return conn.execute("SELECT COUNT(DISTINCT company_id) FROM companies").fetchone()[0]

def fetch_top_inventors(conn, limit=20):
    return pd.read_sql_query(f"""
        SELECT
            i.name    AS inventor_name,
            i.country,
            COUNT(r.patent_id) AS patents
        FROM relationships r
        JOIN inventors i ON r.inventor_id = i.inventor_id
        GROUP BY r.inventor_id
        ORDER BY patents DESC
        LIMIT {limit};
    """, conn)

def fetch_top_companies(conn, limit=20):
    return pd.read_sql_query(f"""
        SELECT
            c.name AS company_name,
            COUNT(r.patent_id) AS patents
        FROM relationships r
        JOIN companies c ON r.company_id = c.company_id
        WHERE c.name IS NOT NULL AND c.name != ''
        GROUP BY r.company_id
        ORDER BY patents DESC
        LIMIT {limit};
    """, conn)

def fetch_country_trends(conn, limit=30):
    return pd.read_sql_query(f"""
        SELECT
            country,
            COUNT(DISTINCT inventor_id) AS inventor_count
        FROM inventors
        WHERE country IS NOT NULL AND country != ''
        GROUP BY country
        ORDER BY inventor_count DESC
        LIMIT {limit};
    """, conn)

def fetch_year_trends(conn):
    return pd.read_sql_query("""
        SELECT year, COUNT(*) AS patents_filed
        FROM patents
        WHERE year IS NOT NULL AND year BETWEEN 1980 AND 2025
        GROUP BY year
        ORDER BY year ASC;
    """, conn)


# ── A. Console Report ─────────────────────────────────────────────────────────

def print_console_report(total_p, total_i, total_c,
                          inventors_df, companies_df, countries_df):
    W = 60
    print("\n" + "=" * W)
    print("        GLOBAL PATENT INTELLIGENCE REPORT")
    print("=" * W)
    print(f"  Total Patents in Database   : {total_p:>10,}")
    print(f"  Total Unique Inventors      : {total_i:>10,}")
    print(f"  Total Unique Companies      : {total_c:>10,}")
    print("=" * W)

    print("\n  TOP 10 INVENTORS")
    print("  " + "-" * 56)
    for n, (_, row) in enumerate(inventors_df.head(10).iterrows(), 1):
        country = f"({row['country']})" if pd.notna(row.get("country")) else ""
        print(f"  {n:>2}. {row['inventor_name']:<32} {country:<6} {row['patents']:>5} patents")

    print("\n  TOP 10 COMPANIES")
    print("  " + "-" * 56)
    for n, (_, row) in enumerate(companies_df.head(10).iterrows(), 1):
        print(f"  {n:>2}. {row['company_name']:<40} {row['patents']:>5} patents")

    print("\n  TOP 10 COUNTRIES")
    print("  " + "-" * 56)
    for n, (_, row) in enumerate(countries_df.head(10).iterrows(), 1):
        print(f"  {n:>2}. {row['country']:<12} {row['inventor_count']:>10,} inventors")

    print("\n" + "=" * W)


# ── B. CSV Reports ────────────────────────────────────────────────────────────

def save_csv_reports(inventors_df, companies_df, countries_df):
    paths = {
        "top_inventors.csv":  inventors_df,
        "top_companies.csv":  companies_df,
        "country_trends.csv": countries_df,
    }
    for filename, df in paths.items():
        fpath = os.path.join(REPORTS_DIR, filename)
        df.to_csv(fpath, index=False)
        print(f"  [OK] {filename}  ({len(df)} rows)")


# ── C. JSON Report ────────────────────────────────────────────────────────────

def save_json_report(total_p, inventors_df, companies_df, countries_df):
    report = {
        "total_patents": int(total_p),
        "top_inventors": [
            {
                "rank":    n + 1,
                "name":    row["inventor_name"],
                "country": row["country"] if pd.notna(row.get("country")) else None,
                "patents": int(row["patents"]),
            }
            for n, (_, row) in enumerate(inventors_df.head(20).iterrows())
        ],
        "top_companies": [
            {
                "rank":    n + 1,
                "name":    row["company_name"],
                "patents": int(row["patents"]),
            }
            for n, (_, row) in enumerate(companies_df.head(20).iterrows())
        ],
        "top_countries": [
            {
                "country":        row["country"],
                "inventor_count": int(row["inventor_count"]),
            }
            for _, row in countries_df.head(20).iterrows()
        ],
    }

    fpath = os.path.join(REPORTS_DIR, "report.json")
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"  [OK] report.json")


# ── D. Charts (Bonus) ─────────────────────────────────────────────────────────

def save_charts(inventors_df, companies_df, countries_df, year_df):
    if not CHARTS_ENABLED:
        return

    plt.rcParams.update({"font.size": 10})
    blue = "#2563eb"

    def savefig(name):
        fpath = os.path.join(REPORTS_DIR, name)
        plt.tight_layout()
        plt.savefig(fpath, dpi=120, bbox_inches="tight")
        plt.close()
        print(f"  [OK] {name}")

    # Chart 1 — Top Inventors (horizontal bar)
    fig, ax = plt.subplots(figsize=(10, 6))
    data = inventors_df.head(10).iloc[::-1]
    bars = ax.barh(data["inventor_name"], data["patents"], color=blue)
    ax.bar_label(bars, padding=3, fmt="%d")
    ax.set_xlabel("Patents")
    ax.set_title("Top 10 Inventors by Patent Count", fontweight="bold")
    savefig("chart_top_inventors.png")

    # Chart 2 — Top Companies (horizontal bar)
    fig, ax = plt.subplots(figsize=(10, 6))
    data = companies_df.head(10).iloc[::-1]
    bars = ax.barh(data["company_name"], data["patents"], color="#1d4ed8")
    ax.bar_label(bars, padding=3, fmt="%d")
    ax.set_xlabel("Patents")
    ax.set_title("Top 10 Companies by Patent Count", fontweight="bold")
    savefig("chart_top_companies.png")

    # Chart 3 — Trends Over Time (area + line)
    if not year_df.empty:
        fig, ax = plt.subplots(figsize=(12, 5))
        ax.fill_between(year_df["year"], year_df["patents_filed"],
                        alpha=0.25, color="#1e40af")
        ax.plot(year_df["year"], year_df["patents_filed"],
                color="#1e40af", linewidth=2)
        ax.set_xlabel("Year")
        ax.set_ylabel("Patents Filed")
        ax.set_title("Patent Filings Over Time", fontweight="bold")
        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda x, _: f"{int(x):,}")
        )
        savefig("chart_trends_over_time.png")

    # Chart 4 — Top Countries (vertical bar)
    fig, ax = plt.subplots(figsize=(12, 5))
    data = countries_df.head(15)
    bars = ax.bar(data["country"], data["inventor_count"], color="#1e3a8a")
    ax.bar_label(bars, padding=3, fmt="%d", fontsize=8)
    ax.set_xlabel("Country")
    ax.set_ylabel("Inventors")
    ax.set_title("Top 15 Countries by Inventor Count", fontweight="bold")
    plt.xticks(rotation=30, ha="right")
    savefig("chart_top_countries.png")


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main():
    if not os.path.exists(DB_PATH):
        print("[X] patents.db not found.")
        print("    Run  python scripts/load_to_db.py  first.")
        return

    os.makedirs(REPORTS_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    total_p   = fetch_total_patents(conn)
    total_i   = fetch_total_inventors(conn)
    total_c   = fetch_total_companies(conn)
    inv_df    = fetch_top_inventors(conn)
    comp_df   = fetch_top_companies(conn)
    ctry_df   = fetch_country_trends(conn)
    year_df   = fetch_year_trends(conn)
    conn.close()

    # A — Console
    print_console_report(total_p, total_i, total_c, inv_df, comp_df, ctry_df)

    # B, C, D — Files
    print("\n  Saving report files ...")
    save_csv_reports(inv_df, comp_df, ctry_df)
    save_json_report(total_p, inv_df, comp_df, ctry_df)
    save_charts(inv_df, comp_df, ctry_df, year_df)

    print(f"\n  Reports saved to: {os.path.abspath(REPORTS_DIR)}/")
    print("=" * 60)
    print("  Pipeline complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()