"""
dashboard.py  — Patent Intelligence Dashboard
Run with:  streamlit run dashboard.py
"""

import os
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st

# ── Config ────────────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "patents.db")

st.set_page_config(
    page_title="Global Patent Intelligence",
    page_icon="🔬",
    layout="wide"
)

# ── DB Connection ─────────────────────────────────────────────────────────────
@st.cache_resource
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

@st.cache_data
def query(sql):
    return pd.read_sql_query(sql, get_conn())

# ── Sidebar Filters ───────────────────────────────────────────────────────────
st.sidebar.title("🔬 Patent Intelligence")
st.sidebar.markdown("---")
year_min, year_max = st.sidebar.slider("Year Range", 1980, 2025, (2000, 2025))
top_n = st.sidebar.selectbox("Top N results", [10, 15, 20], index=0)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🌍 Global Patent Intelligence Dashboard")
st.caption("Source: PatentsView — USPTO Granted Patent Disambiguated Data")
st.markdown("---")

# ── KPI Cards ─────────────────────────────────────────────────────────────────
total_patents   = query("SELECT COUNT(*) AS n FROM patents").iloc[0]["n"]
total_inventors = query("SELECT COUNT(DISTINCT inventor_id) AS n FROM inventors").iloc[0]["n"]
total_companies = query("SELECT COUNT(DISTINCT company_id) AS n FROM companies").iloc[0]["n"]
total_countries = query("SELECT COUNT(DISTINCT country) AS n FROM inventors WHERE country IS NOT NULL AND country != ''").iloc[0]["n"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("📄 Total Patents",   f"{total_patents:,}")
c2.metric("🧑‍🔬 Total Inventors", f"{total_inventors:,}")
c3.metric("🏢 Total Companies", f"{total_companies:,}")
c4.metric("🌐 Countries",       f"{total_countries:,}")

st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 Trends Over Time",
    "🧑‍🔬 Top Inventors",
    "🏢 Top Companies",
    "🌍 Country Map"
])

# ── Tab 1: Trends Over Time ───────────────────────────────────────────────────
with tab1:
    st.subheader("Patent Filings Per Year")
    df_trends = query(f"""
        SELECT year, COUNT(*) AS patents_filed
        FROM patents
        WHERE year BETWEEN {year_min} AND {year_max}
        GROUP BY year ORDER BY year
    """)
    if df_trends.empty:
        st.warning("No data for the selected year range.")
    else:
        fig = px.area(
            df_trends, x="year", y="patents_filed",
            labels={"year": "Year", "patents_filed": "Patents Filed"},
            color_discrete_sequence=["#2563eb"]
        )
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)

# ── Tab 2: Top Inventors ──────────────────────────────────────────────────────
with tab2:
    st.subheader(f"Top {top_n} Inventors by Patent Count")
    df_inv = query(f"""
        SELECT i.name AS inventor_name, i.country, COUNT(r.patent_id) AS patents
        FROM relationships r
        JOIN inventors i ON r.inventor_id = i.inventor_id
        GROUP BY r.inventor_id
        ORDER BY patents DESC
        LIMIT {top_n}
    """)
    col1, col2 = st.columns([3, 2])
    with col1:
        fig = px.bar(
            df_inv.iloc[::-1], x="patents", y="inventor_name",
            orientation="h", color="patents",
            color_continuous_scale="Blues",
            labels={"inventor_name": "Inventor", "patents": "Patents"}
        )
        fig.update_layout(coloraxis_showscale=False, yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.dataframe(df_inv.reset_index(drop=True), use_container_width=True)

# ── Tab 3: Top Companies ──────────────────────────────────────────────────────
with tab3:
    st.subheader(f"Top {top_n} Companies by Patent Count")
    df_comp = query(f"""
        SELECT c.name AS company_name, COUNT(r.patent_id) AS patents
        FROM relationships r
        JOIN companies c ON r.company_id = c.company_id
        WHERE c.name IS NOT NULL AND c.name != ''
        GROUP BY r.company_id
        ORDER BY patents DESC
        LIMIT {top_n}
    """)
    col1, col2 = st.columns([3, 2])
    with col1:
        fig = px.bar(
            df_comp.iloc[::-1], x="patents", y="company_name",
            orientation="h", color="patents",
            color_continuous_scale="Blues",
            labels={"company_name": "Company", "patents": "Patents"}
        )
        fig.update_layout(coloraxis_showscale=False, yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.dataframe(df_comp.reset_index(drop=True), use_container_width=True)

# ── Tab 4: Country Map ────────────────────────────────────────────────────────
with tab4:
    st.subheader("Inventor Distribution by Country")
    df_map = query("""
        SELECT country, COUNT(DISTINCT inventor_id) AS inventor_count
        FROM inventors
        WHERE country IS NOT NULL AND country != ''
        GROUP BY country
        ORDER BY inventor_count DESC
    """)
    fig = px.choropleth(
        df_map,
        locations="country",
        locationmode="ISO-3",        # your clean_data uses 2-letter codes — change to "ISO-2" if needed
        color="inventor_count",
        color_continuous_scale="Blues",
        labels={"inventor_count": "Inventors"},
        title="Inventors per Country"
    )
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Top Countries (Bar Chart)")
    fig2 = px.bar(
        df_map.head(15), x="country", y="inventor_count",
        color="inventor_count", color_continuous_scale="Blues",
        labels={"country": "Country", "inventor_count": "Inventors"}
    )
    fig2.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig2, use_container_width=True)