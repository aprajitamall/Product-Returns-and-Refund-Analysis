import json
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
CONFIG_PATH = ROOT / "config" / "p10_config.json"


def largest_remainder(total, weights):
    weights = np.asarray(weights, dtype=float)
    if total < 0 or len(weights) == 0 or weights.sum() <= 0:
        raise ValueError("Invalid allocation inputs.")

    exact = total * weights / weights.sum()
    result = np.floor(exact).astype(np.int64)
    remainder = int(total - result.sum())
    order = np.argsort(-(exact - result), kind="stable")
    result[order[:remainder]] += 1
    return result


def fixed_categories(count, distribution, rng):
    names = list(distribution)
    weights = np.asarray(list(distribution.values()), dtype=float)
    weights /= weights.sum()
    counts = largest_remainder(count, weights)

    values = []
    for name, number in zip(names, counts):
        values.extend([name] * int(number))

    rng.shuffle(values)
    return values


def read_inputs():
    names = [
        "orders", "order_items", "payments",
        "products", "customers", "category_translation"
    ]
    data = {
        name: pd.read_csv(CLEAN / f"{name}_clean.csv")
        for name in names
    }
    data["date_anomalies"] = pd.read_csv(
        CLEAN / "date_anomalies.csv"
    )
    return data


def prepare_lines(data):
    orders = data["orders"].copy()
    items = data["order_items"].copy()
    payments = data["payments"].copy()

    for frame in (orders, items, payments):
        frame["order_id"] = frame["order_id"].astype(str)

    orders["delivery_date"] = pd.to_datetime(
        orders["order_delivered_customer_date"],
        errors="coerce"
    )

    for column in ("price", "freight_value"):
        items[column] = pd.to_numeric(items[column], errors="coerce")

    payments["payment_value"] = pd.to_numeric(
        payments["payment_value"], errors="coerce"
    )

    if items[["price", "freight_value"]].isna().any().any():
        raise ValueError("Missing or invalid item monetary values.")
    if payments["payment_value"].isna().any():
        raise ValueError("Missing or invalid payment values.")

    items["price_cents"] = np.rint(items["price"] * 100).astype("int64")
    items["freight_cents"] = np.rint(
        items["freight_value"] * 100
    ).astype("int64")
    items["weight_cents"] = (
        items["price_cents"] + items["freight_cents"]
    )

    payments["payment_cents"] = np.rint(
        payments["payment_value"] * 100
    ).astype("int64")

    if (
        (items[["price_cents", "freight_cents"]] < 0).any().any()
        or (payments["payment_cents"] < 0).any()
    ):
        raise ValueError("Negative monetary values found.")

    payment_summary = payments.groupby("order_id").agg(
        payment_rows=("payment_cents", "size"),
        payment_cents=("payment_cents", "sum")
    ).reset_index()

    anomaly_ids = set(
        data["date_anomalies"]["order_id"].astype(str)
    )

    eligible = orders[
        (orders["order_status"] == "delivered")
        & orders["delivery_date"].notna()
        & ~orders["order_id"].isin(anomaly_ids)
    ].merge(payment_summary, on="order_id", how="inner")

    eligible = eligible[
        (eligible["payment_rows"] > 0)
        & (eligible["payment_cents"] > 0)
    ].copy()

    eligible_ids = set(eligible["order_id"])
    lines = items[items["order_id"].isin(eligible_ids)].copy()
    lines = lines[lines["weight_cents"] > 0].copy()

    payment_lookup = eligible.set_index("order_id")["payment_cents"]
    date_lookup = eligible.set_index("order_id")["delivery_date"]

    allocated_parts = []
    for order_id, group in lines.groupby("order_id", sort=True):
        amounts = largest_remainder(
            int(payment_lookup.loc[order_id]),
            group["weight_cents"].to_numpy()
        )
        part = group.copy()
        part["allocated_cents"] = amounts
        part["delivery_date"] = date_lookup.loc[order_id]
        allocated_parts.append(part)

    if not allocated_parts:
        raise ValueError("No eligible item lines found.")

    lines = pd.concat(allocated_parts, ignore_index=True)
    lines = lines[lines["allocated_cents"] >= 3].copy()
    lines = lines.sort_values(
        ["order_id", "order_item_id"]
    ).reset_index(drop=True)

    return lines


