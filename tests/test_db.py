import unittest

import db


class TestFoodWasteDB(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.create_connection(":memory:")
        db.initialize_database(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    def test_initialize_database_loads_all_tables(self) -> None:
        tables = {
            row[0]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        self.assertEqual(tables, {"providers", "receivers", "food_listings", "claims"})
        for table in tables:
            count = self.conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
            self.assertEqual(count, 1000)

    def test_all_insights_queries_execute_and_return_data(self) -> None:
        for title, spec in db.INSIGHTS_QUERIES.items():
            with self.subTest(insight=title):
                df = db.run_query(self.conn, spec["query"])
                self.assertFalse(df.empty, f"{title} returned empty DataFrame")

    def test_get_distinct_values_whitelist(self) -> None:
        statuses = db.get_distinct_values(self.conn, "claims", "Status")
        self.assertEqual(set(statuses), {"Cancelled", "Completed", "Pending"})
        with self.assertRaises(ValueError):
            db.get_distinct_values(self.conn, "claims", "NonExistent")

    def test_crud_lifecycle_and_cascade_delete(self) -> None:
        pid = db.add_provider(
            self.conn, "Green Bistro", "Restaurant", "10 Oak St", "Testville", "555-1111"
        )
        rid = db.add_receiver(
            self.conn, "Hope Shelter", "NGO", "Testville", "555-2222"
        )
        fid = db.add_food_listing(
            self.conn, pid, "Veg Biryani", 25, "4/10/2025", "Vegetarian", "Lunch"
        )
        cid = db.create_claim(self.conn, fid, rid, status="Pending")

        db.update_claim_status(self.conn, cid, "Completed")
        status = self.conn.execute(
            "SELECT Status FROM claims WHERE Claim_ID = ?;", (cid,)
        ).fetchone()[0]
        self.assertEqual(status, "Completed")

        self.assertEqual(db.count_linked_claims(self.conn, fid), 1)
        removed_claims = db.delete_food_listing(self.conn, fid, cascade_claims=True)
        self.assertEqual(removed_claims, 1)
        self.assertEqual(db.count_linked_claims(self.conn, fid), 0)

    def test_validation_guards(self) -> None:
        with self.assertRaises(ValueError):
            db.add_food_listing(self.conn, 1, "Invalid", 0, "4/1/2025", "Vegan", "Snacks")
        with self.assertRaises(ValueError):
            db.add_food_listing(self.conn, 999999, "Ghost", 5, "4/1/2025", "Vegan", "Snacks")
        with self.assertRaises(ValueError):
            db.update_claim_status(self.conn, 1, "UnknownStatus")

    def test_supply_demand_and_rescue_summary(self) -> None:
        sd = db.get_city_supply_demand(self.conn)
        self.assertFalse(sd.empty)
        self.assertIn("unclaimed_gap", sd.columns)

        rescue = db.get_rescue_summary(self.conn)
        self.assertGreater(rescue["total_listed_units"], 0)
        self.assertGreater(rescue["rescued_units"], 0)
        self.assertGreaterEqual(rescue["rescue_rate_pct"], 0.0)
        self.assertLessEqual(rescue["rescue_rate_pct"], 100.0)


if __name__ == "__main__":
    unittest.main()
