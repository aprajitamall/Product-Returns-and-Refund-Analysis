from pathlib import Path
import pandas as pd

# --------------------------------------------------
# 1. Project paths
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
CLEAN_DIR = PROJECT_DIR / "data" / "clean"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. Read original datasets
# --------------------------------------------------

files = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_translation": "product_category_name_translation.csv"
}

data = {}

for name, filename in files.items():
    data[name] = pd.read_csv(RAW_DIR / filename)
    print(f"Loaded {filename}: {len(data[name])} rows")

# Store original row counts for verification
original_counts = {
    name: len(df) for name, df in data.items()
}

# --------------------------------------------------
# 3. Clean customer ZIP prefixes
# --------------------------------------------------

customers = data["customers"].copy()

customers["customer_zip_code_prefix"] = (
    customers["customer_zip_code_prefix"]
    .astype("string")
    .str.zfill(5)
)

data["customers"] = customers

# --------------------------------------------------
# 4. Convert order date columns
# --------------------------------------------------

orders = data["orders"].copy()

order_date_columns = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

for column in order_date_columns:
    original_non_missing = orders[column].notna()

    orders[column] = pd.to_datetime(
        orders[column],
        errors="coerce"
    )

    invalid_count = (
        original_non_missing & orders[column].isna()
    ).sum()

    if invalid_count > 0:
        raise ValueError(
            f"Unexpected invalid dates in {column}: {invalid_count}"
        )

data["orders"] = orders

# --------------------------------------------------
# 5. Convert order item shipping dates
# --------------------------------------------------

items = data["order_items"].copy()

items["shipping_limit_date"] = pd.to_datetime(
    items["shipping_limit_date"],
    errors="coerce"
)

if items["shipping_limit_date"].isna().any():
    raise ValueError("Unexpected invalid shipping_limit_date values")

data["order_items"] = items

# --------------------------------------------------
# 6. Add English product category translations
# --------------------------------------------------

products = data["products"].copy()
translation = data["category_translation"].copy()

if translation["product_category_name"].duplicated().any():
    raise ValueError(
        "Duplicate category keys found in translation table"
    )

products = products.merge(
    translation,
    on="product_category_name",
    how="left",
    validate="many_to_one"
)

if len(products) != original_counts["products"]:
    raise ValueError("Product row count changed after category merge")

data["products"] = products

# --------------------------------------------------
# 7. Validate important keys
# --------------------------------------------------

customers = data["customers"]
orders = data["orders"]
items = data["order_items"]
payments = data["payments"]
products = data["products"]

assert customers["customer_id"].is_unique
assert orders["order_id"].is_unique
assert products["product_id"].is_unique

assert not items.duplicated(
    ["order_id", "order_item_id"]
).any()

assert not payments.duplicated(
    ["order_id", "payment_sequential"]
).any()

# --------------------------------------------------
# 8. Record chronology anomalies
# --------------------------------------------------

anomalies = []

carrier_before_purchase = (
    orders["order_delivered_carrier_date"]
    < orders["order_purchase_timestamp"]
)

delivery_before_carrier = (
    orders["order_delivered_customer_date"]
    < orders["order_delivered_carrier_date"]
)

for _, row in orders.loc[
    carrier_before_purchase
].iterrows():
    anomalies.append({
        "order_id": row["order_id"],
        "anomaly_type": "Carrier date before purchase"
    })

for _, row in orders.loc[
    delivery_before_carrier
].iterrows():
    anomalies.append({
        "order_id": row["order_id"],
        "anomaly_type": "Customer delivery before carrier date"
    })

anomaly_df = pd.DataFrame(
    anomalies,
    columns=["order_id", "anomaly_type"]
)

# --------------------------------------------------
# 9. Save cleaned datasets
# --------------------------------------------------

for name, df in data.items():
    output_file = CLEAN_DIR / f"{name}_clean.csv"
    df.to_csv(output_file, index=False)

    print(f"Saved: {output_file.name}")

# --------------------------------------------------
# 10. Create cleaning summary
# --------------------------------------------------

summary = []

for name, df in data.items():
    summary.append({
        "dataset": name,
        "original_rows": original_counts[name],
        "cleaned_rows": len(df),
        "columns_after_cleaning": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum())
    })

summary_df = pd.DataFrame(summary)

summary_df.to_csv(
    CLEAN_DIR / "cleaning_summary.csv",
    index=False
)

anomaly_df.to_csv(
    CLEAN_DIR / "date_anomalies.csv",
    index=False
)

# --------------------------------------------------
# 11. Record zero financial values
# --------------------------------------------------

zero_summary = pd.DataFrame([
    {
        "dataset": "order_items",
        "column": "freight_value",
        "zero_count": int((items["freight_value"] == 0).sum())
    },
    {
        "dataset": "payments",
        "column": "payment_value",
        "zero_count": int((payments["payment_value"] == 0).sum())
    }
])

zero_summary.to_csv(
    CLEAN_DIR / "zero_value_summary.csv",
    index=False
)

# --------------------------------------------------
# 12. Final verification
# --------------------------------------------------

print("\n========== CLEANING SUMMARY ==========")
print(summary_df.to_string(index=False))

print("\n========== DATE ANOMALIES ==========")
print("Total anomaly records:", len(anomaly_df))
print(
    anomaly_df["anomaly_type"].value_counts().to_string()
)

print("\n========== ZERO FINANCIAL VALUES ==========")
print(zero_summary.to_string(index=False))

print("\n========== FINAL VERIFICATION ==========")

for name, df in data.items():
    if len(df) != original_counts[name]:
        raise ValueError(f"Row count mismatch in {name}")

print("All six datasets passed row-count verification.")
print("Original raw datasets were not modified.")
print("Cleaning process completed successfully.")

