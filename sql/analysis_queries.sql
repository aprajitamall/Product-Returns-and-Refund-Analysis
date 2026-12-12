
-- =====================================================
-- PROJECT: PRODUCT RETURNS AND REFUND ANALYSIS
-- PHASE: P8 - SQL DATA ANALYSIS
-- DATABASE: SQLite
-- SOURCE: Olist Brazilian E-Commerce Dataset
-- =====================================================


-- QUERY 1: Display all customer records (sample)
SELECT *
FROM customers
LIMIT 10;


-- QUERY 2: Find the top 10 most expensive order items
SELECT
    order_id,
    order_item_id,
    product_id,
    price
FROM order_items
ORDER BY price DESC
LIMIT 10;


-- QUERY 3: Count orders according to their order status
SELECT
    order_status,
    COUNT(*) AS total_orders
FROM orders
GROUP BY order_status
ORDER BY total_orders DESC;


-- QUERY 4: Find orders placed during 2018
SELECT
    order_id,
    customer_id,
    order_status,
    order_purchase_timestamp
FROM orders
WHERE order_purchase_timestamp IS NOT NULL
  AND order_purchase_timestamp >= '2018-01-01'
  AND order_purchase_timestamp < '2019-01-01'
ORDER BY order_purchase_timestamp;

-- =====================================================
-- JOIN QUERIES
-- =====================================================


-- QUERY 5: Display orders with customer details
SELECT
    o.order_id,
    o.order_status,
    o.order_purchase_timestamp,
    c.customer_city,
    c.customer_state
FROM orders o
INNER JOIN customers c
    ON o.customer_id = c.customer_id
LIMIT 20;



-- QUERY 6: Display order items with product details and English category names
SELECT
    oi.order_id,
    oi.order_item_id,
    oi.price,
    p.product_id,
    p.product_category_name,
    ct.product_category_name_english
FROM order_items oi
INNER JOIN products p
    ON oi.product_id = p.product_id
LEFT JOIN category_translation ct
    ON p.product_category_name = ct.product_category_name
LIMIT 20;



-- QUERY 7: Calculate total payment value for each order
SELECT
    order_id,
    SUM(payment_value) AS total_payment
FROM order_payments
GROUP BY order_id
ORDER BY total_payment DESC
LIMIT 20;


-- QUERY 8: Find products with their English category names
SELECT
    p.product_id,
    p.product_category_name,
    ct.product_category_name_english
FROM products p
LEFT JOIN category_translation ct
    ON p.product_category_name = ct.product_category_name
LIMIT 20;

-- =====================================================
-- ADVANCED SQL QUERIES
-- =====================================================


-- QUERY 9: Classify orders according to their status
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status = 'delivered'
            THEN 'Successfully Delivered'
        WHEN order_status = 'canceled'
            THEN 'Cancelled Order'
        WHEN order_status = 'shipped'
            THEN 'In Transit'
        ELSE 'Other Status'
    END AS order_category
FROM orders
LIMIT 30;


-- QUERY 10: Find product categories having more than 1000 products
SELECT
    product_category_name,
    COUNT(*) AS total_products
FROM products
WHERE product_category_name IS NOT NULL
GROUP BY product_category_name
HAVING COUNT(*) > 1000
ORDER BY total_products DESC;


-- QUERY 11: Find orders whose total recorded payment is greater than the average order payment
SELECT
    order_id,
    SUM(payment_value) AS total_payment
FROM order_payments
GROUP BY order_id
HAVING SUM(payment_value) >
(
    SELECT AVG(order_payment)
    FROM
    (
        SELECT
            SUM(payment_value) AS order_payment
        FROM order_payments
        GROUP BY order_id
    )
)
ORDER BY total_payment DESC;


-- QUERY 12: Count orders placed in each year
SELECT
    strftime('%Y', order_purchase_timestamp) AS order_year,
    COUNT(*) AS total_orders
FROM orders
WHERE order_purchase_timestamp IS NOT NULL
GROUP BY strftime('%Y', order_purchase_timestamp)
ORDER BY order_year;

-- =====================================================
-- WINDOW FUNCTION QUERIES
-- =====================================================



-- QUERY 13: Compare monthly order counts with the previous calendar month
WITH RECURSIVE calendar_months(order_month) AS
(
    SELECT
        date(MIN(order_purchase_timestamp), 'start of month')
    FROM orders
    WHERE order_purchase_timestamp IS NOT NULL

    UNION ALL

    SELECT
        date(order_month, '+1 month')
    FROM calendar_months
    WHERE order_month < (
        SELECT date(MAX(order_purchase_timestamp), 'start of month')
        FROM orders
        WHERE order_purchase_timestamp IS NOT NULL
    )
),

monthly_orders AS
(
    SELECT
        c.order_month,
        COUNT(o.order_id) AS total_orders
    FROM calendar_months c
    LEFT JOIN orders o
        ON date(o.order_purchase_timestamp, 'start of month')
           = c.order_month
    GROUP BY c.order_month
)

SELECT
    strftime('%Y-%m', order_month) AS order_month,
    total_orders,
    LAG(total_orders) OVER (
        ORDER BY order_month
    ) AS previous_month_orders
FROM monthly_orders
ORDER BY order_month;


-- QUERY 14: Rank products based on their total order item value
WITH product_sales AS
(
    SELECT
        product_id,
        SUM(price) AS total_product_value
    FROM order_items
    GROUP BY product_id
)

SELECT
    product_id,
    ROUND(total_product_value, 2) AS total_product_value,
    RANK() OVER (
        ORDER BY total_product_value DESC
    ) AS product_rank
FROM product_sales
ORDER BY product_rank
LIMIT 20;
