
-- =========================================================
-- PROJECT: Product Returns and Refund Analysis
-- STAGE: P7 - Database Schema Design
-- DATABASE: SQLite
--
-- Olist tables contain original source data.
-- Returns and Refunds contain synthetic project data.
-- =========================================================

PRAGMA foreign_keys = ON;

-- 1. CUSTOMERS
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY NOT NULL,
    customer_unique_id TEXT,
    customer_zip_code_prefix TEXT,
    customer_city TEXT,
    customer_state TEXT
);

-- 2. ORDERS
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY NOT NULL,
    customer_id TEXT NOT NULL,
    order_status TEXT,
    order_purchase_timestamp TEXT,
    order_approved_at TEXT,
    order_delivered_carrier_date TEXT,
    order_delivered_customer_date TEXT,
    order_estimated_delivery_date TEXT,

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);

-- 3. PRODUCTS
CREATE TABLE IF NOT EXISTS products (
    product_id TEXT PRIMARY KEY NOT NULL,
    product_category_name TEXT,
    product_name_lenght REAL,
    product_description_lenght REAL,
    product_photos_qty REAL,
    product_weight_g REAL,
    product_length_cm REAL,
    product_height_cm REAL,
    product_width_cm REAL
);

-- 4. ORDER ITEMS
-- Composite primary key: (order_id, order_item_id)
CREATE TABLE IF NOT EXISTS order_items (
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    seller_id TEXT,
    shipping_limit_date TEXT,
    price REAL,
    freight_value REAL,

    PRIMARY KEY (order_id, order_item_id),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id),

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    CHECK (order_item_id > 0),
    CHECK (price IS NULL OR price >= 0),
    CHECK (freight_value IS NULL OR freight_value >= 0)
);

-- 5. ORDER PAYMENTS
-- Composite primary key: (order_id, payment_sequential)
CREATE TABLE IF NOT EXISTS order_payments (
    order_id TEXT NOT NULL,
    payment_sequential INTEGER NOT NULL,
    payment_type TEXT,
    payment_installments INTEGER,
    payment_value REAL,

    PRIMARY KEY (order_id, payment_sequential),

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id),

    CHECK (payment_sequential > 0),
    CHECK (payment_value IS NULL OR payment_value >= 0)
);

-- 6. CATEGORY TRANSLATION
CREATE TABLE IF NOT EXISTS category_translation (
  product_category_name TEXT PRIMARY KEY NOT NULL,
    product_category_name_english TEXT
);

-- Note:
-- Products.product_category_name is intentionally not
-- declared as a strict foreign key to this table.
-- Some Olist product categories have no translation entry.
-- Use LEFT JOIN when retrieving translated category names.

-- 7. RETURNS
-- All records in this table are synthetic.
CREATE TABLE IF NOT EXISTS returns (
   return_id TEXT PRIMARY KEY NOT NULL,
    order_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL,
    return_date TEXT NOT NULL,
    returned_quantity INTEGER NOT NULL,
    return_reason TEXT NOT NULL,
    return_status TEXT NOT NULL,
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    test_case TEXT,

    FOREIGN KEY (order_id, order_item_id)
        REFERENCES order_items(order_id, order_item_id),

    CHECK (returned_quantity > 0),
    CHECK (data_source = 'synthetic')
);

-- 8. REFUNDS
-- One return can have multiple refund transactions.
-- All records in this table are synthetic.
CREATE TABLE IF NOT EXISTS refunds (
    refund_id TEXT PRIMARY KEY NOT NULL,
    return_id TEXT NOT NULL,
    refund_date TEXT NOT NULL,
    refund_amount REAL NOT NULL,
    refund_status TEXT NOT NULL,
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    test_case TEXT,

    FOREIGN KEY (return_id)
        REFERENCES returns(return_id),

    CHECK (refund_amount >= 0),
    CHECK (data_source = 'synthetic')
);

-- =========================================================
-- INDEXES FOR COMMON FOREIGN KEY LOOKUPS
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_orders_customer
    ON orders(customer_id);

CREATE INDEX IF NOT EXISTS idx_order_items_product
    ON order_items(product_id);

CREATE INDEX IF NOT EXISTS idx_order_payments_order
    ON order_payments(order_id);

CREATE INDEX IF NOT EXISTS idx_returns_order_item
    ON returns(order_id, order_item_id);

CREATE INDEX IF NOT EXISTS idx_refunds_return
    ON refunds(return_id);

-- =========================================================
-- END OF SCHEMA
-- =========================================================
