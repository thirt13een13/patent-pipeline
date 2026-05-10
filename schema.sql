-- ============================================================
-- Global Patent Intelligence — Database Schema
-- ============================================================
-- Run order: patents → inventors → companies → relationships
-- (foreign key targets must exist before the referencing table)
-- ============================================================

CREATE TABLE IF NOT EXISTS patents (
    patent_id    TEXT PRIMARY KEY,  -- e.g. "10000000"
    title        TEXT,              -- patent_title from g_patent.tsv
    abstract     TEXT,              -- patent_abstract from g_patent_abstract.tsv
    filing_date  TEXT,              -- ISO date string "YYYY-MM-DD"
    year         INTEGER            -- extracted from filing_date for easy GROUP BY
);

CREATE TABLE IF NOT EXISTS inventors (
    inventor_id  TEXT PRIMARY KEY,  -- disambig inventor ID from PatentsView
    name         TEXT,              -- first + last name combined
    country      TEXT               -- resolved via location_id -> g_location_disambiguated
);

CREATE TABLE IF NOT EXISTS companies (
    company_id   TEXT PRIMARY KEY,  -- disambig assignee ID from PatentsView
    name         TEXT               -- organization name (or individual name if no org)
);

-- Relationships table links each patent to its inventors and (optionally) company.
-- One patent can have multiple inventors; each gets its own row.
-- company_id is nullable — not all patents have an assignee.
CREATE TABLE IF NOT EXISTS relationships (
    patent_id    TEXT,
    inventor_id  TEXT,
    company_id   TEXT,              -- NULL if patent has no assignee
    FOREIGN KEY (patent_id)   REFERENCES patents(patent_id),
    FOREIGN KEY (inventor_id) REFERENCES inventors(inventor_id),
    FOREIGN KEY (company_id)  REFERENCES companies(company_id)
);

-- ── Indexes ────────────────────────────────────────────────────────────────
-- These speed up the JOIN queries and GROUP BY operations significantly.

CREATE INDEX IF NOT EXISTS idx_rel_patent   ON relationships(patent_id);
CREATE INDEX IF NOT EXISTS idx_rel_inventor ON relationships(inventor_id);
CREATE INDEX IF NOT EXISTS idx_rel_company  ON relationships(company_id);
CREATE INDEX IF NOT EXISTS idx_patents_year ON patents(year);
CREATE INDEX IF NOT EXISTS idx_inv_country  ON inventors(country);