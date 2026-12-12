
import sqlite3
import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CLEAN_DIR = DATA_DIR / "clean"
SQL_FILE = BASE_DIR / "sql" / "schema.sql"
DB_FILE = DATA_DIR / "product_returns.db"

# CSV files and their corresponding database tables.
# The English category column is already stored in
# category_translation, so it is excluded from products.
LOAD_CONFIG = [
    ("customers_clean.csv", "customers", None),
    ("orders_clean.csv", "orders", None),
    (
        "products_clean.csv",
        "products",
        [
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    ),
    ("category_translation_clean.csv", "category_translation", None),
    ("order_items_clean.csv", "order_items", None),
    ("payments_clean.csv", "order_payments", None),
]


def main():
    if not SQL_FILE.exists():
        raise FileNotFoundError(f"Schema file not found: {SQL_FILE}")

    if not CLEAN_DIR.exists():
        raise FileNotFoundError(f"Clean data folder not found: {CLEAN_DIR}")

    if DB_FILE.exists():
        raise FileExistsError(
            f"Database already exists: {DB_FILE}\n"
            "Do not overwrite it. Inspect it before running again."
        )

    connection = sqlite3.connect(DB_FILE)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        # Create all relational tables and indexes.
        schema = SQL_FILE.read_text(encoding="utf-8")
        connection.executescript(schema)

        print("\n========== DATABASE LOADING ==========")

        for csv_file, table_name, selected_columns in LOAD_CONFIG:
            file_path = CLEAN_DIR / csv_file

            if not file_path.exists():
                raise FileNotFoundError(f"CSV file not found: {file_path}")

            if table_name == "customers":
              df = pd.read_csv(
                 file_path,
                  dtype={"customer_zip_code_prefix": "string"}
             )
            else:
               df = pd.read_csv(file_path)

            if selected_columns is not None:
                missing_columns = set(selected_columns) - set(df.columns)

                if missing_columns:
                    raise ValueError(
                        f"Missing columns in {csv_file}: {missing_columns}"
                    )

                df = df[selected_columns]

            df.to_sql(
                table_name,
                connection,
                if_exists="append",
                index=False,
                chunksize=5000,
            )

            database_count = connection.execute(
                f'SELECT COUNT(*) FROM "{table_name}"'
            ).fetchone()[0]

            if database_count != len(df):
                raise ValueError(
                    f"Row count mismatch in {table_name}: "
                    f"CSV={len(df)}, Database={database_count}"
                )

            print(
                f"PASS: {table_name:<22} "
                f"{database_count:>8,} rows loaded"
            )

        # Check foreign-key integrity.
        violations = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if violations:
            raise ValueError(
                f"Foreign key violations detected: {violations[:10]}"
            )

        connection.commit()

        print("\n========== FINAL VALIDATION ==========")
        print("PASS: All six datasets loaded.")
        print("PASS: CSV and database row counts match.")
        print("PASS: No foreign-key violations.")
        print(f"\nDatabase created: {DB_FILE}")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()
