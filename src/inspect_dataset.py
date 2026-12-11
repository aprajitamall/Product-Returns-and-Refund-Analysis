import os
import pandas as pd

folder = r"C:\Product-Returns-and-Refund-Analysis\data\raw"

for name in sorted(os.listdir(folder)):
    if name.lower().endswith(".csv"):
        df = pd.read_csv(os.path.join(folder, name))
        print(f"\n{name}: {len(df)} rows, {df.shape[1]} columns")
        print(list(df.columns))
        
items = pd.read_csv(
    "../data/raw/olist_order_items_dataset.csv"
)

print("\nORDER ITEM KEY VALIDATION")
print("Is order_item_id unique:", items["order_item_id"].is_unique)

print(
    "Duplicate order_id + order_item_id combinations:",
    items.duplicated(["order_id", "order_item_id"]).sum()
)        