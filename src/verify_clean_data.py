import pandas as pd
from pathlib import Path

CLEAN = Path("data/clean")
RAW = Path("data/raw")

print("\n========== 1. ZIP PREFIX VALIDATION ==========")

customers = pd.read_csv(
    CLEAN / "customers_clean.csv",
    dtype={"customer_zip_code_prefix": "string"}
)

zip_codes = customers["customer_zip_code_prefix"]

print("All ZIP prefixes have 5 digits:",
      zip_codes.str.fullmatch(r"\d{5}").all())
print("Invalid ZIP prefixes:", (~zip_codes.str.fullmatch(r"\d{5}")).sum())

print("\n========== 2. PRODUCT MISSING VALUE ANALYSIS ==========")

raw_products = pd.read_csv(RAW / "olist_products_dataset.csv")
clean_products = pd.read_csv(CLEAN / "products_clean.csv")

original_missing = raw_products.isna().sum().sum()
original_attribute_missing = raw_products.isna().sum()

print("Original total missing values:", original_missing)
print("\nOriginal missing values by column:")
print(original_attribute_missing)

print("\nCleaned missing values by column:")
print(clean_products.isna().sum())

print("\nMissing English translations:",
      clean_products["product_category_name_english"].isna().sum())

print("\n========== 3. CATEGORY TRANSLATION VALIDATION ==========")

print("Original product rows:", len(raw_products))
print("Cleaned product rows:", len(clean_products))
print("Untranslated non-null categories:",
      clean_products.loc[
          clean_products["product_category_name"].notna()
          & clean_products["product_category_name_english"].isna(),
          "product_category_name"
      ].nunique())

print("\n========== 4. DATE DATA TYPES ==========")

date_columns = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

orders = pd.read_csv(
    CLEAN / "orders_clean.csv",
    parse_dates=date_columns
)

print(orders[date_columns].dtypes)

items = pd.read_csv(
    CLEAN / "order_items_clean.csv",
    parse_dates=["shipping_limit_date"]
)

print("\nShipping limit date type:")
print(items["shipping_limit_date"].dtype)

print("\n========== 5. ANOMALY SUMMARY ==========")

anomalies = pd.read_csv(CLEAN / "date_anomalies.csv")

print("Anomaly entries:", len(anomalies))
print("Unique affected orders:", anomalies["order_id"].nunique())
print(anomalies["anomaly_type"].value_counts())

print("\n========== 6. CLEANED FILES ==========")

for file in sorted(CLEAN.glob("*.csv")):
    print(file.name, "-", file.stat().st_size, "bytes")

print("\nVerification completed.")
