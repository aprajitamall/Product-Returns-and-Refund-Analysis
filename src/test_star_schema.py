
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_FILE = BASE_DIR / "sql" / "star_schema.sql"
TEST_DB = BASE_DIR / "data" / "star_schema_test.db"

EXPECTED_TABLES = {
    "dim_customer",
    "dim_product",
    "dim_order",
    "dim_date",
    "dim_return_reason",
    "fact_returns",
    "fact_refunds"
}


def main():
    if not SCHEMA_FILE.exists():
        raise FileNotFoundError("star_schema.sql not found.")

    if TEST_DB.exists():
        TEST_DB.unlink()

    connection = sqlite3.connect(TEST_DB)

    try:
        connection.execute("PRAGMA foreign_keys = ON;")

        schema = SCHEMA_FILE.read_text(encoding="utf-8")
        connection.executescript(schema)

        print("\n========== TABLE VALIDATION ==========")

        actual_tables = {
            row[0]
            for row in connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%';
            """)
        }

        assert actual_tables == EXPECTED_TABLES

        for table in sorted(EXPECTED_TABLES):
            print(f"PASS: {table}")

        print("\n========== PRIMARY KEY VALIDATION ==========")

        for table in sorted(EXPECTED_TABLES):
            columns = connection.execute(
                f"PRAGMA table_info({table});"
            ).fetchall()

            primary_keys = [
                column[1]
                for column in sorted(columns, key=lambda row: row[5])
                if column[5] > 0
            ]

            assert primary_keys, f"No primary key in {table}"
            print(f"PASS: {table} primary key")

        print("\n========== FOREIGN KEY VALIDATION ==========")

        foreign_key_tables = {
            "fact_returns": 5,
            "fact_refunds": 5
        }

        for table, expected_count in foreign_key_tables.items():
            foreign_keys = connection.execute(
                f"PRAGMA foreign_key_list({table});"
            ).fetchall()

            assert len(foreign_keys) == expected_count
            print(f"PASS: {table} has {expected_count} foreign keys")

        print("\n========== CONSTRAINT VALIDATION ==========")

        foreign_keys_enabled = connection.execute(
            "PRAGMA foreign_keys;"
        ).fetchone()[0]

        assert foreign_keys_enabled == 1
        print("PASS: Foreign key enforcement enabled")

        violations = connection.execute(
            "PRAGMA foreign_key_check;"
        ).fetchall()

        assert not violations
        print("PASS: No foreign key violations")

        print("\nALL STAR SCHEMA VALIDATION TESTS PASSED.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
