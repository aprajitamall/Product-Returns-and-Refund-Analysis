import pandas as pd
from pathlib import Path

CLEAN = Path("data/clean")

customers = pd.read_csv(CLEAN / "customers_clean.csv")
orders = pd.read_csv(CLEAN / "orders_clean.csv")
items = pd.read_csv(CLEAN / "order_items_clean.csv")
payments = pd.read_csv(CLEAN / "payments_clean.csv")
products = pd.read_csv(CLEAN / "products_clean.csv")

print("\n========== FOREIGN KEY TESTS ==========")

tests = {
    "Orders -> Customers":
        orders["customer_id"].isin(customers["customer_id"]).all(),

    "Order Items -> Orders":
        items["order_id"].isin(orders["order_id"]).all(),

    "Order Items -> Products":
        items["product_id"].isin(products["product_id"]).all(),

    "Payments -> Orders":
        payments["order_id"].isin(orders["order_id"]).all()
}

for name, passed in tests.items():
    print(f"{name}: {'PASS' if passed else 'FAIL'}")

print("\n========== PRIMARY KEY TESTS ==========")

print("Customer ID unique:", customers["customer_id"].is_unique)
print("Order ID unique:", orders["order_id"].is_unique)
print("Product ID unique:", products["product_id"].is_unique)

print(
    "Order item composite key unique:",
    not items.duplicated(["order_id", "order_item_id"]).any()
)

print(
    "Payment composite key unique:",
    not payments.duplicated(["order_id", "payment_sequential"]).any()
)

print("\n========== NUMERIC TESTS ==========")

for column in ["price", "freight_value"]:
    print(
        f"{column} has no negative values:",
        (items[column] >= 0).all()
    )

print(
    "Payment values have no negatives:",
    (payments["payment_value"] >= 0).all()
)

if not all(tests.values()):
    raise ValueError("Foreign key validation failed!")

print("\nAll foreign key tests passed.")