def assign_quantities(lines, config, rng):
    settings = config["quantity_assumptions"]
    result = lines.copy()
    n = len(result)

    multi_count = int(np.floor(
        n * settings["multi_quantity_share"] + 0.5
    ))
    three_count = int(np.floor(
        multi_count * settings["quantity_3_share_of_multi"] + 0.5
    ))

    quantities = np.ones(n, dtype=int)
    order = rng.permutation(n)
    quantities[order[:three_count]] = 3
    quantities[order[three_count:multi_count]] = 2

    result["assumed_quantity"] = quantities
    result["unit_allocations"] = [
        [
            int(row.allocated_cents) // int(row.assumed_quantity)
            + (
                1 if i < int(row.allocated_cents)
                % int(row.assumed_quantity) else 0
            )
            for i in range(int(row.assumed_quantity))
        ]
        for row in result.itertuples()
    ]
    return result


def weighted_ranking(lines, config, rng):
    settings = config["product_propensity"]
    weights = rng.gamma(
        settings["shape"], settings["scale"], len(lines)
    )
    weights = np.clip(
        weights, 1e-12, settings["maximum_weight"]
    )
    random_values = np.maximum(rng.random(len(lines)), 1e-15)
    keys = -np.log(random_values) / weights
    return np.argsort(keys, kind="stable")


def draw_return_lag(distribution, rng):
    ranges = []
    probabilities = []

    for label, probability in distribution.items():
        low, high = map(int, label.split("-"))
        ranges.append((low, high))
        probabilities.append(probability)

    probabilities = np.asarray(probabilities, dtype=float)
    probabilities /= probabilities.sum()

    index = int(rng.choice(len(ranges), p=probabilities))
    low, high = ranges[index]
    return int(rng.integers(low, high + 1))


def create_return(state, sequence, date, outcome, reason, label, number,
                  config, rng):
    row = state["row"]
    remaining = state["remaining"]
    units = row["unit_allocations"]

    if outcome == "rejected":
        returned_quantity = 1
        consumed = []
    else:
        if not remaining:
            raise ValueError("Cannot return more units than remain.")

        if (
            len(remaining) > 1
            and rng.random()
            < config["return_generation"]["partial_return_share"]
        ):
            returned_quantity = int(rng.integers(1, len(remaining)))
        else:
            returned_quantity = len(remaining)

        consumed = remaining[:returned_quantity]

    base_cents = sum(units[i] for i in consumed)
    return_id = f"{label}-RET-{number:09d}"

    record = {
        "return_id": return_id,
        "order_id": str(row["order_id"]),
        "order_item_id": int(row["order_item_id"]),
        "return_date": date.strftime("%Y-%m-%d"),
        "returned_quantity": returned_quantity,
        "return_reason": reason,
        "return_status": (
            "rejected" if outcome == "rejected" else "approved"
        ),
        "data_source": "synthetic",
        "test_case": None
    }

    ledger = {
        "return_id": return_id,
        "order_id": str(row["order_id"]),
        "order_item_id": int(row["order_item_id"]),
        "return_sequence": sequence,
        "outcome_class": outcome,
        "refund_base_cents": base_cents,
        "unit_numbers": ",".join(map(str, consumed))
    }

    state["remaining"] = [
        unit for unit in remaining if unit not in consumed
    ]
    state["last_date"] = date

    return record, ledger


