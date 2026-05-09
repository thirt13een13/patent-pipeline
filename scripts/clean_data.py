"""
Step 2 — clean_data.py
=======================
Reads the raw PatentsView g_*.tsv files, cleans them with pandas,
and saves four clean CSVs ready for loading into SQLite.

All column names match the official PatentsView data dictionary (Oct 2022):
  https://s3.amazonaws.com/community.patentsview.org/
  PatentsView+Structural+and+Standardization+Revisions+October+2022+Final.pdf

KEY DESIGN DECISION:
  g_inventor_disambiguated.tsv already has patent_id + inventor_id per row.
  g_assignee_disambiguated.tsv already has patent_id + assignee_id per row.
  So we build the relationships table directly from these files — we do NOT
  need the huge g_persistent_inventor.tsv (~985 MB) or
  g_persistent_assignee.tsv (~4.3 GB) files at all.

FILES READ → COLUMNS USED
─────────────────────────────────────────────────────────────────────────────
g_patent.tsv  (data dictionary p.30)
    patent_id | patent_date | patent_title
    [patent_abstract is in a SEPARATE file: g_patent_abstract.tsv]

g_patent_abstract.tsv  [OPTIONAL — loaded only if present]
    patent_id | patent_abstract

g_inventor_disambiguated.tsv  (p.26)
    patent_id | inventor_id |
    disambig_inventor_name_first | disambig_inventor_name_last |
    location_id

g_location_disambiguated.tsv  (p.28)
    location_id | disambig_country

g_assignee_disambiguated.tsv  (p.18)
    patent_id | assignee_id |
    disambig_assignee_organization |
    disambig_assignee_individual_name_first |
    disambig_assignee_individual_name_last

OUTPUT FILES (saved to clean_data/):
    clean_patents.csv
    clean_inventors.csv
    clean_companies.csv
    clean_relationships.csv

HOW TO RUN:
    python scripts/clean_data.py
"""

import os
import pandas as pd

# ── Paths ────────────────────────────────────────────────────────────────────
BASE      = os.path.join(os.path.dirname(__file__), "..")
RAW_DIR   = os.path.join(BASE, "data", "raw")
CLEAN_DIR = os.path.join(BASE, "clean_data")

# Number of rows to sample from each file.
# Set to None to load the entire file (uses more RAM and time).
SAMPLE_ROWS = 1_000_000


# ── Helpers ───────────────────────────────────────────────────────────────────

def raw(filename):
    """Full path for a file in data/raw/."""
    return os.path.join(RAW_DIR, filename)


def out(filename):
    """Full path for a file in clean_data/."""
    return os.path.join(CLEAN_DIR, filename)


def load_tsv(filename, usecols, nrows=SAMPLE_ROWS):
    """
    Load a TSV file, keeping only the columns listed in usecols.
    Skips malformed rows instead of crashing.
    Raises a clear FileNotFoundError if the file is missing.
    """
    path = raw(filename)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"\n[X] File not found: {path}\n"
            "    Run  python scripts/download_data.py  first, or\n"
            "    manually place the extracted .tsv file in  data/raw/"
        )
    print(f"  Loading {filename} ...", end=" ", flush=True)
    df = pd.read_csv(
        path,
        sep="\t",
        usecols=usecols,
        nrows=nrows,
        low_memory=False,
        on_bad_lines="skip",
        encoding="utf-8",
    )
    print(f"{len(df):,} rows loaded.")
    return df


def load_tsv_optional(filename, usecols, nrows=SAMPLE_ROWS):
    """
    Same as load_tsv but returns None (instead of raising) if the file
    does not exist. Used for optional files like g_patent_abstract.tsv.
    """
    if not os.path.exists(raw(filename)):
        print(f"  [SKIP] {filename} not found (optional).")
        return None
    return load_tsv(filename, usecols, nrows)


