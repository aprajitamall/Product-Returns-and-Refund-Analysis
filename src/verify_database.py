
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
    print("\n========== DATABASE ROW COUNTS ==========")

    total_rows = 0

    for table in tables:
        count = connection.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()[0]

        total_rows += count

        print(f"{table:<25} {count:>10,}")

    print("-" * 40)
    print(f"{'TOTAL':<25} {total_rows:>10,}")

    if total_rows == 448440:
        print("\nPASS: Total row count matches expected records.")
    else:
        print("\nFAIL: Total row count does not match.")

finally:
    connection.close()
