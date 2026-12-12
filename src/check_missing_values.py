
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "data" / "product_returns.db"

tables = [
    "customers",
    "orders",
    "products",
    "category_translation",
    "order_items",
    "order_payments"
]

connection = sqlite3.connect(DB_FILE)

try:
    print("\n========== MISSING VALUE CHECK ==========")

    for table in tables:
        print(f"\nTable: {table}")

        columns = connection.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()

        has_missing = False

        for column in columns:
            column_name = column[1]

            missing_count = connection.execute(
                f'SELECT COUNT(*) FROM "{table}" '
                f'WHERE "{column_name}" IS NULL'
            ).fetchone()[0]

            if missing_count > 0:
                print(f"  {column_name}: {missing_count}")
                has_missing = True

        if not has_missing:
            print("  No missing values.")

finally:
    connection.close()

