

-- =========================================================
-- PROJECT: Product Returns and Refund Analysis
-- P7: ANALYTICAL STAR SCHEMA
-- DATABASE: SQLite
-- =========================================================

PRAGMA foreign_keys = ON;

-- =========================================================
-- 1. CUSTOMER DIMENSION
-- =========================================================

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL UNIQUE,
    customer_city TEXT,
    customer_state TEXT
);

-- =========================================================
-- 2. PRODUCT DIMENSION
-- =========================================================

CREATE TABLE IF NOT EXISTS dim_product (
    product_key INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL UNIQUE,
    product_category_name TEXT,
    product_category_name_english TEXT
);

-- =========================================================
-- 3. ORDER DIMENSION
-- =========================================================

CREATE TABLE IF NOT EXISTS dim_order (
    order_key INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL UNIQUE,
    order_status TEXT
);

-- =========================================================
-- 4. DATE DIMENSION
-- =========================================================

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    quarter INTEGER NOT NULL,

    CHECK (month BETWEEN 1 AND 12),
    CHECK (quarter BETWEEN 1 AND 4)
);

-- =========================================================
-- 5. RETURN REASON DIMENSION
-- =========================================================

CREATE TABLE IF NOT EXISTS dim_return_reason (
    reason_key INTEGER PRIMARY KEY AUTOINCREMENT,
    return_reason TEXT NOT NULL UNIQUE
);

-- =========================================================
-- 6. RETURNS FACT TABLE
-- Grain: One row per return record.
-- All return records are synthetic.
-- =========================================================

CREATE TABLE IF NOT EXISTS fact_returns (
   return_id TEXT PRIMARY KEY NOT NULL,
    customer_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    order_key INTEGER NOT NULL,
    return_date_key INTEGER NOT NULL,
    reason_key INTEGER NOT NULL,
    returned_quantity INTEGER NOT NULL,

    FOREIGN KEY (customer_key)
        REFERENCES dim_customer(customer_key),

    FOREIGN KEY (product_key)
        REFERENCES dim_product(product_key),

    FOREIGN KEY (order_key)
        REFERENCES dim_order(order_key),

    FOREIGN KEY (return_date_key)
        REFERENCES dim_date(date_key),

    FOREIGN KEY (reason_key)
        REFERENCES dim_return_reason(reason_key),

    CHECK (returned_quantity > 0)
);

-- =========================================================
-- 7. REFUNDS FACT TABLE
-- Grain: One row per refund transaction.
-- Multiple refunds can belong to one return.
-- All refund records are synthetic.
-- =========================================================

CREATE TABLE IF NOT EXISTS fact_refunds (
    refund_id TEXT PRIMARY KEY NOT NULL,
    return_id TEXT NOT NULL,
    customer_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    order_key INTEGER NOT NULL,
    refund_date_key INTEGER NOT NULL,
    refund_amount REAL NOT NULL,

    FOREIGN KEY (return_id)
        REFERENCES fact_returns(return_id),

    FOREIGN KEY (customer_key)
        REFERENCES dim_customer(customer_key),

    FOREIGN KEY (product_key)
        REFERENCES dim_product(product_key),

    FOREIGN KEY (order_key)
        REFERENCES dim_order(order_key),

    FOREIGN KEY (refund_date_key)
        REFERENCES dim_date(date_key),

    CHECK (refund_amount >= 0)
);

-- =========================================================
-- 8. INDEXES
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_fact_returns_customer
    ON fact_returns(customer_key);

CREATE INDEX IF NOT EXISTS idx_fact_returns_product
    ON fact_returns(product_key);

CREATE INDEX IF NOT EXISTS idx_fact_returns_order
    ON fact_returns(order_key);

CREATE INDEX IF NOT EXISTS idx_fact_returns_date
    ON fact_returns(return_date_key);

CREATE INDEX IF NOT EXISTS idx_fact_refunds_return
    ON fact_refunds(return_id);

CREATE INDEX IF NOT EXISTS idx_fact_refunds_date
    ON fact_refunds(refund_date_key);

CREATE INDEX IF NOT EXISTS idx_fact_refunds_customer
    ON fact_refunds(customer_key);

CREATE INDEX IF NOT EXISTS idx_fact_refunds_product
    ON fact_refunds(product_key);

CREATE INDEX IF NOT EXISTS idx_fact_refunds_order
    ON fact_refunds(order_key);

-- =========================================================
-- 9. INSERT TRIGGER
-- Ensure refund dimension keys match the originating return.
-- =========================================================

CREATE TRIGGER IF NOT EXISTS trg_refund_dimension_consistency
BEFORE INSERT ON fact_refunds
FOR EACH ROW
WHEN NOT EXISTS (
    SELECT 1
    FROM fact_returns r
    WHERE r.return_id = NEW.return_id
      AND r.customer_key = NEW.customer_key
      AND r.product_key = NEW.product_key
      AND r.order_key = NEW.order_key
)
BEGIN
    SELECT RAISE(
        ABORT,
        'Refund dimension keys must match the originating return.'
    );
END;

-- =========================================================
-- 10. UPDATE TRIGGER
-- Prevent inconsistent dimension keys during refund updates.
-- =========================================================

CREATE TRIGGER IF NOT EXISTS trg_refund_dimension_consistency_update
BEFORE UPDATE ON fact_refunds
FOR EACH ROW
WHEN NOT EXISTS (
    SELECT 1
    FROM fact_returns r
    WHERE r.return_id = NEW.return_id
      AND r.customer_key = NEW.customer_key
      AND r.product_key = NEW.product_key
      AND r.order_key = NEW.order_key
)
BEGIN
    SELECT RAISE(
        ABORT,
        'Refund dimension keys must match the originating return.'
    );
END;

-- =========================================================
-- END OF STAR SCHEMA
-- =========================================================
