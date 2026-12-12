import pandas as pd

RAW = "data/raw/"

customers = pd.read_csv(RAW + "olist_customers_dataset.csv")
orders = pd.read_csv(RAW + "olist_orders_dataset.csv")
items = pd.read_csv(RAW + "olist_order_items_dataset.csv")
payments = pd.read_csv(RAW + "olist_order_payments_dataset.csv")
products = pd.read_csv(RAW + "olist_products_dataset.csv")
translation = pd.read_csv(RAW + "product_category_name_translation.csv")

print("\n========== 1. ORDER STATUS AND MISSING DATES ==========")

date_columns = [
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date"
]

for column in date_columns:
    print(f"\nMissing {column} by order status:")
    print(
        orders.groupby("order_status")[column]
        .apply(lambda x: x.isna().sum())
    )

print("\n========== 2. PRODUCT MISSING VALUE PATTERNS ==========")

product_columns = [
    "product_category_name",
    "product_name_lenght",
    "product_description_lenght",
    "product_photos_qty",
    "product_weight_g",
    "product_length_cm",
    "product_height_cm",
    "product_width_cm"
]

print("\nMissing-value combinations:")
print(products[product_columns].isna().sum(axis=1).value_counts().sort_index())

print("\nProducts with missing physical dimensions:")
print(
    products.loc[
        products["product_weight_g"].isna(),
        ["product_id"] + product_columns
    ].to_string(index=False)
)

print("\n========== 3. KEY VALIDATION ==========")

print(
    "Duplicate order item composite keys:",
    items.duplicated(["order_id", "order_item_id"]).sum()
)

print(
    "Duplicate payment composite keys:",
    payments.duplicated(["order_id", "payment_sequential"]).sum()
)

print("\n========== 4. FOREIGN KEY VALIDATION ==========")

print(
    "Orders with unknown customer IDs:",
    (~orders["customer_id"].isin(customers["customer_id"])).sum()
)

print(
    "Order items with unknown order IDs:",
    (~items["order_id"].isin(orders["order_id"])).sum()
)

print(
    "Order items with unknown product IDs:",
    (~items["product_id"].isin(products["product_id"])).sum()
)

print(
    "Payments with unknown order IDs:",
    (~payments["order_id"].isin(orders["order_id"])).sum()
)

print("\n========== 5. CATEGORY TRANSLATION ==========")

product_categories = set(products["product_category_name"].dropna())
translated_categories = set(translation["product_category_name"])

print(
    "Product categories without translation:",
    len(product_categories - translated_categories)
)
print("Untranslated category names:")
print(sorted(product_categories - translated_categories))

print("\n========== 6. DATE VALIDATION ==========")

for column in [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]:
    converted = pd.to_datetime(orders[column], errors="coerce")
    invalid = orders[column].notna() & converted.isna()

    print(
        f"{column}: Invalid non-missing dates = {invalid.sum()}"
    )

print("\n========== 7. NUMERIC VALIDATION ==========")

for column in ["price", "freight_value"]:
    print(
        f"Order items - {column}:",
        "Minimum =", items[column].min(),
        "| Negative values =", (items[column] < 0).sum()
    )

for column in ["payment_value"]:
    print(
        f"Payments - {column}:",
        "Minimum =", payments[column].min(),
        "| Negative values =", (payments[column] < 0).sum()
    )

print("\nDiagnostic inspection completed. No source files were modified.")