def create_refunds(return_record, base_cents, config, rng,
                   transaction_counter, attempt_counter, split_count):
    settings = config["refund_generation"]

    if base_cents <= 0:
        return [], []

    if rng.random() < settings["partial_refund_share"]:
        fraction = rng.uniform(
            settings["partial_refund_min_fraction"],
            settings["partial_refund_max_fraction"]
        )
        planned = max(1, int(np.floor(base_cents * fraction + 0.5)))
    else:
        planned = base_cents

    planned = min(planned, base_cents)

    split_count = min(int(split_count), planned)
    amounts = largest_remainder(planned, np.ones(split_count))

    return_date = pd.Timestamp(return_record["return_date"])
    latest_date = return_date + pd.Timedelta(
        days=int(settings["maximum_refund_lag_days"])
    )

    refund_rows = []
    transaction_rows = []

    for amount in amounts:
        transaction_counter[0] += 1
        transaction_id = f"TXN-{transaction_counter[0]:09d}"

    failed = rng.random() < settings["failed_transaction_share"]

    retry_planned = (
            failed
            and rng.random() < settings["retry_share_of_failed"]
        )

    max_first_lag = int(settings["maximum_refund_lag_days"])
    if retry_planned:
            max_first_lag -= 1

    first_date = return_date + pd.Timedelta(
            days=int(rng.integers(0, max_first_lag + 1))
        )

    first_status = (
            "failed" if failed else
            ("processed" if rng.random() < 0.5 else "pending")
        )

    attempt_counter[0] += 1
    first_id = f"REF-{attempt_counter[0]:09d}"

    refund_rows.append({
            "refund_id": first_id,
            "return_id": return_record["return_id"],
            "refund_date": first_date.strftime("%Y-%m-%d"),
            "refund_amount": int(amount) / 100,
            "refund_status": first_status,
            "data_source": "synthetic",
            "test_case": None
        })

    attempts = [{
            "refund_id": first_id,
            "attempt_number": 1,
            "refund_status": first_status,
            "refund_date": first_date
        }]

    if retry_planned:
            retry_date = first_date + pd.Timedelta(days=1)

            retry_failed = (
                rng.random() < settings["failed_transaction_share"]
            )
            retry_status = (
                "failed" if retry_failed else
                ("processed" if rng.random() < 0.5 else "pending")
            )

            attempt_counter[0] += 1
            retry_id = f"REF-{attempt_counter[0]:09d}"

            refund_rows.append({
                "refund_id": retry_id,
                "return_id": return_record["return_id"],
                "refund_date": retry_date.strftime("%Y-%m-%d"),
                "refund_amount": int(amount) / 100,
                "refund_status": retry_status,
                "data_source": "synthetic",
                "test_case": None
            })

            attempts.append({
                "refund_id": retry_id,
                "attempt_number": 2,
                "refund_status": retry_status,
                "refund_date": retry_date
            })

    final_status = attempts[-1]["refund_status"]

    transaction_rows.append({
            "transaction_id": transaction_id,
            "return_id": return_record["return_id"],
            "planned_amount_cents": int(amount),
            "attempt_count": len(attempts),
            "final_status": final_status,
            "committed_cents": (
                int(amount)
                if final_status in ("pending", "processed") else 0
            )
        })

    return refund_rows, transaction_rows


def generate_scenario(lines, config, rate, label, ranking, seed):
    rng = np.random.default_rng(seed)
    selected_count = int(np.floor(len(lines) * rate + 0.5))
    selected = lines.iloc[ranking[:selected_count]].copy()

    settings = config["return_generation"]
    maximum_records = int(
        config["quantity_assumptions"]["max_returns_per_line"]
    )
    return_window = int(config["eligibility"]["return_window_days"])

    states = []
    for _, row in selected.iterrows():
        delivery = pd.Timestamp(row["delivery_date"])
        states.append({
            "row": row,
            "remaining": list(range(int(row["assumed_quantity"]))),
            "last_date": delivery,
            "maximum_date": delivery + pd.Timedelta(days=return_window),
            "sequence": 0
        })

    returns = []
    return_ledger = []
    refunds = []
    transaction_ledger = []
    transaction_counter = [0]
    attempt_counter = [0]

    # Generate the first return for every selected item line.
    outcomes = fixed_categories(
        selected_count, settings["outcomes"], rng
    )
    reasons = fixed_categories(
        selected_count, settings["reasons"], rng
    )
    first_split_counts = iter(
    fixed_categories(
        sum(x == "accepted" for x in outcomes),
        config["refund_generation"]["transaction_split_shares"],
        rng
    )
)

    for state, outcome, reason in zip(states, outcomes, reasons):
        delivery = state["last_date"]
        date = delivery + pd.Timedelta(days=draw_return_lag(
            settings["return_lag_days"], rng
        ))

        state["sequence"] = 1
        record, ledger = create_return(
            state, 1, date, outcome, reason, label,
            len(returns) + 1, config, rng
        )
        returns.append(record)
        return_ledger.append(ledger)

        if outcome == "accepted":
            new_refunds, new_transactions = create_refunds(
    record, ledger["refund_base_cents"], config, rng,
    transaction_counter, attempt_counter,
    int(next(first_split_counts))
)
            refunds.extend(new_refunds)
            transaction_ledger.extend(new_transactions)

        # Generate repeat returns in chronological sequence.
    for _ in range(2, maximum_records + 1):
        candidates = []

        for state in states:
            if not state["remaining"]:
                continue

            next_date = state["last_date"] + pd.Timedelta(days=1)

            if next_date > state["maximum_date"]:
                continue

            if rng.random() < settings["repeat_return_share"]:
                candidates.append((state, next_date))

        if not candidates:
            break

        repeat_outcomes = fixed_categories(
            len(candidates), settings["outcomes"], rng
        )
        repeat_reasons = fixed_categories(
            len(candidates), settings["reasons"], rng
        )

        repeat_split_counts = iter(
            fixed_categories(
                sum(x == "accepted" for x in repeat_outcomes),
                config["refund_generation"]["transaction_split_shares"],
                rng
            )
        )

        for (state, date), outcome, reason in zip(
            candidates, repeat_outcomes, repeat_reasons
        ):
            next_sequence = state["sequence"] + 1

            record, ledger = create_return(
                state, next_sequence, date, outcome, reason, label,
                len(returns) + 1, config, rng
            )

            state["sequence"] = next_sequence
            returns.append(record)
            return_ledger.append(ledger)

            if outcome == "accepted":
                new_refunds, new_transactions = create_refunds(
                    record, ledger["refund_base_cents"], config, rng,
                    transaction_counter, attempt_counter,
                    int(next(repeat_split_counts))
                )

                refunds.extend(new_refunds)
                transaction_ledger.extend(new_transactions)
    # Derive the final return status from transaction-level outcomes.
    transactions_by_return = {}
    for transaction in transaction_ledger:
        transactions_by_return.setdefault(
            transaction["return_id"], []
        ).append(transaction)

    outcomes_by_return = {
        row["return_id"]: row["outcome_class"]
        for row in return_ledger
    }

    for record in returns:
        outcome = outcomes_by_return[record["return_id"]]

        if outcome == "rejected":
            record["return_status"] = "rejected"
        elif outcome == "not_yet_decided":
            record["return_status"] = "requested"
        else:
            transactions = transactions_by_return.get(
                record["return_id"], []
            )
            if transactions and all(
                x["final_status"] == "processed" for x in transactions
            ):
                record["return_status"] = "refunded"
            else:
                record["return_status"] = (
                    "received"
                    if rng.random() < config["refund_generation"]["received_share"]
                    else "approved"
                )

    return returns, refunds, return_ledger, transaction_ledger


