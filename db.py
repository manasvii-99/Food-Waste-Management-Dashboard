import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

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

ALLOWED_FILTER_TABLES = {
    "providers": {"City", "Type"},
    "receivers": {"City", "Type"},
    "food_listings": {"Location", "Food_Type", "Meal_Type"},
    "claims": {"Status"},
}

INSIGHTS_QUERIES = {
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


def create_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Create a SQLite connection."""
    return sqlite3.connect(db_path, check_same_thread=False)


def initialize_database(
    conn: sqlite3.Connection, csv_tables: dict[str, Path] = CSV_TABLES
) -> None:
    """Create missing tables from CSVs and ensure performance indexes exist."""
    existing = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
    }
    for table_name, csv_path in csv_tables.items():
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
    if column not in ALLOWED_FILTER_TABLES.get(table, set()):
        raise ValueError(f"Unsupported filter column: {table}.{column}")
    rows = conn.execute(
        f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL ORDER BY {column};"
    ).fetchall()
    return [row[0] for row in rows]


def add_provider(
    conn: sqlite3.Connection, name: str, provider_type: str, address: str, city: str, contact: str
) -> int:
    """Insert a new provider and return its Provider_ID."""
    next_id = conn.execute(
        "SELECT COALESCE(MAX(Provider_ID), 0) + 1 FROM providers;"
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO providers (Provider_ID, Name, Type, Address, City, Contact)
        VALUES (?, ?, ?, ?, ?, ?);
        """,
        (int(next_id), name.strip(), provider_type.strip(), address.strip(), city.strip(), contact.strip()),
    )
    conn.commit()
    return int(next_id)


