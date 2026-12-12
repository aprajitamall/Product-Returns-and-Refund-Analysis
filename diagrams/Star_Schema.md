
# Star Schema Design
## Product Returns and Refund Analysis

**Stage:** P7 – Database Schema Design  
**Model Type:** Dimensional Model (Star Schema)

## 1. Introduction

The star schema is designed for analytical reporting and dashboard development. It is separate from the eight-table relational database schema.

Two fact tables are used because one return can have multiple refund transactions. This prevents return counts from being inflated when refund records are joined.

## 2. Fact Tables

| Fact Table | Grain | Measures |
|---|---|---|
| Fact_Returns | One row per return record | Returned quantity; return count calculated using COUNT |
| Fact_Refunds | One row per refund transaction | Refund amount; refund transaction count calculated using COUNT |

## 3. Dimension Tables

| Dimension Table | Purpose |
|---|---|
| Dim_Customer | Stores customer details |
| Dim_Product | Stores product and category details |
| Dim_Order | Stores order details and order status |
| Dim_Date | Stores calendar attributes |
| Dim_Return_Reason | Stores standardized synthetic return reasons |

## 4. Star Schema Diagram

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_RETURNS : describes
    DIM_PRODUCT ||--o{ FACT_RETURNS : describes
    DIM_ORDER ||--o{ FACT_RETURNS : describes
    DIM_DATE ||--o{ FACT_RETURNS : return_date
    DIM_RETURN_REASON ||--o{ FACT_RETURNS : classifies

    DIM_CUSTOMER ||--o{ FACT_REFUNDS : describes
    DIM_PRODUCT ||--o{ FACT_REFUNDS : describes
    DIM_ORDER ||--o{ FACT_REFUNDS : describes
    DIM_DATE ||--o{ FACT_REFUNDS : refund_date

    FACT_RETURNS ||--o{ FACT_REFUNDS : identified_by_return_id

    DIM_CUSTOMER {
        INTEGER customer_key PK
        TEXT customer_id
        TEXT customer_city
        TEXT customer_state
    }

    DIM_PRODUCT {
        INTEGER product_key PK
        TEXT product_id
        TEXT product_category_name
        TEXT product_category_name_english
    }

    DIM_ORDER {
        INTEGER order_key PK
        TEXT order_id
        TEXT order_status
    }

    DIM_DATE {
        INTEGER date_key PK
        TEXT full_date
        INTEGER year
        INTEGER month
        TEXT month_name
        INTEGER quarter
    }

    DIM_RETURN_REASON {
        INTEGER reason_key PK
        TEXT return_reason
    }

    FACT_RETURNS {
        TEXT return_id PK
        INTEGER customer_key FK
        INTEGER product_key FK
        INTEGER order_key FK
        INTEGER return_date_key FK
        INTEGER reason_key FK
        INTEGER returned_quantity
    }

    FACT_REFUNDS {
        TEXT refund_id PK
        TEXT return_id FK
        INTEGER customer_key FK
        INTEGER product_key FK
        INTEGER order_key FK
        INTEGER refund_date_key FK
        REAL refund_amount
    }
```

## 5. Important Design Decisions

1. Fact_Returns contains one record per return.
2. Fact_Refunds contains one record per refund transaction.
3. One return can have multiple refund transactions.
4. The return_id in Fact_Refunds identifies its originating return.
5. Both fact tables connect directly to shared customer, product, order and date dimensions for independent analysis.
6. Dim_Return_Reason is connected only to Fact_Returns.
7. Return counts and refund transaction counts are calculated using COUNT rather than stored as repetitive constant values.
8. Returns and refunds are synthetic project data, not original Olist records.
9. Customer, product and order dimensions will be derived from original Olist datasets.
10. The date dimension will support year-wise, month-wise and quarterly analysis.

## 6. Data Source Classification

| Tables | Data source |
|---|---|
| Customers, Orders, Order Items, Products, Order Payments, Category Translation | Original Olist dataset |
| Returns, Refunds | Synthetic project data |

## 7. Double-Counting Prevention

The two fact tables have different grains. Return analysis will use Fact_Returns, while refund analysis will use Fact_Refunds.

When combining both fact tables, aggregation must be performed carefully to prevent multiple refund transactions from multiplying return records.

The return_id relationship will be validated during the analytical data-loading process.

## 8. Conclusion

The proposed star schema separates return events from refund transactions and organizes descriptive information into dimensions. It will support analytical queries, KPI calculations and Power BI dashboard development.

