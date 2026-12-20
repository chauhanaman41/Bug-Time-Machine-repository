"""Trusted synthetic SQLite fixture builder for E001-C (`state_dependent_v1`)."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def create_synthetic_profile_db(
    db_path: Path,
    *,
    profile_id: str = "state_good",
    customer_id: str = "fictional_cust_01",
) -> None:
    """Create a fresh SQLite DB populated strictly with fictional synthetic data."""
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE customer_profiles (
                customer_id TEXT PRIMARY KEY,
                region TEXT,
                display_name TEXT
            )
            """
        )
        if profile_id == "state_good":
            conn.execute(
                "INSERT INTO customer_profiles(customer_id, region, display_name) VALUES (?, ?, ?)",
                (customer_id, "north", "Synthetic User"),
            )
        elif profile_id == "state_null_region":
            conn.execute(
                "INSERT INTO customer_profiles(customer_id, region, display_name) VALUES (?, ?, ?)",
                (customer_id, None, "Synthetic User"),
            )
        elif profile_id == "state_missing_row":
            pass  # Table exists, zero matching row.
        conn.commit()
    finally:
        conn.close()
