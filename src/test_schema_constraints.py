
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "schema_test.db"


def expect_failure(connection, sql, values, test_name):
    try:
        connection.execute(sql, values)
        raise AssertionError(f"FAIL: {test_name} was accepted.")
    except sqlite3.IntegrityError:
        print(f"PASS: {test_name} rejected.")


def main():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON;")

    try:
        # Insert valid original Olist-style records
        connection.execute("""
            INSERT INTO customers
            (customer_id, customer_unique_id, customer_city, customer_state)
            VALUES ('C001', 'U001', 'Sao Paulo', 'SP')
        """)

        connection.execute("""
            INSERT INTO orders (order_id, customer_id, order_status)
            VALUES ('O001', 'C001', 'delivered')
        """)

        connection.execute("""
            INSERT INTO products (product_id, product_category_name)
            VALUES ('P001', 'electronics')
        """)

        connection.execute("""
            INSERT INTO order_items
            (order_id, order_item_id, product_id, price, freight_value)
            VALUES ('O001', 1, 'P001', 100.0, 10.0)
        """)

        print("\n========== VALID RECORD TEST ==========")
        print("PASS: Valid customer, order, product and order item inserted.")

        print("\n========== FOREIGN KEY TESTS ==========")

        expect_failure(
            connection,
            "INSERT INTO orders (order_id, customer_id) VALUES (?, ?)",
            ("O002", "UNKNOWN"),
            "Order with nonexistent customer"
        )

        expect_failure(
            connection,
            """INSERT INTO order_items
               (order_id, order_item_id, product_id)
               VALUES (?, ?, ?)""",
            ("O001", 2, "UNKNOWN"),
            "Order item with nonexistent product"
        )

        expect_failure(
            connection,
            """INSERT INTO returns
               (return_id, order_id, order_item_id, return_date,
                returned_quantity, return_reason, return_status)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("R002", "O001", 99, "2026-01-01", 1,
             "Damaged", "approved"),
            "Return with nonexistent order item"
        )

        expect_failure(
            connection,
            """INSERT INTO refunds
               (refund_id, return_id, refund_date, refund_amount,
                refund_status)
               VALUES (?, ?, ?, ?, ?)""",
            ("F002", "UNKNOWN", "2026-01-02", 50.0, "completed"),
            "Refund with nonexistent return"
        )

        print("\n========== SYNTHETIC DATA TESTS ==========")

        expect_failure(
            connection,
            """INSERT INTO returns
               (return_id, order_id, order_item_id, return_date,
                returned_quantity, return_reason, return_status,
                data_source)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("R003", "O001", 1, "2026-01-01", 1,
             "Damaged", "approved", "original"),
            "Return with non-synthetic source"
        )

        expect_failure(
            connection,
            """INSERT INTO refunds
               (refund_id, return_id, refund_date, refund_amount,
                refund_status, data_source)
               VALUES (?, ?, ?, ?, ?, ?)""",
            ("F003", "R001", "2026-01-02", 50.0,
             "completed", "original"),
            "Refund with non-synthetic source"
        )

        print("\n========== MULTIPLE REFUND TEST ==========")

        connection.execute("""
            INSERT INTO returns
            (return_id, order_id, order_item_id, return_date,
             returned_quantity, return_reason, return_status)
            VALUES ('R001', 'O001', 1, '2026-01-01',
                    1, 'Damaged', 'approved')
        """)

        connection.execute("""
            INSERT INTO refunds
            (refund_id, return_id, refund_date, refund_amount, refund_status)
            VALUES ('F001', 'R001', '2026-01-02', 50.0, 'completed')
        """)

        connection.execute("""
            INSERT INTO refunds
            (refund_id, return_id, refund_date, refund_amount, refund_status)
            VALUES ('F004', 'R001', '2026-01-03', 25.0, 'completed')
        """)

        refund_count = connection.execute("""
            SELECT COUNT(*)
            FROM refunds
            WHERE return_id = 'R001'
        """).fetchone()[0]

        assert refund_count == 2
        print("PASS: Two refund records linked to one return.")

        connection.commit()

        violations = connection.execute(
            "PRAGMA foreign_key_check;"
        ).fetchall()

        assert not violations, f"Foreign key violations: {violations}"

        print("\nALL RELATIONSHIP AND CONSTRAINT TESTS PASSED.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
