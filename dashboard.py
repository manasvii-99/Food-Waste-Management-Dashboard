import sqlite3
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from db import (
    INSIGHTS_QUERIES,
    add_food_listing,
    add_provider,
    add_receiver,
    count_linked_claims,
    create_claim,
    create_connection,
    delete_food_listing,
    get_city_supply_demand,
    get_distinct_values,
    get_rescue_summary,
    initialize_database,
    run_query,
    update_claim_status,
)

st.set_page_config(page_title="🍴 Food Waste Management Portal", layout="wide")


@st.cache_resource
def get_connection() -> sqlite3.Connection:
    """Return a cached SQLite connection."""
    return create_connection()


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

    rescue = get_rescue_summary(conn)
    completion_rate = (
        (kpis["completed_claims"] / kpis["total_claims"] * 100.0)
        if kpis["total_claims"] > 0
        else 0.0
    )

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("Providers", f"{int(kpis['total_providers']):,}")
    col2.metric("Receivers", f"{int(kpis['total_receivers']):,}")
    col3.metric("Total Food Units", f"{int(kpis['total_food_qty']):,}")
    col4.metric("Rescued Units", f"{rescue['rescued_units']:,}", f"{rescue['rescue_rate_pct']}% rate")
    col5.metric("Total Claims", f"{int(kpis['total_claims']):,}")
    col6.metric("Claim Completion", f"{completion_rate:.1f}%")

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


