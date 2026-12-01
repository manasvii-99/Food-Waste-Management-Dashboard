import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "food_donation.db"

CSV_TABLES = {
    "providers": BASE_DIR / "providers_data (2).csv",
    "receivers": BASE_DIR / "receivers_data (1).csv",
    "food_listings": BASE_DIR / "food_listings_data.csv",
    "claims": BASE_DIR / "claims_data (1).csv",
}

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_providers_id ON providers(Provider_ID);",
    "CREATE INDEX IF NOT EXISTS idx_providers_city ON providers(City);",
    "CREATE INDEX IF NOT EXISTS idx_receivers_id ON receivers(Receiver_ID);",
    "CREATE INDEX IF NOT EXISTS idx_receivers_city ON receivers(City);",
    "CREATE INDEX IF NOT EXISTS idx_food_id ON food_listings(Food_ID);",
    "CREATE INDEX IF NOT EXISTS idx_food_provider ON food_listings(Provider_ID);",
    "CREATE INDEX IF NOT EXISTS idx_food_location ON food_listings(Location);",
    "CREATE INDEX IF NOT EXISTS idx_claims_id ON claims(Claim_ID);",
    "CREATE INDEX IF NOT EXISTS idx_claims_food ON claims(Food_ID);",
    "CREATE INDEX IF NOT EXISTS idx_claims_receiver ON claims(Receiver_ID);",
    "CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(Status);",
]

# 1. Page Config MUST be the absolute first Streamlit command
st.set_page_config(page_title="🍴 Food Waste Management Portal", layout="wide")


# 2. Database connection
@st.cache_resource
def get_connection() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, check_same_thread=False)


# 3. Initialize database only if required tables are missing
def initialize_database(conn: sqlite3.Connection) -> None:
    existing = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
    }
    for table_name, csv_path in CSV_TABLES.items():
        if table_name not in existing:
            df = pd.read_csv(csv_path)
            df.to_sql(table_name, conn, if_exists="replace", index=False)

    for stmt in INDEX_STATEMENTS:
        conn.execute(stmt)
    conn.commit()


conn = get_connection()
initialize_database(conn)

# 4. App UI Elements
st.title("🍴 Local Food Waste Management Dashboard")

# Sidebar navigation
menu = ["Providers", "Receivers", "Food Listings", "Claims", "Insights"]
choice = st.sidebar.selectbox("Navigate", menu)

if choice == "Providers":
    df = pd.read_sql_query("SELECT * FROM providers;", conn)
    st.subheader("Providers Data")
    st.dataframe(df, use_container_width=True)

elif choice == "Receivers":
    df = pd.read_sql_query("SELECT * FROM receivers;", conn)
    st.subheader("Receivers Data")
    st.dataframe(df, use_container_width=True)

elif choice == "Food Listings":
    df = pd.read_sql_query("SELECT * FROM food_listings;", conn)
    st.subheader("Food Listings Data")
    st.dataframe(df, use_container_width=True)

elif choice == "Claims":
    df = pd.read_sql_query("SELECT * FROM claims;", conn)
    st.subheader("Claims Data")
    st.dataframe(df, use_container_width=True)

