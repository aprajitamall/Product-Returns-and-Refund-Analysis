
from pathlib import Path
import pandas as pd

# --------------------------------------------------
# PATHS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
SYNTHETIC = ROOT / "data" / "synthetic"
OUTPUT = ROOT / "data" / "powerbi"

OUTPUT.mkdir(parents=True, exist_ok=True)

SCENARIOS = {
    "low_3pct": 3,
    "base_6pct": 6,
    "high_10pct": 10
}


def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return pd.read_csv(path, low_memory=False)


def save_csv(df, filename):
    df.to_csv(OUTPUT / filename, index=False, encoding="utf-8-sig")
    print(f"Created: {filename} ({len(df):,} rows)")


# --------------------------------------------------
# LOAD DIMENSION SOURCE DATA
# --------------------------------------------------

print("\nLoading cleaned source datasets...")

orders = read_csv(CLEAN / "orders_clean.csv")
items = read_csv(CLEAN / "order_items_clean.csv")
products = read_csv(CLEAN / "products_clean.csv")
customers = read_csv(CLEAN / "customers_clean.csv")

# Validate dimension keys
assert orders["order_id"].is_unique
assert products["product_id"].is_unique
assert customers["customer_id"].is_unique

dim_orders = orders.copy()
dim_products = products.copy()
dim_customers = customers.copy()

save_csv(dim_orders, "DimOrders.csv")
save_csv(dim_products, "DimProducts.csv")
save_csv(dim_customers, "DimCustomers.csv")


# --------------------------------------------------
# PREPARE FACT TABLES FOR ALL SCENARIOS
# --------------------------------------------------

all_returns = []
all_attempts = []
all_transactions = []

for scenario, rate in SCENARIOS.items():

    print(f"\nProcessing {scenario}...")

    folder = SYNTHETIC / scenario

    returns = read_csv(folder / "returns.csv")
    ledger = read_csv(folder / "returns_ledger.csv")
    allocation = read_csv(folder / "allocation_ledger.csv")
    refunds = read_csv(folder / "refunds.csv")
    transactions = read_csv(folder / "refund_transactions.csv")

    # Add scenario information
    returns["scenario"] = scenario
    returns["return_rate_pct"] = rate
    returns["scenario_return_id"] = (
        scenario + "|" + returns["return_id"].astype(str)
    )

    ledger_columns = [
        "return_id",
        "return_sequence",
        "outcome_class",
        "refund_base_cents"
    ]

    # Join return outcome ledger
    fact = returns.merge(
        ledger[ledger_columns],
        on="return_id",
        how="left",
        validate="one_to_one"
    )

    # Join order-item details
    fact = fact.merge(
        items,
        on=["order_id", "order_item_id"],
        how="left",
        validate="many_to_one"
    )

    # Join order and customer details
    fact = fact.merge(
        orders[[
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date"
        ]],
        on="order_id",
        how="left",
        validate="many_to_one"
    )

    # Join product category
    fact = fact.merge(
        products[[
            "product_id",
            "product_category_name_english"
        ]],
        on="product_id",
        how="left",
        validate="many_to_one"
    )

    # Join allocated order payment
    fact = fact.merge(
        allocation[[
            "order_id",
            "order_item_id",
            "allocated_payment_cents"
        ]],
        on=["order_id", "order_item_id"],
        how="left",
        validate="many_to_one"
    )

    fact["allocated_payment_amount"] = (
        fact["allocated_payment_cents"] / 100
    )

    fact["refund_base_amount"] = (
        fact["refund_base_cents"] / 100
    )

    fact["product_category_name_english"] = (
        fact["product_category_name_english"].fillna("Unknown")
    )

    # Add explicit synthetic-data disclosure
    fact["data_disclosure"] = "Synthetic return/refund records"

    # Validate important joins
    if fact["customer_id"].isna().any():
        raise ValueError(f"Missing customer joins in {scenario}")

    if fact["product_id"].isna().any():
        raise ValueError(f"Missing product joins in {scenario}")

    if fact["allocated_payment_cents"].isna().any():
        raise ValueError(f"Missing payment allocations in {scenario}")

    all_returns.append(fact)

    # Create lookup for refund fact tables
    return_lookup = fact[[
        "return_id",
        "scenario",
        "scenario_return_id",
        "order_id",
        "order_item_id",
        "product_id",
        "customer_id"
    ]].copy()

    # Refund attempts: one row per attempt
    refunds["scenario"] = scenario

    refund_fact = refunds.merge(
        return_lookup,
        on=["return_id", "scenario"],
        how="left",
        validate="many_to_one"
    )

    if refund_fact["scenario_return_id"].isna().any():
        raise ValueError(f"Unmatched refund attempts in {scenario}")

    refund_fact["refund_amount"] = pd.to_numeric(
        refund_fact["refund_amount"], errors="raise"
    )

    refund_fact["data_disclosure"] = "Synthetic refund records"

    all_attempts.append(refund_fact)

    # Refund transactions: one row per unique transaction
    transactions["scenario"] = scenario

    transaction_fact = transactions.merge(
        return_lookup,
        on=["return_id", "scenario"],
        how="left",
        validate="many_to_one"
    )

    if transaction_fact["scenario_return_id"].isna().any():
        raise ValueError(f"Unmatched refund transactions in {scenario}")

    transaction_fact["planned_refund_amount"] = (
        transaction_fact["planned_amount_cents"] / 100
    )

    transaction_fact["committed_amount"] = (
        transaction_fact["committed_cents"] / 100
    )

    transaction_fact["data_disclosure"] = "Synthetic refund records"

    all_transactions.append(transaction_fact)


