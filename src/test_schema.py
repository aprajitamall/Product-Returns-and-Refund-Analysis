
import sqlite3
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_FILE = BASE_DIR / "sql" / "schema.sql"
TEST_DB = BASE_DIR / "data" / "schema_test.db"

# Expected database tables
EXPECTED_TABLES = {
    "customers",
    "orders",
    "products",
    "order_items",
    "order_payments",
    "category_translation",
    "returns",
    "refunds"
}


def main():
    if not SCHEMA_FILE.exists():
        raise FileNotFoundError("schema.sql not found.")

    TEST_DB.parent.mkdir(parents=True, exist_ok=True)

    # Remove an earlier test database, if present.
    if TEST_DB.exists():
        TEST_DB.unlink()

    connection = sqlite3.connect(TEST_DB)

    try:
        connection.execute("PRAGMA foreign_keys = ON;")

        # Execute the schema
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        connection.executescript(schema_sql)

        # Check foreign key enforcement
        foreign_keys_enabled = connection.execute(
            "PRAGMA foreign_keys;"
        ).fetchone()[0]

        assert foreign_keys_enabled == 1, "Foreign keys are disabled."

        # Check table creation
        actual_tables = {
            row[0]
            for row in connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%';
            """)
        }

        print("\n========== TABLE VALIDATION ==========")

        for table in sorted(EXPECTED_TABLES):
            assert table in actual_tables, f"Missing table: {table}"
            print(f"PASS: {table}")

        assert actual_tables == EXPECTED_TABLES, (
            f"Unexpected tables: {actual_tables - EXPECTED_TABLES}"
        )

        # Check composite primary keys
        print("\n========== PRIMARY KEY VALIDATION ==========")

        expected_primary_keys = {
            "order_items": ["order_id", "order_item_id"],
            "order_payments": ["order_id", "payment_sequential"]
        }

        for table, expected_columns in expected_primary_keys.items():
            rows = connection.execute(
                f"PRAGMA table_info({table});"
            ).fetchall()

            actual_columns = [
                row[1]
                for row in sorted(rows, key=lambda row: row[5])
                if row[5] > 0
            ]

            assert actual_columns == expected_columns, (
                f"Incorrect primary key in {table}: {actual_columns}"
            )

            print(f"PASS: {table} composite primary key")

        # Check foreign key definitions
        print("\n========== FOREIGN KEY VALIDATION ==========")

        foreign_key_tables = [
            "orders",
            "order_items",
            "order_payments",
            "returns",
            "refunds"
        ]

        for table in foreign_key_tables:
            foreign_keys = connection.execute(
                f"PRAGMA foreign_key_list({table});"
            ).fetchall()

            assert foreign_keys, f"No foreign keys found in {table}."

            print(f"PASS: {table} foreign keys")

        # Test synthetic source restriction
        print("\n========== SYNTHETIC DATA VALIDATION ==========")

        returns_sql = connection.execute("""
            SELECT sql FROM sqlite_master
            WHERE type = 'table' AND name = 'returns';
        """).fetchone()[0]

        refunds_sql = connection.execute("""
            SELECT sql FROM sqlite_master
            WHERE type = 'table' AND name = 'refunds';
        """).fetchone()[0]

        assert "data_source = 'synthetic'" in returns_sql
        assert "data_source = 'synthetic'" in refunds_sql

        print("PASS: Returns must be synthetic")
        print("PASS: Refunds must be synthetic")

        # Final foreign-key integrity check
        violations = connection.execute(
            "PRAGMA foreign_key_check;"
        ).fetchall()

        assert not violations, f"Foreign key violations: {violations}"

        print("\nPASS: Foreign key definitions are valid.")
        print("\nALL SCHEMA VALIDATION TESTS PASSED.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
