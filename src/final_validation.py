import pandas as pd

RAW = "data/raw/"

customers = pd.read_csv(RAW + "olist_customers_dataset.csv")
orders = pd.read_csv(RAW + "olist_orders_dataset.csv")
items = pd.read_csv(RAW + "olist_order_items_dataset.csv")
payments = pd.read_csv(RAW + "olist_order_payments_dataset.csv")

print("\n========== 1. CUSTOMER ZIP PREFIX ==========")

zip_lengths = customers["customer_zip_code_prefix"].astype(str).str.len()

print("Minimum digits:", zip_lengths.min())
print("Maximum digits:", zip_lengths.max())
print("Prefixes shorter than 5 digits:", (zip_lengths < 5).sum())
print("Prefixes longer than 5 digits:", (zip_lengths > 5).sum())

print("\n========== 2. ORDER DATE SEQUENCE ==========")

date_columns = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

for column in date_columns:
    orders[column] = pd.to_datetime(orders[column], errors="coerce")

checks = {
    "Approval before purchase": (
        orders["order_approved_at"] < orders["order_purchase_timestamp"]
    ),
    "Carrier date before purchase": (
        orders["order_delivered_carrier_date"] < orders["order_purchase_timestamp"]
    ),
    "Customer delivery before carrier date": (
        orders["order_delivered_customer_date"] < orders["order_delivered_carrier_date"]
    ),
    "Customer delivery before purchase": (
        orders["order_delivered_customer_date"] < orders["order_purchase_timestamp"]
    )
}

for label, condition in checks.items():
    print(f"{label}: {condition.fillna(False).sum()}")

print("\n========== 3. ZERO FINANCIAL VALUES ==========")

for column in ["price", "freight_value"]:
    print(f"Order items - {column} equal to zero:", (items[column] == 0).sum())

print(
    "Payments - payment_value equal to zero:",
    (payments["payment_value"] == 0).sum()
)

print("\nFinal validation completed. No source files were modified.")
