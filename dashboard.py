import sqlite3
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "food_donation.db"
DATA_DIR = BASE_DIR / "data"

CSV_TABLES = {
    "providers": DATA_DIR / "providers.csv",
    "receivers": DATA_DIR / "receivers.csv",
    "food_listings": DATA_DIR / "food_listings.csv",
    "claims": DATA_DIR / "claims.csv",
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

st.set_page_config(page_title="🍴 Food Waste Management Portal", layout="wide")


@st.cache_resource
def get_connection() -> sqlite3.Connection:
    """Return a cached SQLite connection."""
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def initialize_database(conn: sqlite3.Connection) -> None:
    """Create missing tables from CSVs and ensure performance indexes exist."""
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


def run_query(conn: sqlite3.Connection, query: str, params: tuple = ()) -> pd.DataFrame:
    """Execute a parameterized SQL read query and return a DataFrame."""
    return pd.read_sql_query(query, conn, params=params)


def get_distinct_values(conn: sqlite3.Connection, table: str, column: str) -> list[str]:
    """Return sorted non-null distinct values for a whitelisted table/column."""
    rows = conn.execute(
        f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL ORDER BY {column};"
    ).fetchall()
    return [row[0] for row in rows]


def render_overview(conn: sqlite3.Connection) -> None:
    """Render high-level KPI metrics and visual summaries."""
    st.subheader("📈 Operational Overview")

    kpis = run_query(
        conn,
        """
        SELECT
            (SELECT COUNT(*) FROM providers) AS total_providers,
            (SELECT COUNT(*) FROM receivers) AS total_receivers,
            (SELECT COALESCE(SUM(Quantity), 0) FROM food_listings) AS total_food_qty,
            (SELECT COUNT(*) FROM claims) AS total_claims,
            (SELECT COUNT(*) FROM claims WHERE Status = 'Completed') AS completed_claims
        """,
    ).iloc[0]

    completion_rate = (
        (kpis["completed_claims"] / kpis["total_claims"] * 100.0)
        if kpis["total_claims"] > 0
        else 0.0
    )

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Providers", f"{int(kpis['total_providers']):,}")
    col2.metric("Receivers", f"{int(kpis['total_receivers']):,}")
    col3.metric("Total Food Units", f"{int(kpis['total_food_qty']):,}")
    col4.metric("Total Claims", f"{int(kpis['total_claims']):,}")
    col5.metric("Completion Rate", f"{completion_rate:.1f}%")

    st.divider()

    left, right = st.columns(2)
    with left:
        st.markdown("#### Food Contribution by Provider Type")
        contrib_df = run_query(
            conn,
            """
            SELECT p.Type AS provider_type, SUM(f.Quantity) AS total_quantity
            FROM providers p
            JOIN food_listings f ON p.Provider_ID = f.Provider_ID
            GROUP BY p.Type
            ORDER BY total_quantity DESC;
            """,
        )
        if not contrib_df.empty:
            chart = (
                alt.Chart(contrib_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("provider_type:N", sort="-y", title="Provider Type"),
                    y=alt.Y("total_quantity:Q", title="Total Quantity"),
                    color=alt.Color("provider_type:N", legend=None),
                    tooltip=["provider_type", "total_quantity"],
                )
            )
            st.altair_chart(chart, use_container_width=True)

    with right:
        st.markdown("#### Claim Status Distribution")
        status_df = run_query(
            conn,
            """
            SELECT Status, COUNT(*) AS count
            FROM claims
            GROUP BY Status
            ORDER BY count DESC;
            """,
        )
        if not status_df.empty:
            donut = (
                alt.Chart(status_df)
                .mark_arc(innerRadius=55)
                .encode(
                    theta=alt.Theta("count:Q"),
                    color=alt.Color("Status:N", title="Status"),
                    tooltip=["Status", "count"],
                )
            )
            st.altair_chart(donut, use_container_width=True)

    left2, right2 = st.columns(2)
    with left2:
        st.markdown("#### Food Listings by Meal Type & Food Type")
        meal_df = run_query(
            conn,
            """
            SELECT Meal_Type, Food_Type, SUM(Quantity) AS total_quantity
            FROM food_listings
            GROUP BY Meal_Type, Food_Type;
            """,
        )
        if not meal_df.empty:
            stacked = (
                alt.Chart(meal_df)
                .mark_bar()
                .encode(
                    x=alt.X("Meal_Type:N", title="Meal Type"),
                    y=alt.Y("total_quantity:Q", title="Total Quantity"),
                    color=alt.Color("Food_Type:N", title="Food Type"),
                    tooltip=["Meal_Type", "Food_Type", "total_quantity"],
                )
            )
            st.altair_chart(stacked, use_container_width=True)

    with right2:
        st.markdown("#### Daily Claims Trend")
        claims_df = run_query(conn, "SELECT Timestamp, Status FROM claims;")
        if not claims_df.empty:
            claims_df["claim_date"] = pd.to_datetime(
                claims_df["Timestamp"], format="mixed", errors="coerce"
            ).dt.date
            daily = (
                claims_df.dropna(subset=["claim_date"])
                .groupby(["claim_date", "Status"])
                .size()
                .reset_index(name="claims")
            )
            if not daily.empty:
                line = (
                    alt.Chart(daily)
                    .mark_line(point=True)
                    .encode(
                        x=alt.X("claim_date:T", title="Date"),
                        y=alt.Y("claims:Q", title="Claims"),
                        color=alt.Color("Status:N", title="Status"),
                        tooltip=["claim_date:T", "Status:N", "claims:Q"],
                    )
                )
                st.altair_chart(line, use_container_width=True)


def render_filtered_table(
    conn: sqlite3.Connection,
    title: str,
    base_query: str,
    filters: list[tuple[str, list[str], str]],
    search_col: str | None = None,
    filename: str = "export.csv",
) -> None:
    """Render a filterable data table with search and CSV export."""
    st.subheader(title)

    clauses = []
    params: list[str] = []

    cols = st.columns(len(filters) + (1 if search_col else 0))
    for idx, (label, options, sql_col) in enumerate(filters):
        selected = cols[idx].multiselect(label, options)
        if selected:
            placeholders = ", ".join("?" for _ in selected)
            clauses.append(f"{sql_col} IN ({placeholders})")
            params.extend(selected)

    if search_col:
        term = cols[-1].text_input(f"Search {search_col}", "")
        if term.strip():
            clauses.append(f"LOWER({search_col}) LIKE ?")
            params.append(f"%{term.strip().lower()}%")

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    df = run_query(conn, f"{base_query}{where_sql};", tuple(params))

    st.caption(f"Showing {len(df):,} record(s)")
    st.dataframe(df, use_container_width=True)
    st.download_button(
        label="⬇️ Download filtered CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )


def render_expiry_tracker(conn: sqlite3.Connection) -> None:
    """Identify expired and soon-to-expire food listings."""
    st.subheader("⏳ Expiry & Waste Risk Tracker")
    df = run_query(
        conn,
        """
        SELECT f.Food_ID, f.Food_Name, f.Quantity, f.Expiry_Date,
               f.Food_Type, f.Meal_Type, f.Location, p.Name AS Provider_Name
        FROM food_listings f
        LEFT JOIN providers p ON f.Provider_ID = p.Provider_ID;
        """,
    )
    if df.empty:
        st.info("No food listings available.")
        return

    df["parsed_expiry"] = pd.to_datetime(df["Expiry_Date"], format="mixed", errors="coerce").dt.date
    valid = df.dropna(subset=["parsed_expiry"]).copy()

    default_ref = valid["parsed_expiry"].min() if not valid.empty else date.today()
    col1, col2 = st.columns(2)
    ref_date = col1.date_input("Reference Date", value=default_ref)
    window_days = col2.slider("Expiring Within (Days)", min_value=1, max_value=30, value=3)

    valid["days_remaining"] = (valid["parsed_expiry"] - ref_date).apply(lambda d: d.days)
    expired = valid[valid["days_remaining"] < 0]
    expiring_soon = valid[(valid["days_remaining"] >= 0) & (valid["days_remaining"] <= window_days)]

    m1, m2, m3 = st.columns(3)
    m1.metric("Expired Listings", len(expired), f"{int(expired['Quantity'].sum()):,} units")
    m2.metric(
        f"Expiring in ≤ {window_days}d",
        len(expiring_soon),
        f"{int(expiring_soon['Quantity'].sum()):,} units",
    )
    m3.metric("Safe Listings", len(valid[valid["days_remaining"] > window_days]))

    st.markdown("#### Priority Listings (Sorted by Earliest Expiry)")
    priority = valid[valid["days_remaining"] <= window_days].sort_values("days_remaining")
    st.dataframe(
        priority.drop(columns=["parsed_expiry"]),
        use_container_width=True,
    )


def render_manage_data(conn: sqlite3.Connection) -> None:
    """Provide forms to add food listings, update claim status, or delete listings."""
    st.subheader("🛠️ Manage Listings & Claims")
    tab_add, tab_claim, tab_delete = st.tabs(
        ["➕ Add Food Listing", "🔄 Update Claim Status", "🗑️ Delete Food Listing"]
    )

    with tab_add:
        providers = run_query(
            conn, "SELECT Provider_ID, Name, Type, City FROM providers ORDER BY Provider_ID;"
        )
        if providers.empty:
            st.warning("No providers found.")
        else:
            provider_map = {
                f"{row.Provider_ID} - {row.Name} ({row.City})": row
                for row in providers.itertuples()
            }
            with st.form("add_food_form"):
                selected_label = st.selectbox("Provider", list(provider_map.keys()))
                food_name = st.text_input("Food Name")
                col1, col2 = st.columns(2)
                quantity = col1.number_input("Quantity", min_value=1, step=1, value=10)
                expiry = col2.date_input("Expiry Date", value=date.today())
                col3, col4 = st.columns(2)
                food_type = col3.selectbox("Food Type", ["Vegetarian", "Non-Vegetarian", "Vegan"])
                meal_type = col4.selectbox(
                    "Meal Type", ["Breakfast", "Lunch", "Dinner", "Snacks"]
                )
                submitted = st.form_submit_button("Add Listing")

                if submitted:
                    if not food_name.strip():
                        st.error("Food Name is required.")
                    else:
                        prov = provider_map[selected_label]
                        next_id = conn.execute(
                            "SELECT COALESCE(MAX(Food_ID), 0) + 1 FROM food_listings;"
                        ).fetchone()[0]
                        expiry_str = f"{expiry.month}/{expiry.day}/{expiry.year}"
                        conn.execute(
                            """
                            INSERT INTO food_listings
                            (Food_ID, Food_Name, Quantity, Expiry_Date, Provider_ID, Provider_Type, Location, Food_Type, Meal_Type)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                next_id,
                                food_name.strip(),
                                int(quantity),
                                expiry_str,
                                int(prov.Provider_ID),
                                prov.Type,
                                prov.City,
                                food_type,
                                meal_type,
                            ),
                        )
                        conn.commit()
                        st.success(f"Added listing #{next_id}: {food_name.strip()}")

    with tab_claim:
        claims = run_query(
            conn, "SELECT Claim_ID, Food_ID, Receiver_ID, Status FROM claims ORDER BY Claim_ID;"
        )
        if claims.empty:
            st.warning("No claims found.")
        else:
            with st.form("update_claim_form"):
                claim_id = st.selectbox("Claim ID", claims["Claim_ID"].tolist())
                current_status = claims.loc[claims["Claim_ID"] == claim_id, "Status"].iloc[0]
                st.caption(f"Current Status: **{current_status}**")
                new_status = st.selectbox("New Status", ["Pending", "Completed", "Cancelled"])
                if st.form_submit_button("Update Status"):
                    conn.execute(
                        "UPDATE claims SET Status = ? WHERE Claim_ID = ?;",
                        (new_status, int(claim_id)),
                    )
                    conn.commit()
                    st.success(f"Claim #{claim_id} updated to {new_status}.")

    with tab_delete:
        listings = run_query(
            conn, "SELECT Food_ID, Food_Name, Quantity, Location FROM food_listings ORDER BY Food_ID;"
        )
        if listings.empty:
            st.info("No food listings to delete.")
        else:
            listing_map = {
                f"#{row.Food_ID} - {row.Food_Name} ({row.Quantity} units, {row.Location})": row.Food_ID
                for row in listings.itertuples()
            }
            with st.form("delete_food_form"):
                target = st.selectbox("Listing to Delete", list(listing_map.keys()))
                confirm = st.checkbox("I confirm deleting this food listing")
                if st.form_submit_button("Delete Listing"):
                    if not confirm:
                        st.warning("Please check the confirmation box first.")
                    else:
                        fid = int(listing_map[target])
                        conn.execute("DELETE FROM food_listings WHERE Food_ID = ?;", (fid,))
                        conn.commit()
                        st.success(f"Deleted listing #{fid}.")


def render_insights(conn: sqlite3.Connection) -> None:
    """Render the 13 curated SQL insights."""
    st.subheader("📊 SQL Analysis & Insights")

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
            "type": "bar",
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
    df = run_query(conn, data_info["query"])

    if data_info["type"] == "table":
        st.dataframe(df, use_container_width=True)
    elif data_info["type"] == "bar":
        if df.empty:
            st.info("No data available for this insight.")
        else:
            st.bar_chart(df.set_index(df.columns[0]))
            st.dataframe(df, use_container_width=True)
    elif data_info["type"] == "metric":
        value = int(df[data_info["metric_col"]].iloc[0]) if not df.empty else 0
        st.metric(selected_insight, f"{value:,}")

    with st.expander("View SQL Query"):
        st.code(data_info["query"].strip(), language="sql")


def main() -> None:
    conn = get_connection()
    initialize_database(conn)

    st.title("🍴 Local Food Waste Management Dashboard")

    menu = [
        "Overview",
        "Providers",
        "Receivers",
        "Food Listings",
        "Claims",
        "Expiry & Waste Risk",
        "Manage Data",
        "Insights",
    ]
    choice = st.sidebar.selectbox("Navigate", menu)

    if choice == "Overview":
        render_overview(conn)
    elif choice == "Providers":
        render_filtered_table(
            conn,
            "Providers Data",
            "SELECT * FROM providers",
            [
                ("City", get_distinct_values(conn, "providers", "City"), "City"),
                ("Type", get_distinct_values(conn, "providers", "Type"), "Type"),
            ],
            search_col="Name",
            filename="providers_filtered.csv",
        )
    elif choice == "Receivers":
        render_filtered_table(
            conn,
            "Receivers Data",
            "SELECT * FROM receivers",
            [
                ("City", get_distinct_values(conn, "receivers", "City"), "City"),
                ("Type", get_distinct_values(conn, "receivers", "Type"), "Type"),
            ],
            search_col="Name",
            filename="receivers_filtered.csv",
        )
    elif choice == "Food Listings":
        render_filtered_table(
            conn,
            "Food Listings Data",
            "SELECT * FROM food_listings",
            [
                ("Location", get_distinct_values(conn, "food_listings", "Location"), "Location"),
                ("Food Type", get_distinct_values(conn, "food_listings", "Food_Type"), "Food_Type"),
                ("Meal Type", get_distinct_values(conn, "food_listings", "Meal_Type"), "Meal_Type"),
            ],
            search_col="Food_Name",
            filename="food_listings_filtered.csv",
        )
    elif choice == "Claims":
        render_filtered_table(
            conn,
            "Claims Data",
            "SELECT * FROM claims",
            [("Status", get_distinct_values(conn, "claims", "Status"), "Status")],
            filename="claims_filtered.csv",
        )
    elif choice == "Expiry & Waste Risk":
        render_expiry_tracker(conn)
    elif choice == "Manage Data":
        render_manage_data(conn)
    elif choice == "Insights":
        render_insights(conn)


if __name__ == "__main__":
    main()