# -----------------------------
# Insights (SQL Queries)
# -----------------------------
elif choice == "Insights":
    st.subheader("📊 Analysis & Insights")

    insights_queries = {
        "1️⃣ Food Providers per City": {
            "query": """
            SELECT City, COUNT(*) AS total_providers
            FROM providers
            GROUP BY City
            ORDER BY total_providers DESC, City ASC;
            """,
            "type": "table",
        },
        "2️⃣ Food Receivers per City": {
            "query": """
            SELECT City, COUNT(*) AS total_receivers
            FROM receivers
            GROUP BY City
            ORDER BY total_receivers DESC, City ASC;
            """,
            "type": "table",
        },
        "3️⃣ Food Contribution by Provider Type": {
            "query": """
            SELECT p.Type AS provider_type, SUM(f.Quantity) AS total_contribution
            FROM providers p
            JOIN food_listings f ON p.Provider_ID = f.Provider_ID
            GROUP BY p.Type
            ORDER BY total_contribution DESC;
            """,
            "type": "bar",
        },
        "4️⃣ Top 5 Receivers by Total Claimed": {
            "query": """
            SELECT r.Receiver_ID, r.Name, SUM(f.Quantity) AS total_claimed
            FROM receivers r
            JOIN claims c ON r.Receiver_ID = c.Receiver_ID
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            WHERE c.Status = 'Completed'
            GROUP BY r.Receiver_ID, r.Name
            ORDER BY total_claimed DESC
            LIMIT 5;
            """,
            "type": "table",
        },
        "5️⃣ Total Available Food": {
            "query": "SELECT COALESCE(SUM(Quantity), 0) AS total_available FROM food_listings;",
            "type": "metric",
            "metric_col": "total_available",
        },
        "6️⃣ City with Highest Food Listings": {
            "query": """
            SELECT p.City, COUNT(f.Food_ID) AS total_listings
            FROM providers p
            JOIN food_listings f ON p.Provider_ID = f.Provider_ID
            GROUP BY p.City
            ORDER BY total_listings DESC
            LIMIT 1;
            """,
            "type": "table",
        },
        "7️⃣ Most Common Food Types": {
            "query": """
            SELECT Food_Type AS food_type, COUNT(*) AS count_food
            FROM food_listings
            GROUP BY Food_Type
            ORDER BY count_food DESC;
            """,
            "type": "bar",
        },
        "8️⃣ Food Claims per Item": {
            "query": """
            SELECT f.Food_Name, COUNT(c.Claim_ID) AS total_claims
            FROM claims c
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            GROUP BY f.Food_Name
            ORDER BY total_claims DESC;
            """,
            "type": "table",
        },
        "9️⃣ Provider with Most Successful Claims": {
            "query": """
            SELECT p.Provider_ID, p.Name, COUNT(c.Claim_ID) AS successful_claims
            FROM claims c
            JOIN food_listings f ON f.Food_ID = c.Food_ID
            JOIN providers p ON p.Provider_ID = f.Provider_ID
            WHERE c.Status = 'Completed'
            GROUP BY p.Provider_ID, p.Name
            ORDER BY successful_claims DESC
            LIMIT 1;
            """,
            "type": "table",
        },
        "🔟 Claim Status Distribution (%)": {
            "query": """
            SELECT Status,
                   COUNT(*) AS total_claims,
                   ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM claims), 2) AS percentage
            FROM claims
            GROUP BY Status
            ORDER BY total_claims DESC;
            """,
            "type": "table",
        },
        "11️⃣ Average Quantity Claimed per Receiver": {
            "query": """
            SELECT r.Receiver_ID, r.Name, ROUND(AVG(f.Quantity), 2) AS avg_claimed
            FROM claims c
            JOIN receivers r ON c.Receiver_ID = r.Receiver_ID
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            WHERE c.Status = 'Completed'
            GROUP BY r.Receiver_ID, r.Name
            ORDER BY avg_claimed DESC;
            """,
            "type": "table",
        },
        "12️⃣ Most Claimed Meal Type": {
            "query": """
            SELECT f.Meal_Type, SUM(f.Quantity) AS total_claimed
            FROM claims c
            JOIN food_listings f ON c.Food_ID = f.Food_ID
            WHERE c.Status = 'Completed'
            GROUP BY f.Meal_Type
            ORDER BY total_claimed DESC
            LIMIT 1;
            """,
            "type": "table",
        },
        "13️⃣ Total Quantity Donated by Provider": {
            "query": """
            SELECT p.Provider_ID, p.Name, SUM(f.Quantity) AS total_donated
            FROM providers p
            JOIN food_listings f ON p.Provider_ID = f.Provider_ID
            GROUP BY p.Provider_ID, p.Name
            ORDER BY total_donated DESC;
            """,
            "type": "table",
        },
    }

    selected_insight = st.sidebar.selectbox("Choose an Insight", list(insights_queries.keys()))
    data_info = insights_queries[selected_insight]
    df = pd.read_sql_query(data_info["query"], conn)

    if data_info["type"] == "table":
        st.dataframe(df, use_container_width=True)
    elif data_info["type"] == "bar":
        if df.empty:
            st.info("No data available for this insight.")
        else:
            st.bar_chart(df.set_index(df.columns[0]))
    elif data_info["type"] == "metric":
        value = int(df[data_info["metric_col"]].iloc[0]) if not df.empty else 0
        st.metric(selected_insight, value)