def validate_scenario(lines, returns, refunds, return_ledger,
                      transactions, rate, label):
    errors = []
    expected = int(np.floor(len(lines) * rate + 0.5))

    if len(returns) != len({x["return_id"] for x in returns}):
        errors.append("Duplicate return IDs.")

    if len(refunds) != len({x["refund_id"] for x in refunds}):
        errors.append("Duplicate refund IDs.")

    return_ids = {x["return_id"] for x in returns}
    if any(x["return_id"] not in return_ids for x in refunds):
        errors.append("Refund references an unknown return.")

    first_returns = [
        x for x in return_ledger if x["return_sequence"] == 1
    ]
    first_lines = {
        (x["order_id"], x["order_item_id"]) for x in first_returns
    }

    if len(first_returns) != expected or len(first_lines) != expected:
        errors.append("First-return line count is incorrect.")

    line_limits = {
        (str(row.order_id), int(row.order_item_id)): int(row.allocated_cents)
        for row in lines.itertuples()
    }

    line_committed = {}
    for transaction in transactions:
        key = next(
            (str(x["order_id"]), int(x["order_item_id"]))
            for x in return_ledger
            if x["return_id"] == transaction["return_id"]
        )
        line_committed[key] = (
            line_committed.get(key, 0)
            + int(transaction["committed_cents"])
        )

        if transaction["attempt_count"] not in (1, 2):
            errors.append("Invalid refund attempt count.")

        if transaction["committed_cents"] > transaction["planned_amount_cents"]:
            errors.append("Committed refund exceeds planned transaction.")

    for key, amount in line_committed.items():
        if amount > line_limits[key]:
            errors.append("Committed refunds exceed allocated line payment.")
            break

    attempts_by_transaction = {}
    for transaction in transactions:
        attempts_by_transaction[transaction["transaction_id"]] = transaction

    transaction_ids = {x["transaction_id"] for x in transactions}
    if len(transaction_ids) != len(transactions):
        errors.append("Duplicate transaction IDs.")

    refund_dates = {}
    for refund in refunds:
        date = pd.Timestamp(refund["refund_date"])
        return_date = pd.Timestamp(
            next(x["return_date"] for x in returns
                 if x["return_id"] == refund["return_id"])
        )
        maximum = return_date + pd.Timedelta(days=14)
        if date < return_date or date > maximum:
            errors.append("Refund date outside allowed window.")
            break

        if refund["refund_status"] not in (
            "pending", "processed", "failed"
        ):
            errors.append("Invalid refund status.")

    for record in returns:
        if record["data_source"] != "synthetic":
            errors.append("Return has incorrect data source.")
        if not 1 <= int(record["returned_quantity"]) <= 3:
            errors.append("Invalid returned quantity.")

    for record in refunds:
        if record["data_source"] != "synthetic":
            errors.append("Refund has incorrect data source.")

    if errors:
        raise ValueError(
            f"{label} validation failed: " + "; ".join(sorted(set(errors)))
        )

    return {
        "scenario": label,
        "return_line_rate": rate,
        "selected_first_return_lines": expected,
        "generated_return_records": len(returns),
        "refund_attempt_records": len(refunds),
        "refund_transactions": len(transactions),
        "validation": "passed"
    }