def render_supply_demand(conn: sqlite3.Connection) -> None:
    """Render city-level supply vs. demand and unclaimed surplus gap."""
    st.subheader("🏙️ City Supply vs. Demand Gap")
    df = get_city_supply_demand(conn)
    if df.empty:
        st.info("No city supply/demand data available.")
        return

    top_n = st.slider("Top Cities to Chart (by Supply)", min_value=5, max_value=30, value=15)
    top_df = df.head(top_n).melt(
        id_vars=["City"],
        value_vars=["total_supplied", "total_claimed"],
        var_name="Metric",
        value_name="Units",
    )
    top_df["Metric"] = top_df["Metric"].map(
        {"total_supplied": "Supplied Units", "total_claimed": "Claimed Units (Completed)"}
    )

    chart = (
        alt.Chart(top_df)
        .mark_bar()
        .encode(
            x=alt.X("City:N", sort="-y", title="City"),
            y=alt.Y("Units:Q", title="Food Units"),
            xOffset="Metric:N",
            color=alt.Color("Metric:N", title="Metric"),
            tooltip=["City", "Metric", "Units"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    search = st.text_input("Filter by City", "")
    view_df = (
        df[df["City"].str.contains(search.strip(), case=False, na=False)]
        if search.strip()
        else df
    )
    st.dataframe(view_df, use_container_width=True)
    st.download_button(
        label="⬇️ Download Supply vs. Demand CSV",
        data=view_df.to_csv(index=False).encode("utf-8"),
        file_name="city_supply_demand.csv",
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
    st.dataframe(priority.drop(columns=["parsed_expiry"]), use_container_width=True)


def render_manage_data(conn: sqlite3.Connection) -> None:
    """Provide forms for CRUD operations across listings, claims, providers, and receivers."""
    st.subheader("🛠️ Manage Listings, Claims & Partners")
    tab_add, tab_new_claim, tab_claim, tab_partner, tab_delete = st.tabs(
        [
            "➕ Add Listing",
            "🤝 Create Claim",
            "🔄 Update Claim Status",
            "👥 Add Provider / Receiver",
            "🗑️ Delete Listing",
        ]
    )

    with tab_add:
        providers = run_query(
            conn, "SELECT Provider_ID, Name, Type, City FROM providers ORDER BY Provider_ID;"
        )
        if providers.empty:
            st.warning("No providers found.")
        else:
            provider_map = {
                f"{row.Provider_ID} - {row.Name} ({row.City})": row.Provider_ID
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
                if st.form_submit_button("Add Listing"):
                    if not food_name.strip():
                        st.error("Food Name is required.")
                    else:
                        expiry_str = f"{expiry.month}/{expiry.day}/{expiry.year}"
                        new_id = add_food_listing(
                            conn,
                            provider_id=int(provider_map[selected_label]),
                            food_name=food_name,
                            quantity=int(quantity),
                            expiry_str=expiry_str,
                            food_type=food_type,
                            meal_type=meal_type,
                        )
                        st.success(f"Added listing #{new_id}: {food_name.strip()}")

    with tab_new_claim:
        listings = run_query(
            conn, "SELECT Food_ID, Food_Name, Quantity, Location FROM food_listings ORDER BY Food_ID;"
        )
        receivers = run_query(
            conn, "SELECT Receiver_ID, Name, City FROM receivers ORDER BY Receiver_ID;"
        )
        if listings.empty or receivers.empty:
            st.warning("Both food listings and receivers are required to create a claim.")
        else:
            food_map = {
                f"#{row.Food_ID} - {row.Food_Name} ({row.Quantity} units, {row.Location})": row.Food_ID
                for row in listings.itertuples()
            }
            recv_map = {
                f"#{row.Receiver_ID} - {row.Name} ({row.City})": row.Receiver_ID
                for row in receivers.itertuples()
            }
            with st.form("create_claim_form"):
                food_label = st.selectbox("Food Listing", list(food_map.keys()))
                recv_label = st.selectbox("Receiver", list(recv_map.keys()))
                status = st.selectbox("Initial Status", ["Pending", "Completed"])
                if st.form_submit_button("Create Claim"):
                    cid = create_claim(
                        conn,
                        food_id=int(food_map[food_label]),
                        receiver_id=int(recv_map[recv_label]),
                        status=status,
                    )
                    st.success(f"Created claim #{cid} ({status}).")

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
                    update_claim_status(conn, int(claim_id), new_status)
                    st.success(f"Claim #{claim_id} updated to {new_status}.")

    with tab_partner:
        p_col, r_col = st.columns(2)
        with p_col:
            st.markdown("#### Register Provider")
            with st.form("add_provider_form"):
                p_name = st.text_input("Provider Name")
                p_type = st.selectbox(
                    "Provider Type", ["Restaurant", "Grocery Store", "Supermarket", "Catering Service"]
                )
                p_addr = st.text_input("Address")
                p_city = st.text_input("City")
                p_contact = st.text_input("Contact")
                if st.form_submit_button("Add Provider"):
                    if not p_name.strip() or not p_city.strip():
                        st.error("Provider Name and City are required.")
                    else:
                        pid = add_provider(conn, p_name, p_type, p_addr, p_city, p_contact)
                        st.success(f"Registered Provider #{pid}: {p_name.strip()}")

        with r_col:
            st.markdown("#### Register Receiver")
            with st.form("add_receiver_form"):
                r_name = st.text_input("Receiver Name")
                r_type = st.selectbox("Receiver Type", ["NGO", "Shelter", "Charity", "Individual"])
                r_city = st.text_input("City", key="recv_city")
                r_contact = st.text_input("Contact", key="recv_contact")
                if st.form_submit_button("Add Receiver"):
                    if not r_name.strip() or not r_city.strip():
                        st.error("Receiver Name and City are required.")
                    else:
                        rid = add_receiver(conn, r_name, r_type, r_city, r_contact)
                        st.success(f"Registered Receiver #{rid}: {r_name.strip()}")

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
                fid = int(listing_map[target])
                linked = count_linked_claims(conn, fid)
                if linked:
                    st.warning(f"This listing has {linked} linked claim(s) that will also be removed.")
                confirm = st.checkbox("I confirm deleting this food listing")
                if st.form_submit_button("Delete Listing"):
                    if not confirm:
                        st.warning("Please check the confirmation box first.")
                    else:
                        removed_claims = delete_food_listing(conn, fid, cascade_claims=True)
                        st.success(
                            f"Deleted listing #{fid} (and {removed_claims} linked claim(s))."
                        )


def render_insights(conn: sqlite3.Connection) -> None:
    """Render the 13 curated SQL insights."""
    st.subheader("📊 SQL Analysis & Insights")

    selected_insight = st.sidebar.selectbox("Choose an Insight", list(INSIGHTS_QUERIES.keys()))
    data_info = INSIGHTS_QUERIES[selected_insight]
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
        "Supply vs. Demand",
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
    elif choice == "Supply vs. Demand":
        render_supply_demand(conn)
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
