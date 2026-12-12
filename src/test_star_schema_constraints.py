

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "star_schema_test.db"
SCHEMA_PATH = ROOT / "sql" / "star_schema.sql"

# Create a fresh test database
if DB_PATH.exists():
    DB_PATH.unlink()

connection = sqlite3.connect(DB_PATH)
connection.execute("PRAGMA foreign_keys = ON")


def expect_integrity_error(test_name, query, parameters=()):
    try:
        connection.execute(query, parameters)
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        print(f"PASS: {test_name}")
    else:
        raise AssertionError(f"FAIL: {test_name} was incorrectly accepted.")


try:
    # Create tables and triggers
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    connection.executescript(schema)

    print("========== TEST DATA SETUP ==========")

    # Insert customer dimensions
    connection.executemany(
        """
        INSERT INTO dim_customer
        (customer_id, customer_city, customer_state)
        VALUES (?, ?, ?)
        """,
        [
            ("C001", "Delhi", "DL"),
            ("C002", "Lucknow", "UP")
        ]
    )

    # Insert product dimensions
    connection.executemany(
        """
        INSERT INTO dim_product
        (product_id, product_category_name,
         product_category_name_english)
        VALUES (?, ?, ?)
        """,
        [
            ("P001", "electronics", "electronics"),
            ("P002", "books", "books")
        ]
    )

    # Insert order dimensions
    connection.executemany(
        """
        INSERT INTO dim_order (order_id, order_status)
        VALUES (?, ?)
        """,
        [
            ("O001", "delivered"),
            ("O002", "delivered")
        ]
    )

    # Insert date dimension
    connection.execute(
        """
        INSERT INTO dim_date
        (date_key, full_date, year, month, month_name, quarter)
        VALUES (20261212, '2026-12-12', 2026, 12, 'December', 4)
        """
    )

    # Insert return reason
    connection.execute(
        """
        INSERT INTO dim_return_reason (return_reason)
        VALUES ('damaged')
        """
    )

    connection.commit()
    print("PASS: Dimension records inserted.")

    print("\n========== VALID RETURN TEST ==========")

    connection.execute(
        """
        INSERT INTO fact_returns
        (return_id, customer_key, product_key, order_key,
         return_date_key, reason_key, returned_quantity)
        VALUES ('R001', 1, 1, 1, 20261212, 1, 1)
        """
    )

    connection.commit()
    print("PASS: Valid return inserted.")

    print("\n========== VALID REFUND TEST ==========")

    # First refund
    connection.execute(
        """
        INSERT INTO fact_refunds
        (refund_id, return_id, customer_key, product_key,
         order_key, refund_date_key, refund_amount)
        VALUES ('F001', 'R001', 1, 1, 1, 20261212, 100.00)
        """
    )

    # Second refund for the same return
    connection.execute(
        """
        INSERT INTO fact_refunds
        (refund_id, return_id, customer_key, product_key,
         order_key, refund_date_key, refund_amount)
        VALUES ('F002', 'R001', 1, 1, 1, 20261212, 50.00)
        """
    )

    connection.commit()
    print("PASS: Multiple refunds linked to one return.")

    print("\n========== DIMENSION MISMATCH TESTS ==========")

    # Wrong customer
    expect_integrity_error(
        "Wrong customer rejected",
        """
        INSERT INTO fact_refunds
        (refund_id, return_id, customer_key, product_key,
         order_key, refund_date_key, refund_amount)
        VALUES ('F003', 'R001', 2, 1, 1, 20261212, 25.00)
        """
    )

    # Wrong product
    expect_integrity_error(
        "Wrong product rejected",
        """
        INSERT INTO fact_refunds
        (refund_id, return_id, customer_key, product_key,
         order_key, refund_date_key, refund_amount)
        VALUES ('F004', 'R001', 1, 2, 1, 20261212, 25.00)
        """
    )

    # Wrong order
    expect_integrity_error(
        "Wrong order rejected",
        """
        INSERT INTO fact_refunds
        (refund_id, return_id, customer_key, product_key,
         order_key, refund_date_key, refund_amount)
        VALUES ('F005', 'R001', 1, 1, 2, 20261212, 25.00)
        """
    )

    print("\n========== UPDATE TRIGGER TESTS ==========")

    # Test 1: A valid refund update should be accepted
    connection.execute(
        """
        UPDATE fact_refunds
        SET refund_amount = 110.00
        WHERE refund_id = 'F001'
        """
    )
    connection.commit()
    print("PASS: Valid refund update accepted.")

    # Test 2: An update with an incorrect customer must be rejected
    try:
        connection.execute(
            """
            UPDATE fact_refunds
            SET customer_key = 2
            WHERE refund_id = 'F001'
            """
        )
        connection.commit()

    except sqlite3.IntegrityError:
        connection.rollback()
        print("PASS: Update with wrong customer rejected.")

    else:
        raise AssertionError(
            "FAIL: Update with wrong customer was incorrectly accepted."
        )

    # Confirm that the original customer key remains unchanged
    customer_key = connection.execute(
        """
        SELECT customer_key
        FROM fact_refunds
        WHERE refund_id = 'F001'
        """
    ).fetchone()[0]

    if customer_key != 1:
        raise AssertionError("Refund customer key was unexpectedly changed.")

    print("PASS: Original customer key remains unchanged.")

    print("\n========== FINAL VALIDATION ==========")

    refund_count = connection.execute(
        "SELECT COUNT(*) FROM fact_refunds"
    ).fetchone()[0]

    print("Valid refund records:", refund_count)

    if refund_count != 2:
        raise AssertionError("Unexpected refund records found.")

    print("\nALL STAR SCHEMA CONSTRAINT TESTS PASSED.")

finally:
    connection.close()
