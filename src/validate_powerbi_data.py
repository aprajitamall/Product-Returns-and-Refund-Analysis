
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "powerbi"

def load(name):
    return pd.read_csv(DATA / name, low_memory=False)

returns = load("FactReturns.csv")
attempts = load("FactRefundAttempts.csv")
transactions = load("FactRefundTransactions.csv")

orders = load("DimOrders.csv")
products = load("DimProducts.csv")
customers = load("DimCustomers.csv")
scenarios = load("DimScenario.csv")

errors = []

def check(condition, message):
    if condition:
        print(f"PASS: {message}")
    else:
        print(f"FAIL: {message}")
        errors.append(message)


print("\n========== POWER BI DATA VALIDATION ==========\n")

# Expected scenario counts
expected = {
    "low_3pct": 3424,
    "base_6pct": 6861,
    "high_10pct": 11437
}

for scenario, count in expected.items():
    actual = len(returns[returns["scenario"] == scenario])
    check(actual == count, f"{scenario} return count: {actual:,}")

check(len(returns) == 21722, "Total return records")
check(len(attempts) == 15584, "Total refund attempts")
check(len(transactions) == 15204, "Total unique refund transactions")

# Dimension key checks
check(orders["order_id"].is_unique, "Unique order dimension keys")
check(products["product_id"].is_unique, "Unique product dimension keys")
check(customers["customer_id"].is_unique, "Unique customer dimension keys")
check(scenarios["scenario"].is_unique, "Unique scenario dimension keys")

# Fact table key checks
check(
    returns["scenario_return_id"].is_unique,
    "Unique scenario return identifiers"
)

check(
    not attempts["scenario_return_id"].isna().any(),
    "All refund attempts linked to returns"
)

check(
    not transactions["scenario_return_id"].isna().any(),
    "All refund transactions linked to returns"
)

# Missing-value checks
for column in [
    "order_id", "order_item_id", "product_id",
    "customer_id", "scenario", "return_date"
]:
    check(
        not returns[column].isna().any(),
        f"No missing values in FactReturns.{column}"
    )

# Referential integrity
check(
    returns["order_id"].isin(orders["order_id"]).all(),
    "All return orders exist in DimOrders"
)

check(
    returns["product_id"].isin(products["product_id"]).all(),
    "All return products exist in DimProducts"
)

check(
    returns["customer_id"].isin(customers["customer_id"]).all(),
    "All return customers exist in DimCustomers"
)

# Financial checks
check(
    (attempts["refund_amount"] >= 0).all(),
    "No negative refund attempt amounts"
)

check(
    (transactions["committed_cents"] >= 0).all(),
    "No negative committed refund amounts"
)

# Scenario-level order-item line counts
print("\nDistinct returned order-item lines by scenario:")

for scenario in expected:
    subset = returns[returns["scenario"] == scenario]
    count = subset[["order_id", "order_item_id"]].drop_duplicates().shape[0]
    print(f"{scenario}: {count:,} distinct order-item lines")

print("\n==============================================")

if errors:
    print(f"\nVALIDATION FAILED: {len(errors)} issue(s) found.")
    raise SystemExit(1)

print("\nALL POWER BI VALIDATION CHECKS PASSED.")
