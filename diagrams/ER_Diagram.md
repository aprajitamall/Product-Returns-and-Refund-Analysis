
# Entity Relationship Diagram (ERD)
## Product Returns and Refund Analysis

**Database:** SQLite  
**Stage:** P7 – Database Schema Design

### 1. ER Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ ORDER_PAYMENTS : has
    PRODUCTS ||--o{ ORDER_ITEMS : included_in
    ORDER_ITEMS ||--o{ RETURNS : may_have
    RETURNS ||--o{ REFUNDS : may_generate

    CUSTOMERS {
        TEXT customer_id PK
        TEXT customer_unique_id
        TEXT customer_zip_code_prefix
        TEXT customer_city
        TEXT customer_state
    }

    ORDERS {
        TEXT order_id PK
        TEXT customer_id FK
        TEXT order_status
        TEXT order_purchase_timestamp
        TEXT order_approved_at
        TEXT order_delivered_carrier_date
        TEXT order_delivered_customer_date
        TEXT order_estimated_delivery_date
    }

    PRODUCTS {
        TEXT product_id PK
        TEXT product_category_name
        REAL product_name_lenght
        REAL product_description_lenght
        REAL product_photos_qty
        REAL product_weight_g
        REAL product_length_cm
        REAL product_height_cm
        REAL product_width_cm
    }

    ORDER_ITEMS {
        TEXT order_id PK, FK
        INTEGER order_item_id PK
        TEXT product_id FK
        TEXT seller_id
        TEXT shipping_limit_date
        REAL price
        REAL freight_value
    }

    ORDER_PAYMENTS {
        TEXT order_id PK, FK
        INTEGER payment_sequential PK
        TEXT payment_type
        INTEGER payment_installments
        REAL payment_value
    }

    CATEGORY_TRANSLATION {
        TEXT product_category_name PK
        TEXT product_category_name_english
    }

    RETURNS {
        TEXT return_id PK
        TEXT order_id FK
        INTEGER order_item_id FK
        TEXT return_date
        INTEGER returned_quantity
        TEXT return_reason
        TEXT return_status
        TEXT data_source
        TEXT test_case
    }

    REFUNDS {
        TEXT refund_id PK
        TEXT return_id FK
        TEXT refund_date
        REAL refund_amount
        TEXT refund_status
        TEXT data_source
        TEXT test_case
    }
```

### 2. Relationship Description

| Relationship | Cardinality | Explanation |
|---|---|---|
| Customers – Orders | 1:M | One customer can place multiple orders. |
| Orders – Order Items | 1:M | One order can contain multiple items. |
| Orders – Order Payments | 1:M | One order can have multiple payment records. |
| Products – Order Items | 1:M | One product can appear in multiple order items. |
| Order Items – Returns | 1:M | One order item can have multiple return records. |
| Returns – Refunds | 1:M | One return can have multiple refund transactions. |

### 3. Category Translation Relationship

The `category_translation` table maps Portuguese product categories to English names.

The relationship with `products` is an optional logical lookup using `product_category_name`. It is not enforced as a foreign key because some Olist categories do not have translation entries.

A LEFT JOIN will preserve products even when their English category translation is unavailable.

### 4. Important Design Decisions

1. `order_id` and `order_item_id` together form the composite primary key of `order_items`.
2. The same composite key is used as a foreign key in `returns`.
3. `order_id` and `payment_sequential` together form the composite primary key of `order_payments`.
4. `customer_id` identifies an Olist customer record, whereas `customer_unique_id` identifies a customer across multiple orders.
5. Returns and refunds are synthetic records, not original Olist data.
6. Olist does not provide an item quantity column. Any quantity assumption used for synthetic returns must be documented.
7. Payment records are order-level. An explicit allocation method is required before calculating item-level refunds.

### 5. Data Source Classification

| Tables | Data source |
|---|---|
| Customers, Orders, Order Items, Products, Order Payments, Category Translation | Original Olist dataset |
| Returns, Refunds | Synthetic project data |

**Conclusion:** The proposed relational model maintains the original Olist data structure while introducing separate synthetic tables for product returns and refund transactions. It supports relational integrity, traceability, and future analysis.
