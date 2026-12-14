
from pathlib import Path
import json

import pandas as pd
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
CLEAN = ROOT / "data" / "clean"

BASE = DATA / "base_6pct"
REPORTS = ROOT / "reports" / "p10"
CHARTS = ROOT / "visualizations" / "p10"

REPORTS.mkdir(parents=True, exist_ok=True)
CHARTS.mkdir(parents=True, exist_ok=True)


def save_csv(df, filename):
    df.to_csv(REPORTS / filename, index=False)


def save_chart(filename):
    plt.tight_layout()
    plt.savefig(CHARTS / filename, dpi=300, bbox_inches="tight")
    plt.close()


def main():
    print("Loading synthetic returns and refunds data...")

    returns = pd.read_csv(BASE / "returns.csv")
    refunds = pd.read_csv(BASE / "refunds.csv")
    transactions = pd.read_csv(BASE / "refund_transactions.csv")
    ledger = pd.read_csv(BASE / "returns_ledger.csv")

    orders = pd.read_csv(CLEAN / "orders_clean.csv")
    items = pd.read_csv(CLEAN / "order_items_clean.csv")
    products = pd.read_csv(CLEAN / "products_clean.csv")

    # --------------------------------------------------
    # 1. Scenario comparison
    # --------------------------------------------------
    with open(DATA / "generation_summary.json", encoding="utf-8") as f:
        scenario_data = json.load(f)

    scenario = pd.DataFrame(scenario_data)
    scenario["return_rate_percent"] = (
        scenario["return_line_rate"] * 100
    )

    save_csv(scenario, "01_scenario_comparison.csv")

    # --------------------------------------------------
    # 2. Return reason analysis
    # --------------------------------------------------
    reasons = (
        returns.groupby("return_reason")
        .size()
        .reset_index(name="return_records")
    )

    reasons["percentage"] = (
        reasons["return_records"] / len(returns) * 100
    )

    reasons = reasons.sort_values(
        "return_records", ascending=False
    )

    save_csv(reasons, "02_return_reasons.csv")

    # --------------------------------------------------
    # 3. Return outcome analysis
    # --------------------------------------------------
    outcomes = (
        ledger.groupby("outcome_class")
        .size()
        .reset_index(name="return_records")
    )

    outcomes["percentage"] = (
        outcomes["return_records"] / len(ledger) * 100
    )

    save_csv(outcomes, "03_return_outcomes.csv")

    # --------------------------------------------------
    # 4. Return status analysis
    # --------------------------------------------------
    statuses = (
        returns.groupby("return_status")
        .size()
        .reset_index(name="return_records")
    )

    statuses["percentage"] = (
        statuses["return_records"] / len(returns) * 100
    )

    save_csv(statuses, "04_return_statuses.csv")

    # --------------------------------------------------
    # 5. Refund status and financial analysis
    # --------------------------------------------------
    refund_status = (
        refunds.groupby("refund_status")
        .agg(
            attempts=("refund_id", "count"),
            amount=("refund_amount", "sum")
        )
        .reset_index()
    )

    refund_status["amount"] = refund_status["amount"].round(2)
    save_csv(refund_status, "05_refund_status_analysis.csv")

    processed_amount = refunds.loc[
        refunds["refund_status"] == "processed",
        "refund_amount"
    ].sum()

    pending_amount = refunds.loc[
        refunds["refund_status"] == "pending",
        "refund_amount"
    ].sum()

    failed_attempt_amount = refunds.loc[
        refunds["refund_status"] == "failed",
        "refund_amount"
    ].sum()

    transaction_status = (
        transactions.groupby("final_status")
        .agg(
            transactions=("transaction_id", "count"),
            committed_cents=("committed_cents", "sum")
        )
        .reset_index()
    )

    transaction_status["committed_amount"] = (
        transaction_status["committed_cents"] / 100
    ).round(2)

    save_csv(
        transaction_status,
        "06_refund_transaction_analysis.csv"
    )

    refund_kpis = pd.DataFrame([
        ["Total refund attempts", len(refunds)],
        ["Unique refund transactions", len(transactions)],
        ["Processed refund attempts", int(
            (refunds["refund_status"] == "processed").sum()
        )],
        ["Pending refund attempts", int(
            (refunds["refund_status"] == "pending").sum()
        )],
        ["Failed refund attempts", int(
            (refunds["refund_status"] == "failed").sum()
        )],
        ["Successfully processed amount (R$)", round(
            processed_amount, 2
        )],
        ["Pending amount (R$)", round(pending_amount, 2)],
        ["Failed attempt amount (R$)", round(
            failed_attempt_amount, 2
        )]
    ], columns=["metric", "value"])

    save_csv(refund_kpis, "07_refund_kpis.csv")

    # --------------------------------------------------
    # 6. Monthly return trend
    # --------------------------------------------------
    returns["return_date"] = pd.to_datetime(
        returns["return_date"]
    )

    returns["return_month"] = (
        returns["return_date"].dt.to_period("M").astype(str)
    )

    monthly = (
        returns.groupby("return_month")
        .size()
        .reset_index(name="return_records")
        .sort_values("return_month")
    )

    save_csv(monthly, "08_monthly_returns.csv")

    # --------------------------------------------------
    # 7. Product category analysis
    # --------------------------------------------------
    category_data = (
        returns
        .merge(
            items[["order_id", "order_item_id", "product_id"]],
            on=["order_id", "order_item_id"],
            how="left",
            validate="many_to_one"
        )
        .merge(
            products[
                ["product_id", "product_category_name_english"]
            ],
            on="product_id",
            how="left",
            validate="many_to_one"
        )
    )

    category_data["product_category_name_english"] = (
        category_data["product_category_name_english"]
        .fillna("Unknown")
    )

    categories = (
        category_data.groupby("product_category_name_english")
        .size()
        .reset_index(name="return_records")
        .sort_values("return_records", ascending=False)
    )

    save_csv(categories, "09_category_returns.csv")

    # --------------------------------------------------
    # 8. Return timing analysis
    # --------------------------------------------------
    order_dates = orders[
        ["order_id", "order_delivered_customer_date"]
    ].copy()

    category_data = category_data.merge(
        order_dates,
        on="order_id",
        how="left",
        validate="many_to_one"
    )

    category_data["order_delivered_customer_date"] = (
        pd.to_datetime(
            category_data["order_delivered_customer_date"],
            errors="coerce"
        )
    )

    category_data["days_to_return"] = (
        category_data["return_date"]
        - category_data["order_delivered_customer_date"]
    ).dt.days

    timing = (
        category_data.groupby("days_to_return")
        .size()
        .reset_index(name="return_records")
        .sort_values("days_to_return")
    )

    save_csv(timing, "10_return_timing.csv")

    # --------------------------------------------------
    # 9. Repeated returns
    # --------------------------------------------------
    repeat_summary = (
        ledger.groupby("return_sequence")
        .size()
        .reset_index(name="return_records")
        .sort_values("return_sequence")
    )

    save_csv(repeat_summary, "11_repeat_return_analysis.csv")

    # --------------------------------------------------
    # 10. Charts
    # --------------------------------------------------

    # Chart 1: Scenario comparison
    plt.figure(figsize=(8, 5))
    plt.bar(
        scenario["scenario"],
        scenario["generated_return_records"]
    )
    plt.title("Synthetic Return Records by Scenario")
    plt.xlabel("Scenario")
    plt.ylabel("Return records")
    plt.xticks(rotation=15)
    save_chart("01_scenario_comparison.png")

    # Chart 2: Return reasons
    plt.figure(figsize=(10, 6))
    plt.barh(
        reasons["return_reason"],
        reasons["return_records"]
    )
    plt.title("Return Reasons - Base 6% Scenario")
    plt.xlabel("Return records")
    plt.ylabel("Return reason")
    plt.gca().invert_yaxis()
    save_chart("02_return_reasons.png")

    # Chart 3: Return outcomes
    plt.figure(figsize=(8, 5))
    plt.bar(
        outcomes["outcome_class"],
        outcomes["return_records"]
    )
    plt.title("Return Outcomes")
    plt.xlabel("Outcome")
    plt.ylabel("Return records")
    plt.xticks(rotation=15)
    save_chart("03_return_outcomes.png")

    # Chart 4: Refund status
    plt.figure(figsize=(8, 5))
    plt.bar(
        refund_status["refund_status"],
        refund_status["attempts"]
    )
    plt.title("Refund Attempts by Status")
    plt.xlabel("Refund status")
    plt.ylabel("Number of attempts")
    save_chart("04_refund_status.png")

    # Chart 5: Monthly returns
    plt.figure(figsize=(12, 5))
    plt.plot(
        monthly["return_month"],
        monthly["return_records"],
        marker="o"
    )
    plt.title("Monthly Synthetic Return Trend")
    plt.xlabel("Return month")
    plt.ylabel("Return records")
    plt.xticks(rotation=60)
    save_chart("05_monthly_returns.png")

    # Chart 6: Top product categories
    top_categories = categories.head(10).sort_values(
        "return_records"
    )

    plt.figure(figsize=(10, 6))
    plt.barh(
        top_categories["product_category_name_english"],
        top_categories["return_records"]
    )
    plt.title("Top 10 Product Categories by Return Records")
    plt.xlabel("Return records")
    plt.ylabel("Product category")
    save_chart("06_category_returns.png")

    print("\nANALYSIS COMPLETED SUCCESSFULLY")
    print("Base scenario return records:", len(returns))
    print("Refund attempts:", len(refunds))
    print("Unique refund transactions:", len(transactions))
    print("Processed refund amount (R$):", round(
        processed_amount, 2
    ))
    print("\nCSV reports saved to:", REPORTS)
    print("Charts saved to:", CHARTS)


if __name__ == "__main__":
    main()
