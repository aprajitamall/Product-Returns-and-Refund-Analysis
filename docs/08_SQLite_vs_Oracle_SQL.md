
# SQLite vs Oracle SQL – Technical Comparison

## 1. Introduction

SQLite and Oracle Database are relational database management systems (RDBMS) that use SQL to store, manage, and retrieve data.

SQLite is lightweight, serverless, and suitable for local applications and academic projects. Oracle Database is an enterprise-level RDBMS designed for large-scale applications, advanced security, concurrency, and transaction management.

In this project, SQLite is used to create the database, load the Olist datasets, validate relationships, and execute analytical queries. Oracle SQL equivalents are documented to demonstrate portability and understanding of both systems.

## 2. Major Differences

| Feature | SQLite | Oracle |
|---|---|---|
| Database type | Serverless RDBMS | Enterprise RDBMS |
| SQL dialect | SQLite SQL | Oracle SQL |
| Installation | Lightweight | Requires database installation |
| Auto-generated ID | INTEGER PRIMARY KEY AUTOINCREMENT | GENERATED AS IDENTITY |
| Limit rows | LIMIT | FETCH FIRST |
| Date extraction | strftime() | EXTRACT() |
| Current date | date('now') | SYSDATE |
| String concatenation | || | || |
| Conditional expression | CASE | CASE |
| Window functions | Supported | Supported |
| Data types | Dynamic typing with type affinity | More extensive fixed data types |
| Common table expressions | Supported | Supported |

## 3. Syntax Comparison with Examples

### A. Limiting Records

SQLite:
```sql
SELECT *
FROM customers
LIMIT 10;
```

Oracle:
```sql
SELECT *
FROM customers
FETCH FIRST 10 ROWS ONLY;
```

### B. Date Extraction

SQLite:
```sql
SELECT
    strftime('%Y', order_purchase_timestamp) AS order_year,
    COUNT(*) AS total_orders
FROM orders
GROUP BY strftime('%Y', order_purchase_timestamp);
```

Oracle:
```sql
SELECT
    EXTRACT(YEAR FROM order_purchase_timestamp) AS order_year,
    COUNT(*) AS total_orders
FROM orders
GROUP BY EXTRACT(YEAR FROM order_purchase_timestamp);
```

### C. Current Date

SQLite:
```sql
SELECT date('now');
```

Oracle:
```sql
SELECT SYSDATE FROM dual;
```

### D. Auto-Increment Primary Key

SQLite:
```sql
CREATE TABLE example (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT
);
```

Oracle:
```sql
CREATE TABLE example (
    id NUMBER GENERATED ALWAYS AS IDENTITY,
    name VARCHAR2(100),
    PRIMARY KEY (id)
);
```

### E. String Concatenation

SQLite:
```sql
SELECT customer_city || ', ' || customer_state
FROM customers;
```

Oracle:
```sql
SELECT customer_city || ', ' || customer_state
FROM customers;
```

### F. Conditional Logic Using CASE

SQLite:
```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'delivered' THEN 'Completed'
        WHEN order_status = 'canceled' THEN 'Cancelled'
        ELSE 'Other'
    END AS status_category
FROM orders;
```

Oracle:
```sql
SELECT
    order_id,
    CASE
        WHEN order_status = 'delivered' THEN 'Completed'
        WHEN order_status = 'canceled' THEN 'Cancelled'
        ELSE 'Other'
    END AS status_category
FROM orders;
```

## 4. Window Functions

Both SQLite and Oracle support analytical window functions such as LAG(), LEAD(), ROW_NUMBER(), and RANK().

Example:

```sql
SELECT
    order_month,
    total_orders,
    LAG(total_orders) OVER (
        ORDER BY order_month
    ) AS previous_month_orders
FROM monthly_orders;
```

This retrieves the previous row's order count for comparison.

## 5. Project Implementation

The Product Returns and Refund Analysis project uses SQLite for actual database implementation and query execution.

The SQL analysis includes:

- SELECT, WHERE, ORDER BY and LIMIT
- INNER JOIN and LEFT JOIN
- GROUP BY and HAVING
- Aggregate functions such as COUNT(), SUM() and AVG()
- CASE expressions
- Subqueries
- Date-based analysis
- Window functions such as LAG() and RANK()

Oracle equivalents are included for selected dialect-specific operations. The queries have been executed and validated in SQLite; Oracle execution has not been performed.

## 6. Conclusion

SQLite provides a simple and efficient environment for implementing the project's relational database and analytical queries. Oracle SQL offers equivalent functionality for many operations, although certain syntax and data-type differences must be considered when migrating queries. Understanding these differences improves SQL portability and prepares the project for enterprise database environments.
