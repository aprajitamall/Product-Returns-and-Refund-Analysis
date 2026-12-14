
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "p10_config.json"
DATABASE_PATH = ROOT / "data" / "product_returns.db"

SCENARIOS = {
    0.03: "low_3pct",
    0.06: "base_6pct",
    0.10: "high_10pct",
}


def fail(message):
    raise ValueError(message)


def read_csv(folder, filename):
    path = folder / filename
    if not path.exists():
        fail(f"Missing file: {path}")
    return pd.read_csv(path, dtype={"order_id": str})


def check_unique(rows, column, label):
    if rows[column].duplicated().any():
        fail(f"{label}: duplicate {column} values.")


def validate_scenario(folder, label, rate, config, delivery_dates):
    print(f"\nChecking {label}...")

    returns = read_csv(folder, "returns.csv")
    refunds = read_csv(folder, "refunds.csv")
    return_ledger = read_csv(folder, "returns_ledger.csv")
    transactions = read_csv(folder, "refund_transactions.csv")
    quantities = read_csv(folder, "quantity_assumptions.csv")
    allocations = read_csv(folder, "allocation_ledger.csv")

    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        fail(f"{label}: manifest.json is missing.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    check_unique(returns, "return_id", label)
    check_unique(refunds, "refund_id", label)
    check_unique(return_ledger, "return_id", label)
    check_unique(transactions, "transaction_id", label)

    if len(returns) != len(return_ledger):
        fail(f"{label}: returns and return ledger row counts differ.")

    if set(returns.return_id) != set(return_ledger.return_id):
        fail(f"{label}: return ledger IDs do not match returns.")

    if set(refunds.return_id) - set(returns.return_id):
        fail(f"{label}: refund references an unknown return.")

    if set(transactions.return_id) - set(returns.return_id):
        fail(f"{label}: transaction references an unknown return.")

    if not (returns.data_source == "synthetic").all():
        fail(f"{label}: non-synthetic return source found.")

    if not (refunds.data_source == "synthetic").all():
        fail(f"{label}: non-synthetic refund source found.")

    if not (1 <= returns.returned_quantity).all():
        fail(f"{label}: invalid returned quantity.")

    if not returns.return_status.isin(
        ["requested", "approved", "received", "refunded", "rejected"]
    ).all():
        fail(f"{label}: invalid return status.")

    if not refunds.refund_status.isin(
        ["pending", "processed", "failed"]
    ).all():
        fail(f"{label}: invalid refund status.")

    # Check selected first-return line count.
    first = return_ledger[
        return_ledger.return_sequence == 1
    ]

    expected = int(
        len(allocations) * rate + 0.5
    )

    if len(first) != expected:
        fail(
            f"{label}: expected {expected} first returns, "
            f"found {len(first)}."
        )

    if first.duplicated(["order_id", "order_item_id"]).any():
        fail(f"{label}: duplicate first-return item lines.")

    # Check quantity assumptions and allocation records.
    if quantities.duplicated(
        ["order_id", "order_item_id"]
    ).any():
        fail(f"{label}: duplicate quantity-assumption item lines.")

    check_unique(
        allocations.assign(
            line_key=allocations.order_id.astype(str)
            + "-"
            + allocations.order_item_id.astype(str)
        ),
        "line_key",
        label + " allocations"
    )

    quantity_map = {
        (str(row.order_id), int(row.order_item_id)):
        int(row.assumed_quantity)
        for row in quantities.itertuples()
    }

    allocation_map = {
        (str(row.order_id), int(row.order_item_id)):
        int(row.allocated_payment_cents)
        for row in allocations.itertuples()
    }

    if set(quantity_map) != set(allocation_map):
        fail(f"{label}: quantity and allocation line sets differ.")

    # Validate return chronology and unit consumption.
    ledger_map = return_ledger.set_index("return_id").to_dict("index")
    return_map = returns.set_index("return_id").to_dict("index")

    grouped = defaultdict(list)

    for record in return_ledger.to_dict("records"):
        key = (
            str(record["order_id"]),
            int(record["order_item_id"])
        )
        grouped[key].append(record)

    maximum_records = int(
        config["quantity_assumptions"]["max_returns_per_line"]
    )
    return_window = int(config["eligibility"]["return_window_days"])

    for key, records in grouped.items():
        if key not in quantity_map:
            fail(f"{label}: return line is absent from quantity file.")

        records.sort(key=lambda x: int(x["return_sequence"]))

        if len(records) > maximum_records:
            fail(f"{label}: too many return records for {key}.")

        assumed_quantity = quantity_map[key]
        consumed_units = set()
        previous_date = None

        for expected_sequence, record in enumerate(records, start=1):
            if int(record["return_sequence"]) != expected_sequence:
                fail(f"{label}: return sequence gap for {key}.")

            return_record = return_map[record["return_id"]]
            current_date = pd.Timestamp(return_record["return_date"])

            if key not in delivery_dates:
                fail(f"{label}: delivery date missing for {key}.")

            delivery_date = delivery_dates[key]

            if not (
                delivery_date < current_date
                <= delivery_date + pd.Timedelta(days=return_window)
            ):
                fail(f"{label}: return outside delivery window for {key}.")

            if previous_date is not None:
                if current_date < previous_date + pd.Timedelta(days=1):
                    fail(f"{label}: repeated return dates are invalid.")

            previous_date = current_date

            if int(return_record["returned_quantity"]) > assumed_quantity:
                fail(f"{label}: returned quantity exceeds assumed quantity.")

            raw_units = record.get("unit_numbers", "")
            units = (
                []
                if pd.isna(raw_units) or str(raw_units).strip() == ""
                else [int(x) for x in str(raw_units).split(",")]
            )

            outcome = record["outcome_class"]
            returned_quantity = int(return_record["returned_quantity"])

            if outcome == "rejected":
                if units:
                    fail(f"{label}: rejected return consumes units.")
                if int(record["refund_base_cents"]) != 0:
                    fail(f"{label}: rejected return has a refund base.")
            else:
                if len(units) != returned_quantity:
                    fail(f"{label}: returned quantity and unit list differ.")

                if len(set(units)) != len(units):
                    fail(f"{label}: duplicate units in one return.")

                if any(x < 0 or x >= assumed_quantity for x in units):
                    fail(f"{label}: invalid unit number.")

                if consumed_units.intersection(units):
                    fail(f"{label}: a unit was returned more than once.")

                consumed_units.update(units)

                if outcome != "accepted" and outcome != "not_yet_decided":
                    fail(f"{label}: unknown return outcome.")

            expected_status = {
                "rejected": "rejected",
                "not_yet_decided": "requested",
            }

            if outcome in expected_status:
                if return_record["return_status"] != expected_status[outcome]:
                    fail(f"{label}: return status does not match outcome.")

    # Check refund transaction amounts and attempts.
    refund_cents = refunds.copy()
    refund_cents["amount_cents"] = (
        (refund_cents["refund_amount"] * 100).round().astype("int64")
    )

    transaction_groups = defaultdict(list)
    for transaction in transactions.to_dict("records"):
        transaction_groups[transaction["return_id"]].append(transaction)

        planned = int(transaction["planned_amount_cents"])
        committed = int(transaction["committed_cents"])
        attempts = int(transaction["attempt_count"])
        final_status = transaction["final_status"]

        if planned <= 0:
            fail(f"{label}: non-positive planned refund.")

        if attempts not in (1, 2):
            fail(f"{label}: invalid refund attempt count.")

        expected_committed = (
            planned if final_status in ("pending", "processed") else 0
        )

        if committed != expected_committed:
            fail(f"{label}: incorrect committed refund amount.")

        if final_status not in ("pending", "processed", "failed"):
            fail(f"{label}: invalid final transaction status.")

    refund_groups = defaultdict(list)
    for row in refund_cents.to_dict("records"):
        refund_groups[row["return_id"]].append(row)

    for return_id, txns in transaction_groups.items():
        expected_amounts = []
        for txn in txns:
            expected_amounts.extend(
                [int(txn["planned_amount_cents"])]
                * int(txn["attempt_count"])
            )

        actual_amounts = [
            int(x["amount_cents"])
            for x in refund_groups.get(return_id, [])
        ]

        if Counter(expected_amounts) != Counter(actual_amounts):
            fail(f"{label}: refund attempts do not match transaction ledger.")

    for return_id, rows in refund_groups.items():
        return_date = pd.Timestamp(
            return_map[return_id]["return_date"]
        )

        latest = return_date + pd.Timedelta(
            days=int(config["refund_generation"]["maximum_refund_lag_days"])
        )

        rows.sort(key=lambda x: pd.Timestamp(x["refund_date"]))

        dates = [pd.Timestamp(x["refund_date"]) for x in rows]

        if any(date < return_date or date > latest for date in dates):
            fail(f"{label}: refund date outside allowed window.")

    # Check committed refunds against each item's allocated payment.
    line_committed = defaultdict(int)

    for transaction in transactions.to_dict("records"):
        return_record = ledger_map[transaction["return_id"]]
        key = (
            str(return_record["order_id"]),
            int(return_record["order_item_id"])
        )
        line_committed[key] += int(transaction["committed_cents"])

    for key, amount in line_committed.items():
        if amount > allocation_map[key]:
            fail(f"{label}: committed refund exceeds allocated payment.")

    # Verify output hashes.
    for filename, expected_hash in manifest["sha256"].items():
        path = folder / filename

        if not path.exists():
            fail(f"{label}: hashed file missing: {filename}")

        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()

        if actual_hash != expected_hash:
            fail(f"{label}: SHA-256 mismatch for {filename}.")

    if manifest.get("database_insertion") is not False:
        fail(f"{label}: database insertion must remain disabled.")

    if manifest.get("validation") != "passed":
        fail(f"{label}: generator validation was not passed.")

    print(
        f"PASS: {label} | {len(returns):,} returns | "
        f"{len(refunds):,} refund attempts"
    )

    return {
        "scenario": label,
        "return_records": len(returns),
        "refund_attempts": len(refunds),
        "selected_lines": len(first),
        "validation": "passed"
    }


def main():
    if not CONFIG_PATH.exists():
        fail("Configuration file not found.")

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))

    # Get original delivery dates from the existing database.
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        orders = pd.read_sql_query(
            """
            SELECT oi.order_id, oi.order_item_id,
                   o.order_delivered_customer_date
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            """,
            connection
        )
    finally:
        connection.close()

    orders["order_id"] = orders["order_id"].astype(str)
    orders["delivery_date"] = pd.to_datetime(
        orders["order_delivered_customer_date"], errors="coerce"
    )

    delivery_dates = {
        (str(row.order_id), int(row.order_item_id)): row.delivery_date
        for row in orders.itertuples()
        if pd.notna(row.delivery_date)
    }

    output_root = ROOT / config["output"]["directory"]
    summaries = []

    for rate, label in SCENARIOS.items():
        folder = output_root / label

        if not folder.exists():
            fail(f"Scenario folder not found: {folder}")

        summaries.append(
            validate_scenario(
                folder, label, rate, config, delivery_dates
            )
        )

    # Check that scenarios are nested.
    selected_sets = {}

    for label in SCENARIOS.values():
        folder = output_root / label
        ledger = read_csv(folder, "returns_ledger.csv")

        selected_sets[label] = set(
            zip(
                ledger.loc[
                    ledger.return_sequence == 1, "order_id"
                ].astype(str),
                ledger.loc[
                    ledger.return_sequence == 1, "order_item_id"
                ].astype(int)
            )
        )

    labels = list(SCENARIOS.values())

    for previous, current in zip(labels, labels[1:]):
        if not selected_sets[previous].issubset(selected_sets[current]):
            fail(f"Scenarios are not nested: {previous} and {current}.")

    print("\nALL INDEPENDENT VALIDATION CHECKS PASSED.")
    print("Database was read only. No files were modified.")


if __name__ == "__main__":
    main()