# --------------------------------------------------
# COMBINE SCENARIOS
# --------------------------------------------------

fact_returns = pd.concat(all_returns, ignore_index=True)
fact_attempts = pd.concat(all_attempts, ignore_index=True)
fact_transactions = pd.concat(
    all_transactions, ignore_index=True
)

# Ensure return identifiers are unique across scenarios
assert fact_returns["scenario_return_id"].is_unique

save_csv(fact_returns, "FactReturns.csv")
save_csv(fact_attempts, "FactRefundAttempts.csv")
save_csv(fact_transactions, "FactRefundTransactions.csv")


# --------------------------------------------------
# SCENARIO DIMENSION
# --------------------------------------------------

scenario_rows = []

for scenario, rate in SCENARIOS.items():

    subset = fact_returns[
        fact_returns["scenario"] == scenario
    ]

    scenario_rows.append({
        "scenario": scenario,
        "return_rate_pct": rate,
        "return_records": len(subset),
        "unique_returned_item_lines": subset[
            "return_id"
        ].nunique()
    })

dim_scenario = pd.DataFrame(scenario_rows)

save_csv(dim_scenario, "DimScenario.csv")


# --------------------------------------------------
# SUMMARY AND VALIDATION
# --------------------------------------------------

summary = pd.DataFrame([
    {
        "table_name": "FactReturns",
        "row_count": len(fact_returns)
    },
    {
        "table_name": "FactRefundAttempts",
        "row_count": len(fact_attempts)
    },
    {
        "table_name": "FactRefundTransactions",
        "row_count": len(fact_transactions)
    },
    {
        "table_name": "DimOrders",
        "row_count": len(dim_orders)
    },
    {
        "table_name": "DimProducts",
        "row_count": len(dim_products)
    },
    {
        "table_name": "DimCustomers",
        "row_count": len(dim_customers)
    },
    {
        "table_name": "DimScenario",
        "row_count": len(dim_scenario)
    }
])

save_csv(summary, "powerbi_data_summary.csv")

print("\nScenario-wise return counts:")
print(dim_scenario.to_string(index=False))

print("\nPOWER BI DATA PREPARATION COMPLETED.")
print(f"Output directory: {OUTPUT}")