def write_csv(path, rows):
    pd.DataFrame(rows).to_csv(
        path, index=False, lineterminator="\n"
    )


def main():
    with open(CONFIG_PATH, encoding="utf-8-sig") as file:
        config = json.load(file)

    seed = int(config["random_seed"])
    data = read_inputs()
    lines = prepare_lines(data)

    print(f"Eligible orders: {lines['order_id'].nunique():,}")
    print(f"Eligible item lines: {len(lines):,}")

    quantity_rng = np.random.default_rng(seed)
    lines = assign_quantities(lines, config, quantity_rng)

    ranking_rng = np.random.default_rng(seed + 100)
    ranking = weighted_ranking(lines, config, ranking_rng)

    output_root = ROOT / config["output"]["directory"]
    output_root.mkdir(parents=True, exist_ok=True)

    labels = {
        0.03: "low_3pct",
        0.06: "base_6pct",
        0.10: "high_10pct"
    }

    summaries = []

    for index, rate in enumerate(
        config["scenarios"]["return_line_rates"]
    ):
        rate = float(rate)
        label = labels.get(rate, f"scenario_{int(rate * 100)}pct")
        folder = output_root / label
        folder.mkdir(parents=True, exist_ok=True)

        generated = generate_scenario(
            lines, config, rate, label, ranking, seed + index + 1
        )
        returns, refunds, return_ledger, transactions = generated

        summary = validate_scenario(
            lines, returns, refunds, return_ledger,
            transactions, rate, label
        )
        summaries.append(summary)

        quantity_rows = lines[
            ["order_id", "order_item_id", "assumed_quantity"]
        ].to_dict("records")

        allocation_rows = []
        for row in lines.itertuples():
            allocation_rows.append({
                "order_id": row.order_id,
                "order_item_id": int(row.order_item_id),
                "allocated_payment_cents": int(row.allocated_cents),
                "assumed_quantity": int(row.assumed_quantity),
                "unit_allocations_cents": ",".join(
                    map(str, row.unit_allocations)
                )
            })

        outputs = {
            "returns.csv": returns,
            "refunds.csv": refunds,
            "returns_ledger.csv": return_ledger,
            "refund_transactions.csv": transactions,
            "quantity_assumptions.csv": quantity_rows,
            "allocation_ledger.csv": allocation_rows
        }

        hashes = {}
        for filename, rows in outputs.items():
            path = folder / filename
            write_csv(path, rows)
            hashes[filename] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()

        manifest = {
            "project": config["project"],
            "data_source": "synthetic",
            "scenario": label,
            "random_seed": seed,
            "return_line_rate": rate,
            "eligible_orders": int(lines["order_id"].nunique()),
            "eligible_item_lines": int(len(lines)),
            "selected_first_return_lines": summary[
                "selected_first_return_lines"
            ],
            "generated_return_records": len(returns),
            "refund_attempt_records": len(refunds),
            "refund_transactions": len(transactions),
            "database_insertion": False,
            "validation": summary["validation"],
            "sha256": hashes
        }

        (folder / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8"
        )

        print(
            f"{label}: {len(returns):,} return records, "
            f"{len(refunds):,} refund attempts, validation passed"
        )

    (output_root / "generation_summary.json").write_text(
        json.dumps(summaries, indent=2, sort_keys=True) + "\n",
        encoding="utf-8"
    )
    if config["output"]["write_validation_report"]:
        report = {
            "project": config["project"],
            "data_source": "synthetic",
            "overall_validation": "passed",
            "database_insertion": False,
            "scenarios": summaries
        }

        (output_root / "validation_report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8"
        )

    print("\nGeneration completed.")
    print(f"Output directory: {output_root}")
    print("Database insertion: disabled.")


if __name__ == "__main__":
    main()