# ── 1. PATENTS ────────────────────────────────────────────────────────────────
# g_patent.tsv columns (data dictionary p.30):
#   patent_id | patent_type | patent_date | patent_title |
#   wipo_kind | num_claims  | withdrawn   | filename
#
# NOTE: patent_abstract is NOT in g_patent.tsv.
#       It lives in the separate file g_patent_abstract.tsv.
# ─────────────────────────────────────────────────────────────────────────────
def clean_patents():
    print("\n[1/4] Cleaning patents ...")

    df = load_tsv(
        "g_patent.tsv",
        usecols=["patent_id", "patent_date", "patent_title"],
    )

    # Rename to match DB schema
    df.rename(columns={
        "patent_date":  "filing_date",
        "patent_title": "title",
    }, inplace=True)

    # Parse the date string, extract year, then store back as ISO string
    df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce")
    df["year"]        = df["filing_date"].dt.year.astype("Int64")
    df["filing_date"] = df["filing_date"].dt.strftime("%Y-%m-%d")

    df["title"] = df["title"].str.strip()

    # Try to merge abstracts from the separate optional file
    abstracts = load_tsv_optional(
        "g_patent_abstract.tsv",
        usecols=["patent_id", "patent_abstract"],
    )
    if abstracts is not None:
        abstracts.rename(columns={"patent_abstract": "abstract"}, inplace=True)
        df = df.merge(abstracts, on="patent_id", how="left")
    else:
        df["abstract"] = None   # column still present, values are NULL

    # Drop rows without a patent_id or title; remove exact duplicates
    df.dropna(subset=["patent_id", "title"], inplace=True)
    df.drop_duplicates(subset="patent_id", inplace=True)

    # Enforce final column order to match schema.sql
    df = df[["patent_id", "title", "abstract", "filing_date", "year"]]

    df.to_csv(out("clean_patents.csv"), index=False)
    print(f"  [OK] clean_patents.csv  -> {len(df):,} rows")
    return df


# ── 2. INVENTORS ──────────────────────────────────────────────────────────────
# g_inventor_disambiguated.tsv columns (data dictionary p.26):
#   patent_id | inventor_sequence | inventor_id |
#   disambig_inventor_name_first | disambig_inventor_name_last |
#   male_flag | attribution_status | location_id
#
# NOTE: inventor country is NOT stored directly in this file.
#       We get it by joining location_id → g_location_disambiguated → disambig_country.
#
# g_location_disambiguated.tsv columns (p.28):
#   location_id | disambig_city | disambig_state | disambig_country |
#   latitude | longitude | county | state_fips | county_fips
# ─────────────────────────────────────────────────────────────────────────────
def clean_inventors():
    print("\n[2/4] Cleaning inventors ...")

    inv = load_tsv(
        "g_inventor_disambiguated.tsv",
        usecols=[
            "inventor_id",
            "disambig_inventor_name_first",
            "disambig_inventor_name_last",
            "location_id",
        ],
    )

    # Build a single full-name column from first + last
    first       = inv["disambig_inventor_name_first"].fillna("").str.strip()
    last        = inv["disambig_inventor_name_last"].fillna("").str.strip()
    inv["name"] = (first + " " + last).str.strip()

    # Join location table to resolve location_id → country
    loc = load_tsv_optional(
        "g_location_disambiguated.tsv",
        usecols=["location_id", "disambig_country"],
    )
    if loc is not None:
        loc.rename(columns={"disambig_country": "country"}, inplace=True)
        inv = inv.merge(loc, on="location_id", how="left")
        inv["country"] = inv["country"].str.strip().str.upper()
    else:
        inv["country"] = None

    # Keep only DB schema columns; one row per unique inventor_id
    inv = inv[["inventor_id", "name", "country"]].copy()
    inv.dropna(subset=["inventor_id"], inplace=True)
    inv.drop_duplicates(subset="inventor_id", inplace=True)

    inv.to_csv(out("clean_inventors.csv"), index=False)
    print(f"  [OK] clean_inventors.csv  -> {len(inv):,} rows")
    return inv