def add_receiver(
    conn: sqlite3.Connection, name: str, receiver_type: str, city: str, contact: str
) -> int:
    """Insert a new receiver and return its Receiver_ID."""
    next_id = conn.execute(
        "SELECT COALESCE(MAX(Receiver_ID), 0) + 1 FROM receivers;"
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO receivers (Receiver_ID, Name, Type, City, Contact)
        VALUES (?, ?, ?, ?, ?);
        """,
        (int(next_id), name.strip(), receiver_type.strip(), city.strip(), contact.strip()),
    )
    conn.commit()
    return int(next_id)


def add_food_listing(
    conn: sqlite3.Connection,
    provider_id: int,
    food_name: str,
    quantity: int,
    expiry_str: str,
    food_type: str,
    meal_type: str,
) -> int:
    """Insert a new food listing for an existing provider and return Food_ID."""
    if quantity <= 0:
        raise ValueError("Quantity must be greater than 0.")
    prov = conn.execute(
        "SELECT Type, City FROM providers WHERE Provider_ID = ?;", (int(provider_id),)
    ).fetchone()
    if prov is None:
        raise ValueError(f"Provider #{provider_id} not found.")

    next_id = conn.execute(
        "SELECT COALESCE(MAX(Food_ID), 0) + 1 FROM food_listings;"
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO food_listings
        (Food_ID, Food_Name, Quantity, Expiry_Date, Provider_ID, Provider_Type, Location, Food_Type, Meal_Type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            int(next_id),
            food_name.strip(),
            int(quantity),
            expiry_str,
            int(provider_id),
            prov[0],
            prov[1],
            food_type,
            meal_type,
        ),
    )
    conn.commit()
    return int(next_id)


def create_claim(
    conn: sqlite3.Connection,
    food_id: int,
    receiver_id: int,
    status: str = "Pending",
) -> int:
    """Create a claim linking a receiver to a food listing and return Claim_ID."""
    food = conn.execute(
        "SELECT Food_ID FROM food_listings WHERE Food_ID = ?;", (int(food_id),)
    ).fetchone()
    if food is None:
        raise ValueError(f"Food listing #{food_id} not found.")
    recv = conn.execute(
        "SELECT Receiver_ID FROM receivers WHERE Receiver_ID = ?;", (int(receiver_id),)
    ).fetchone()
    if recv is None:
        raise ValueError(f"Receiver #{receiver_id} not found.")

    next_id = conn.execute(
        "SELECT COALESCE(MAX(Claim_ID), 0) + 1 FROM claims;"
    ).fetchone()[0]
    now = datetime.now()
    timestamp_str = f"{now.month}/{now.day}/{now.year} {now.hour}:{now.minute:02d}"
    conn.execute(
        """
        INSERT INTO claims (Claim_ID, Food_ID, Receiver_ID, Status, Timestamp)
        VALUES (?, ?, ?, ?, ?);
        """,
        (int(next_id), int(food_id), int(receiver_id), status, timestamp_str),
    )
    conn.commit()
    return int(next_id)


def update_claim_status(conn: sqlite3.Connection, claim_id: int, new_status: str) -> None:
    """Update the status of an existing claim."""
    if new_status not in {"Pending", "Completed", "Cancelled"}:
        raise ValueError(f"Invalid claim status: {new_status}")
    conn.execute(
        "UPDATE claims SET Status = ? WHERE Claim_ID = ?;",
        (new_status, int(claim_id)),
    )
    conn.commit()


def count_linked_claims(conn: sqlite3.Connection, food_id: int) -> int:
    """Return the number of claims referencing a food listing."""
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM claims WHERE Food_ID = ?;", (int(food_id),)
        ).fetchone()[0]
    )


def delete_food_listing(
    conn: sqlite3.Connection, food_id: int, cascade_claims: bool = True
) -> int:
    """Delete a food listing and optionally its linked claims; returns deleted claims count."""
    deleted_claims = 0
    if cascade_claims:
        cur = conn.execute("DELETE FROM claims WHERE Food_ID = ?;", (int(food_id),))
        deleted_claims = cur.rowcount
    conn.execute("DELETE FROM food_listings WHERE Food_ID = ?;", (int(food_id),))
    conn.commit()
    return deleted_claims


def get_city_supply_demand(conn: sqlite3.Connection) -> pd.DataFrame:
    """Compare donated food supply and completed claims/receivers per city."""
    query = """
    WITH city_supply AS (
        SELECT Location AS City,
               COUNT(Food_ID) AS total_listings,
               COALESCE(SUM(Quantity), 0) AS total_supplied
        FROM food_listings
        GROUP BY Location
    ),
    city_receivers AS (
        SELECT City, COUNT(Receiver_ID) AS total_receivers
        FROM receivers
        GROUP BY City
    ),
    city_claimed AS (
        SELECT f.Location AS City,
               COUNT(c.Claim_ID) AS completed_claims,
               COALESCE(SUM(f.Quantity), 0) AS total_claimed
        FROM claims c
        JOIN food_listings f ON c.Food_ID = f.Food_ID
        WHERE c.Status = 'Completed'
        GROUP BY f.Location
    ),
    all_cities AS (
        SELECT City FROM city_supply
        UNION
        SELECT City FROM city_receivers
    )
    SELECT a.City,
           COALESCE(s.total_listings, 0) AS total_listings,
           COALESCE(s.total_supplied, 0) AS total_supplied,
           COALESCE(r.total_receivers, 0) AS total_receivers,
           COALESCE(cl.completed_claims, 0) AS completed_claims,
           COALESCE(cl.total_claimed, 0) AS total_claimed,
           COALESCE(s.total_supplied, 0) - COALESCE(cl.total_claimed, 0) AS unclaimed_gap
    FROM all_cities a
    LEFT JOIN city_supply s ON a.City = s.City
    LEFT JOIN city_receivers r ON a.City = r.City
    LEFT JOIN city_claimed cl ON a.City = cl.City
    ORDER BY total_supplied DESC, total_receivers DESC, a.City ASC;
    """
    return run_query(conn, query)


def get_rescue_summary(conn: sqlite3.Connection) -> dict[str, float | int]:
    """Return overall food units listed, rescued (completed claims), and rescue rate."""
    row = run_query(
        conn,
        """
        SELECT
            (SELECT COALESCE(SUM(Quantity), 0) FROM food_listings) AS total_listed_units,
            (
                SELECT COALESCE(SUM(f.Quantity), 0)
                FROM food_listings f
                WHERE EXISTS (
                    SELECT 1 FROM claims c
                    WHERE c.Food_ID = f.Food_ID AND c.Status = 'Completed'
                )
            ) AS rescued_units;
        """,
    ).iloc[0]
    listed = int(row["total_listed_units"])
    rescued = int(row["rescued_units"])
    unrescued = max(listed - rescued, 0)
    rate = (rescued / listed * 100.0) if listed > 0 else 0.0
    return {
        "total_listed_units": listed,
        "rescued_units": rescued,
        "unrescued_units": unrescued,
        "rescue_rate_pct": round(rate, 1),
    }

