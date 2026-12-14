
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
REPORTS = ROOT / "reports" / "p10"

with open(DATA / "generation_summary.json", encoding="utf-8") as f:
    scenarios = pd.DataFrame(json.load(f))

returns = pd.read_csv(DATA / "base_6pct" / "returns.csv")
refunds = pd.read_csv(DATA / "base_6pct" / "refunds.csv")
transactions = pd.read_csv(
    DATA / "base_6pct" / "refund_transactions.csv"
)
ledger = pd.read_csv(DATA / "base_6pct" / "returns_ledger.csv")

categories = pd.read_csv(
    REPORTS / "09_category_returns.csv"
)

monthly = pd.read_csv(
    REPORTS / "08_monthly_returns.csv"
)

processed = refunds.loc[
    refunds.refund_status == "processed", "refund_amount"
].sum()

pending = refunds.loc[
    refunds.refund_status == "pending", "refund_amount"
].sum()

failed = refunds.loc[
    refunds.refund_status == "failed", "refund_amount"
].sum()

summary = [
    ("Project", "Product Returns and Refund Analysis"),
    ("Dataset", "Olist Brazilian E-Commerce Public Dataset"),
    ("Synthetic data disclosure", "All return and refund records are synthetic"),
    ("Detailed analysis scenario", "Base 6%"),
    ("Eligible orders", 96281),
    ("Eligible item lines", 109950),
    ("First-return item lines", 6597),
    ("Total return records", len(returns)),
    ("Accepted return outcomes", int(
        (ledger.outcome_class == "accepted").sum()
    )),
    ("Rejected return outcomes", int(
        (ledger.outcome_class == "rejected").sum()
    )),
    ("Undecided return outcomes", int(
        (ledger.outcome_class == "not_yet_decided").sum()
    )),
    ("Unique refund transactions", len(transactions)),
    ("Refund attempts", len(refunds)),
    ("Processed refund amount (R$)", round(processed, 2)),
    ("Pending refund amount (R$)", round(pending, 2)),
    ("Failed attempt amount (R$)", round(failed, 2)),
    ("Unknown category return records", int(
        categories.loc[
            categories.product_category_name_english == "Unknown",
            "return_records"
        ].sum()
    )),
    ("Monthly return records", int(monthly.return_records.sum())),
    ("Low scenario records", int(
        scenarios.loc[
            scenarios.scenario == "low_3pct",
            "generated_return_records"
        ].iloc[0]
    )),
    ("Base scenario records", int(
        scenarios.loc[
            scenarios.scenario == "base_6pct",
            "generated_return_records"
        ].iloc[0]
    )),
    ("High scenario records", int(
        scenarios.loc[
            scenarios.scenario == "high_10pct",
            "generated_return_records"
        ].iloc[0]
    )),
]

result = pd.DataFrame(summary, columns=["metric", "value"])
result.to_csv(REPORTS / "12_p10_final_kpi_summary.csv", index=False)

print("P10 CONSOLIDATED SUMMARY CREATED")
print(result.to_string(index=False))
print("\nSaved:", REPORTS / "12_p10_final_kpi_summary.csv")