# ── 3. COMPANIES (ASSIGNEES) ──────────────────────────────────────────────────
# g_assignee_disambiguated.tsv columns (data dictionary p.18):
#   patent_id | assignee_sequence | assignee_id |
#   disambig_assignee_individual_name_first |
#   disambig_assignee_individual_name_last  |
#   disambig_assignee_organization | assignee_type | location_id
#
# NOTE: disambig_assignee_organization holds the company name for corporate
#       assignees. Individual inventors who self-assign use the first/last
#       name fields instead. We prefer the org name when it exists.
# ─────────────────────────────────────────────────────────────────────────────
def clean_companies():
    print("\n[3/4] Cleaning companies (assignees) ...")

    df = load_tsv(
        "g_assignee_disambiguated.tsv",
        usecols=[
            "assignee_id",
            "disambig_assignee_organization",
            "disambig_assignee_individual_name_first",
            "disambig_assignee_individual_name_last",
        ],
    )

    # Prefer organization name; fall back to personal name for individuals
    org   = df["disambig_assignee_organization"].fillna("").str.strip()
    first = df["disambig_assignee_individual_name_first"].fillna("").str.strip()
    last  = df["disambig_assignee_individual_name_last"].fillna("").str.strip()
    df["name"] = org.where(org != "", (first + " " + last).str.strip())

    # Rename assignee_id → company_id to match DB schema
    df.rename(columns={"assignee_id": "company_id"}, inplace=True)

    df = df[["company_id", "name"]].copy()
    df.dropna(subset=["company_id", "name"], inplace=True)
    df = df[df["name"] != ""]                        # drop blank names
    df.drop_duplicates(subset="company_id", inplace=True)

    df.to_csv(out("clean_companies.csv"), index=False)
    print(f"  [OK] clean_companies.csv  -> {len(df):,} rows")
    return df


# ── 4. RELATIONSHIPS ──────────────────────────────────────────────────────────
# WHY we don't use g_persistent_inventor / g_persistent_assignee:
#   g_inventor_disambiguated already has patent_id + inventor_id on every row.
#   g_assignee_disambiguated already has patent_id + assignee_id on every row.
#   The persistent files only add cross-update ID tracking, which is not needed
#   for this project. Using the disambiguated files saves ~5 GB of downloads.
#
# g_inventor_disambiguated.tsv (p.26):
#   patent_id | inventor_id | ...
#
# g_assignee_disambiguated.tsv (p.18):
#   patent_id | assignee_id | ...
# ─────────────────────────────────────────────────────────────────────────────
def clean_relationships():
    print("\n[4/4] Cleaning relationships ...")

    # Patent → Inventor links (from inventor file directly)
    inv_rel = load_tsv(
        "g_inventor_disambiguated.tsv",
        usecols=["patent_id", "inventor_id"],
    )
    inv_rel.dropna(subset=["patent_id", "inventor_id"], inplace=True)

    # Patent → Company links (from assignee file directly)
    comp_rel = load_tsv(
        "g_assignee_disambiguated.tsv",
        usecols=["patent_id", "assignee_id"],
    )
    comp_rel.rename(columns={"assignee_id": "company_id"}, inplace=True)
    comp_rel.dropna(subset=["patent_id", "company_id"], inplace=True)

    # Left-join so every inventor row is kept even if no company assigned
    df = inv_rel.merge(comp_rel, on="patent_id", how="left")
    df.drop_duplicates(inplace=True)

    df.to_csv(out("clean_relationships.csv"), index=False)
    print(f"  [OK] clean_relationships.csv  -> {len(df):,} rows")
    return df


# ── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    os.makedirs(CLEAN_DIR, exist_ok=True)

    print("=" * 65)
    print("  Patent Data Cleaner")
    print("  Schema: PatentsView g_* files (Oct 2022 naming convention)")
    print("=" * 65)

    clean_patents()
    clean_inventors()
    clean_companies()
    clean_relationships()

    print("\n" + "=" * 65)
    print("  All files cleaned and saved to  clean_data/")
    print("  Next step -> python scripts/load_to_db.py")
    print("=" * 65)


if __name__ == "__main__":
    main()