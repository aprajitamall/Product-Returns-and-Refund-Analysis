"""
eda_analysis.py  -  P9: Exploratory Data Analysis
Project: Product Returns and Refund Analysis

What this script does
---------------------
Reads the six CLEANED Olist CSV files, runs validation checks, calculates the
EDA tables, saves charts and writes a short list of observations.
Every number is calculated from the data. Nothing is typed in by hand,
except the "reference figures" from the P6/P8 reports, which are only used to
compare against (they never replace a calculated value).

Important data rules
--------------------
* Olist has NO returns, refunds, return reasons or return statuses.
* A cancelled order is NOT a product return.
* There is no cost data, so no profit is calculated.
* There is no quantity column. We count order-item LINES, not units.
* Payments are order-level. Items and payments are aggregated separately to
  one row per order BEFORE they are combined (avoids row multiplication).
* Cleaned data is only read. It is never changed or overwritten.

How to run (from the project root)
----------------------------------
    python src/eda_analysis.py

Optional:
    python src/eda_analysis.py --skip-plots
    python src/eda_analysis.py --clean-dir data/clean

Outputs
-------
    reports/eda_outputs/*.csv, eda_summary.json, observations.txt
    (includes column data types, missing dates by order status and a
    customer-by-state overlap check)
    visualizations/*.png
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")  # draw charts to files, no window needed
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import seaborn as sns

# ----------------------------------------------------------------------
# 1. Settings
# ----------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CLEAN_DIR = PROJECT_DIR / "data" / "clean"
DEFAULT_OUT_DIR = PROJECT_DIR / "reports" / "eda_outputs"
DEFAULT_FIG_DIR = PROJECT_DIR / "visualizations"

TOP_N = 15                                 # categories shown in charts
UNKNOWN = "Unknown (no English name)"      # label for products without one
BLUE = "#2a6fb0"                           # main chart colour
GREY = "#9aa5b1"                           # secondary chart colour

FILES = {
    "customers": "customers_clean.csv",
    "orders": "orders_clean.csv",
    "order_items": "order_items_clean.csv",
    "payments": "payments_clean.csv",
    "products": "products_clean.csv",
    "category_translation": "category_translation_clean.csv",
}

REQUIRED_COLUMNS = {
    "customers": ["customer_id", "customer_unique_id",
                  "customer_zip_code_prefix", "customer_city", "customer_state"],
    "orders": ["order_id", "customer_id", "order_status",
               "order_purchase_timestamp", "order_approved_at",
               "order_delivered_carrier_date", "order_delivered_customer_date",
               "order_estimated_delivery_date"],
    "order_items": ["order_id", "order_item_id", "product_id", "seller_id",
                    "shipping_limit_date", "price", "freight_value"],
    "payments": ["order_id", "payment_sequential", "payment_type",
                 "payment_installments", "payment_value"],
    "products": ["product_id", "product_category_name", "product_name_lenght",
                 "product_description_lenght", "product_photos_qty",
                 "product_weight_g", "product_length_cm",
                 "product_height_cm", "product_width_cm"],
    "category_translation": ["product_category_name",
                             "product_category_name_english"],
}

DATE_COLUMNS = {
    "orders": ["order_purchase_timestamp", "order_approved_at",
               "order_delivered_carrier_date", "order_delivered_customer_date",
               "order_estimated_delivery_date"],
    "order_items": ["shipping_limit_date"],
}

# Figures already reported in P6 / P8. Used ONLY as a comparison.
REFERENCE_ROWS = {"customers": 99441, "orders": 99441, "order_items": 112650,
                  "payments": 103886, "products": 32951,
                  "category_translation": 71}
REFERENCE_MISSING = {
    ("orders", "order_approved_at"): 160,
    ("orders", "order_delivered_carrier_date"): 1783,
    ("orders", "order_delivered_customer_date"): 2965,
    ("products", "product_category_name"): 610,
    ("products", "product_name_lenght"): 610,
    ("products", "product_description_lenght"): 610,
    ("products", "product_photos_qty"): 610,
    ("products", "product_weight_g"): 2,
    ("products", "product_length_cm"): 2,
    ("products", "product_height_cm"): 2,
    ("products", "product_width_cm"): 2,
}
REFERENCE_YEAR_ORDERS = {2016: 329, 2017: 45101, 2018: 54011}
REFERENCE_STATUS = {"delivered": 96478, "shipped": 1107, "canceled": 625,
                    "unavailable": 609, "invoiced": 314}


# ----------------------------------------------------------------------
# 2. Small helpers
# ----------------------------------------------------------------------
def fmt_value(v):
    """Whole numbers print as 3000, not 3000.0."""
    v = v.item() if hasattr(v, "item") else v
    return str(int(v)) if float(v) == int(v) else str(round(float(v), 2))


class Checks:
    """Collects validation results so they can be printed and saved."""

    def __init__(self):
        self.rows = []

    def integrity(self, name, passed, expected, actual):
        """A check that MUST pass (data integrity / aggregation accuracy)."""
        self.rows.append({"kind": "integrity", "check": name,
                          "expected": fmt_value(expected),
                          "actual": fmt_value(actual),
                          "result": "PASS" if passed else "FAIL"})

    def reference(self, name, expected, actual):
        """Comparison with an earlier report. Informational, not a failure."""
        same = bool(expected == actual)
        self.rows.append({"kind": "reference", "check": name,
                          "expected": fmt_value(expected),
                          "actual": fmt_value(actual),
                          "result": "MATCH" if same else "DIFFERENT"})

    def info(self, name, value):
        """Something worth knowing. It is not a pass/fail test."""
        self.rows.append({"kind": "info", "check": name, "expected": "",
                          "actual": fmt_value(value), "result": "INFO"})

    def frame(self):
        return pd.DataFrame(self.rows)

    def failures(self):
        return sum(1 for r in self.rows if r["result"] == "FAIL")


def set_style():
    """One consistent look for every chart."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update({
        "savefig.dpi": 300, "axes.titlesize": 13, "axes.titleweight": "bold",
        "axes.labelsize": 11, "axes.spines.top": False,
        "axes.spines.right": False, "grid.color": "#e3e6ea",
        "axes.edgecolor": GREY, "figure.facecolor": "white",
    })


def thousands(ax, axis="y"):
    """Show 12345 as 12,345 on an axis."""
    fmt = FuncFormatter(lambda v, _: f"{v:,.0f}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def save_fig(fig, fig_dir, name):
    fig.tight_layout()
    fig.savefig(fig_dir / name, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved chart: {name}")


def save_table(df, out_dir, name, index=False):
    df.to_csv(out_dir / name, index=index)
    print(f"  saved table: {name}")


def pct(part, whole):
    return float(part) / float(whole) * 100 if whole else float("nan")


# ----------------------------------------------------------------------
# 3. Loading data (read-only)
# ----------------------------------------------------------------------
def load_data(clean_dir):
    """Read the six cleaned CSV files and check that columns are present."""
    missing_files = [f for f in FILES.values() if not (clean_dir / f).exists()]
    if missing_files:
        raise FileNotFoundError(
            f"Cleaned file(s) not found in {clean_dir}: {missing_files}. "
            "Run src/clean_data.py first, and run this script from the "
            "project root.")

    data = {}
    for key, filename in FILES.items():
        dtype = {"customer_zip_code_prefix": "string"} if key == "customers" else None
        df = pd.read_csv(clean_dir / filename, dtype=dtype)

        absent = [c for c in REQUIRED_COLUMNS[key] if c not in df.columns]
        if absent:
            raise ValueError(f"{filename} is missing columns: {absent}")

        for col in DATE_COLUMNS.get(key, []):
            # errors="raise": a bad date stops the script instead of
            # silently becoming missing.
            df[col] = pd.to_datetime(df[col], errors="raise")
        data[key] = df
    return data


# ----------------------------------------------------------------------
# 4. Validation: row counts, duplicates, keys, missing values
# ----------------------------------------------------------------------
def validate_data(data, checks):
    orders, items = data["orders"], data["order_items"]
    payments, products = data["payments"], data["products"]
    customers = data["customers"]

    # Row counts versus the figures reported in P6 / P8
    for name, expected in REFERENCE_ROWS.items():
        checks.reference(f"row count: {name}", expected, len(data[name]))

    # Complete duplicate rows (P6 reported none)
    for name, df in data.items():
        dups = int(df.duplicated().sum())
        checks.integrity(f"duplicate full rows: {name}", dups == 0, 0, dups)

    # Key uniqueness
    keys = {
        "customers.customer_id": customers["customer_id"].duplicated().sum(),
        "orders.order_id": orders["order_id"].duplicated().sum(),
        "products.product_id": products["product_id"].duplicated().sum(),
        "order_items (order_id, order_item_id)":
            items.duplicated(["order_id", "order_item_id"]).sum(),
        "payments (order_id, payment_sequential)":
            payments.duplicated(["order_id", "payment_sequential"]).sum(),
    }
    for name, dups in keys.items():
        checks.integrity(f"duplicate keys: {name}", int(dups) == 0, 0, int(dups))

    # Foreign keys: every child row must have a parent row
    fks = {
        "orders.customer_id -> customers":
            (~orders["customer_id"].isin(customers["customer_id"])).sum(),
        "order_items.order_id -> orders":
            (~items["order_id"].isin(orders["order_id"])).sum(),
        "order_items.product_id -> products":
            (~items["product_id"].isin(products["product_id"])).sum(),
        "payments.order_id -> orders":
            (~payments["order_id"].isin(orders["order_id"])).sum(),
    }
    for name, orphans in fks.items():
        checks.integrity(f"orphan rows: {name}", int(orphans) == 0, 0, int(orphans))

    # Invalid values
    for table, col in [("order_items", "price"), ("order_items", "freight_value"),
                       ("payments", "payment_value")]:
        neg = int((data[table][col] < 0).sum())
        checks.integrity(f"negative values: {table}.{col}", neg == 0, 0, neg)
    zero_price = int((items["price"] <= 0).sum())
    checks.integrity("price is positive (needed for freight/price ratio)",
                     zero_price == 0, 0, zero_price)
    no_ts = int(orders["order_purchase_timestamp"].isna().sum())
    checks.integrity("orders without a purchase timestamp", no_ts == 0, 0, no_ts)

    # Missing values versus P6
    for (table, col), expected in REFERENCE_MISSING.items():
        checks.reference(f"missing values: {table}.{col}", expected,
                         int(data[table][col].isna().sum()))


def missing_value_table(data):
    """Count and % of missing values for every column of every table."""
    rows = []
    for table, df in data.items():
        for col in df.columns:
            n = int(df[col].isna().sum())
            rows.append({"table": table, "column": col, "missing": n,
                         "missing_pct": round(pct(n, len(df)), 3)})
    return pd.DataFrame(rows)


def column_data_types(data):
    """Data type of every column AS LOADED by this script.
    (Date columns are parsed to datetime and ZIP prefixes are read as text,
    so these can differ from the raw CSV types.)"""
    rows = []
    for table, df in data.items():
        for col in df.columns:
            rows.append({"table": table, "column": col,
                         "dtype": str(df[col].dtype),
                         "non_null": int(df[col].notna().sum()),
                         "missing": int(df[col].isna().sum())})
    return pd.DataFrame(rows)


ORDER_DATE_CHECK_COLUMNS = ["order_approved_at", "order_delivered_carrier_date",
                            "order_delivered_customer_date",
                            "order_estimated_delivery_date"]


def missing_dates_by_status(orders, checks):
    """Missing order dates, split by order_status.
    Shows whether missing delivery dates sit mostly in orders that are not
    delivered. It describes the data only; it does not explain the cause."""
    rows = []
    for status, group in orders.groupby("order_status", dropna=False):
        row = {"order_status": str(status), "orders": len(group)}
        for col in ORDER_DATE_CHECK_COLUMNS:
            n = int(group[col].isna().sum())
            row[f"{col}_missing"] = n
            row[f"{col}_missing_pct"] = round(pct(n, len(group)), 2)
        rows.append(row)
    table = pd.DataFrame(rows).sort_values("orders", ascending=False)

    # Accuracy: the status rows must add up to the whole orders table
    checks.integrity("missing-date table: orders add up to all orders",
                     int(table["orders"].sum()) == len(orders),
                     len(orders), int(table["orders"].sum()))
    total = {"order_status": "ALL ORDERS", "orders": len(orders)}
    for col in ORDER_DATE_CHECK_COLUMNS:
        n = int(orders[col].isna().sum())
        total[f"{col}_missing"] = n
        total[f"{col}_missing_pct"] = round(pct(n, len(orders)), 2)
        checks.integrity(f"missing-date table: {col} adds up",
                         int(table[f"{col}_missing"].sum()) == n,
                         n, int(table[f"{col}_missing"].sum()))
    return pd.concat([table, pd.DataFrame([total])], ignore_index=True)


# ----------------------------------------------------------------------
# 5. Order-level table (items and payments aggregated SEPARATELY)
# ----------------------------------------------------------------------
def build_order_level(data, checks):
    orders, items, payments = data["orders"], data["order_items"], data["payments"]

    item_agg = items.groupby("order_id").agg(
        item_lines=("order_item_id", "count"),
        items_price=("price", "sum"),
        items_freight=("freight_value", "sum")).reset_index()

    pay_agg = payments.groupby("order_id").agg(
        payment_rows=("payment_sequential", "count"),
        total_payment=("payment_value", "sum")).reset_index()

    base = orders[["order_id", "customer_id", "order_status",
                   "order_purchase_timestamp"]]
    merged = (base
              .merge(item_agg, on="order_id", how="left", validate="one_to_one")
              .merge(pay_agg, on="order_id", how="left", validate="one_to_one"))

    # Aggregation accuracy: totals must be unchanged after grouping/joining
    checks.integrity("no row multiplication: order-level rows = orders",
                     len(merged) == len(orders), len(orders), len(merged))
    checks.integrity("item lines survive aggregation",
                     int(merged["item_lines"].sum()) == len(items),
                     len(items), int(merged["item_lines"].sum()))
    checks.integrity("payment rows survive aggregation",
                     int(merged["payment_rows"].sum()) == len(payments),
                     len(payments), int(merged["payment_rows"].sum()))
    for label, got, want in [
            ("sum of price", merged["items_price"].sum(), items["price"].sum()),
            ("sum of freight", merged["items_freight"].sum(),
             items["freight_value"].sum()),
            ("sum of payment_value", merged["total_payment"].sum(),
             payments["payment_value"].sum())]:
        checks.integrity(f"{label} unchanged after aggregation",
                         bool(np.isclose(got, want, atol=0.01)),
                         round(float(want), 2), round(float(got), 2))
    return merged


def order_reconciliation(order_level):
    """Compare items (price + freight) with total payment, per order.
    Only reports what the data shows; it does not explain the differences."""
    both = order_level.dropna(subset=["items_price", "total_payment"]).copy()
    diff = both["total_payment"] - (both["items_price"] + both["items_freight"])
    return pd.DataFrame([{
        "orders_total": len(order_level),
        "orders_without_items": int(order_level["item_lines"].isna().sum()),
        "orders_without_payments": int(order_level["total_payment"].isna().sum()),
        "orders_compared": len(both),
        "payment_equals_price_plus_freight (within 0.01)":
            int((diff.abs() <= 0.01).sum()),
        "payment_higher": int((diff > 0.01).sum()),
        "payment_lower": int((diff < -0.01).sum()),
        "difference_min": round(float(diff.min()), 2),
        "difference_median": round(float(diff.median()), 2),
        "difference_max": round(float(diff.max()), 2),
    }])


# ----------------------------------------------------------------------
# 6. EDA tables
# ----------------------------------------------------------------------
def dataset_overview(data):
    rows = []
    for name, df in data.items():
        rows.append({"table": name, "rows": len(df), "columns": df.shape[1],
                     "memory_mb": round(df.memory_usage(deep=True).sum() / 1e6, 2)})
    overview = pd.DataFrame(rows)

    d = data
    distinct = pd.DataFrame([
        {"entity": "orders (order_id)", "distinct": d["orders"]["order_id"].nunique()},
        {"entity": "customer records (customer_id)",
         "distinct": d["customers"]["customer_id"].nunique()},
        {"entity": "unique customers (customer_unique_id)",
         "distinct": d["customers"]["customer_unique_id"].nunique()},
        {"entity": "products (product_id)",
         "distinct": d["products"]["product_id"].nunique()},
        {"entity": "sellers (seller_id)",
         "distinct": d["order_items"]["seller_id"].nunique()},
        {"entity": "order-item lines", "distinct": len(d["order_items"])},
    ])
    return overview, distinct


def descriptive_stats(data):
    spec = {
        "order_items": ["price", "freight_value"],
        "payments": ["payment_value", "payment_installments"],
        "products": ["product_name_lenght", "product_description_lenght",
                     "product_photos_qty", "product_weight_g",
                     "product_length_cm", "product_height_cm",
                     "product_width_cm"],
    }
    rows = []
    for table, cols in spec.items():
        for col in cols:
            s = data[table][col]
            rows.append({
                "table": table, "column": col, "count": int(s.count()),
                "missing": int(s.isna().sum()), "mean": s.mean(), "std": s.std(),
                "min": s.min(), "p25": s.quantile(0.25), "median": s.median(),
                "p75": s.quantile(0.75), "p95": s.quantile(0.95),
                "max": s.max(), "skew": s.skew()})
    return pd.DataFrame(rows).round(4)


def status_distribution(orders, checks):
    counts = orders["order_status"].value_counts()   # order_id is unique
    df = counts.rename_axis("order_status").reset_index(name="orders")
    df["pct_of_orders"] = (df["orders"] / len(orders) * 100).round(2)
    checks.integrity("status counts add up to all orders",
                     int(df["orders"].sum()) == len(orders),
                     len(orders), int(df["orders"].sum()))
    for status, expected in REFERENCE_STATUS.items():
        checks.reference(f"orders with status '{status}'", expected,
                         int(counts.get(status, 0)))
    return df


def monthly_orders(orders, checks):
    ts = orders["order_purchase_timestamp"]
    counts = ts.dt.to_period("M").value_counts().sort_index()
    months = pd.period_range(counts.index.min(), counts.index.max(), freq="M")
    counts = counts.reindex(months, fill_value=0)

    delivered_ts = orders.loc[orders["order_status"] == "delivered",
                              "order_purchase_timestamp"]
    delivered = (delivered_ts.dt.to_period("M").value_counts()
                 .reindex(months, fill_value=0))

    df = pd.DataFrame({"month": months.astype(str), "orders": counts.values,
                       "delivered": delivered.values})
    df["not_delivered"] = df["orders"] - df["delivered"]
    # Month-over-month % change (blank when the previous month had 0 orders)
    df["mom_change_pct"] = (df["orders"].pct_change() * 100) \
        .replace([np.inf, -np.inf], np.nan).round(1)

    # Flag months where data may not cover the whole month
    df["note"] = ""
    first, last = ts.min(), ts.max()
    if first.day > 1:
        df.loc[0, "note"] = f"data starts {first.date()} (possibly partial month)"
    if last.normalize() < last.to_period("M").end_time.normalize():
        df.loc[len(df) - 1, "note"] = f"data ends {last.date()} (possibly partial month)"

    checks.integrity("monthly counts add up to all orders",
                     int(df["orders"].sum()) == len(orders),
                     len(orders), int(df["orders"].sum()))
    years = ts.dt.year.value_counts()
    for year, expected in REFERENCE_YEAR_ORDERS.items():
        checks.reference(f"orders purchased in {year}", expected,
                         int(years.get(year, 0)))
    return df


def category_analysis(data, checks):
    items, products = data["order_items"], data["products"]
    translation = data["category_translation"]

    if translation["product_category_name"].duplicated().any():
        raise ValueError("category_translation has duplicate category names")

    prod = products[["product_id", "product_category_name"]].merge(
        translation, on="product_category_name", how="left",
        validate="many_to_one")
    prod["category"] = prod["product_category_name_english"].fillna(UNKNOWN)

    checks.integrity("products unchanged after category join",
                     len(prod) == len(products), len(products), len(prod))
    checks.reference("products without an English category name", 623,
                     int((prod["category"] == UNKNOWN).sum()))

    line = items.merge(prod[["product_id", "category"]], on="product_id",
                       how="left", validate="many_to_one")
    checks.integrity("order-item lines unchanged after category join",
                     len(line) == len(items), len(items), len(line))
    checks.integrity("every item line has a category label",
                     int(line["category"].isna().sum()) == 0, 0,
                     int(line["category"].isna().sum()))

    sales = line.groupby("category").agg(
        item_lines=("order_item_id", "count"),
        distinct_orders=("order_id", "nunique"),
        sum_line_price=("price", "sum"),          # NOT revenue or profit
        median_line_price=("price", "median"))
    catalogue = prod.groupby("category").size().rename("products")
    table = (pd.concat([catalogue, sales], axis=1)
             .fillna(0).reset_index()
             .sort_values("distinct_orders", ascending=False))
    table[["products", "item_lines", "distinct_orders"]] = \
        table[["products", "item_lines", "distinct_orders"]].astype(int)
    table[["sum_line_price", "median_line_price"]] = \
        table[["sum_line_price", "median_line_price"]].round(2)

    checks.integrity("category product counts add up to all products",
                     int(table["products"].sum()) == len(products),
                     len(products), int(table["products"].sum()))
    checks.integrity("category item lines add up to all item lines",
                     int(table["item_lines"].sum()) == len(items),
                     len(items), int(table["item_lines"].sum()))
    return table.reset_index(drop=True)


def customers_by_state(data, checks):
    """Customers and orders per state.

    COUNTING METHOD: a customer_unique_id is counted once in EVERY state where
    it appears. If any customer_unique_id appears in more than one state, the
    state counts are NOT mutually exclusive, and their sum is larger than the
    overall number of unique customers. The overlap table says whether this
    happens in the data.

    Returns (state_table, overlap_table).
    """
    customers, orders = data["customers"], data["orders"]
    cust = customers.groupby("customer_state").agg(
        customer_records=("customer_id", "nunique"),
        unique_customers=("customer_unique_id", "nunique"))

    # customer_id is unique and belongs to one state, so order counts by
    # state ARE mutually exclusive.
    joined = orders.merge(customers[["customer_id", "customer_state"]],
                          on="customer_id", how="left", validate="many_to_one")
    cust["orders"] = joined.groupby("customer_state")["order_id"].nunique()
    cust = cust.fillna(0).astype(int).sort_values("unique_customers",
                                                  ascending=False)

    # Percentage denominator = sum of the state-level counts
    state_total = int(cust["unique_customers"].sum())
    cust["pct_of_state_level_total"] = (
        cust["unique_customers"] / state_total * 100).round(2)
    checks.integrity("orders by state add up to all orders",
                     int(cust["orders"].sum()) == len(orders),
                     len(orders), int(cust["orders"].sum()))

    # Does any customer_unique_id appear in more than one state?
    states_per_customer = customers.groupby("customer_unique_id")[
        "customer_state"].nunique()
    overall_unique = int(customers["customer_unique_id"].nunique())
    multi = int((states_per_customer > 1).sum())
    checks.integrity("state-level unique customers = sum of states per customer",
                     int(states_per_customer.sum()) == state_total,
                     state_total, int(states_per_customer.sum()))
    checks.info("customer_unique_id values appearing in more than one state",
                multi)

    if multi == 0:
        method = ("Each customer_unique_id appears in exactly one state, so "
                  "state counts are mutually exclusive and add up to the "
                  "overall unique customers.")
    else:
        method = ("A customer_unique_id is counted once in every state where it "
                  "appears. State counts are NOT mutually exclusive and add up "
                  "to more than the overall unique customers.")
    overlap = pd.DataFrame([{
        "overall_unique_customers": overall_unique,
        "sum_of_state_level_unique_customers": state_total,
        "customers_in_more_than_one_state": multi,
        "extra_counts_from_overlap": state_total - overall_unique,
        "counts_are_mutually_exclusive": multi == 0,
        "counting_method": method,
        "percentage_denominator": (
            "pct_of_state_level_total = state count / sum of state-level "
            "counts (not / overall unique customers)"),
    }])
    return cust.reset_index(), overlap


def payment_analysis(payments, checks):
    by_type = payments.groupby("payment_type").agg(
        payment_rows=("payment_sequential", "count"),
        distinct_orders=("order_id", "nunique"),
        total_payment_value=("payment_value", "sum"),
        mean_payment_value=("payment_value", "mean"),
        median_payment_value=("payment_value", "median")).reset_index()
    by_type["pct_of_payment_rows"] = (
        by_type["payment_rows"] / len(payments) * 100).round(2)
    by_type = by_type.sort_values("payment_rows", ascending=False).round(2)
    checks.integrity("payment type rows add up to all payments",
                     int(by_type["payment_rows"].sum()) == len(payments),
                     len(payments), int(by_type["payment_rows"].sum()))

    installments = (payments["payment_installments"].value_counts()
                    .sort_index().rename_axis("payment_installments")
                    .reset_index(name="payment_rows"))
    rows_per_order = (payments.groupby("order_id").size()
                      .value_counts().sort_index()
                      .rename_axis("payment_rows_per_order")
                      .reset_index(name="orders"))
    return by_type, installments, rows_per_order


def price_freight_analysis(items):
    d = items[["price", "freight_value"]].copy()
    d["freight_to_price"] = d["freight_value"] / d["price"].where(d["price"] > 0)
    stats = d.describe(percentiles=[.25, .5, .75, .95]).T
    stats["skew"] = d.skew()
    stats["zero_values"] = (d == 0).sum()
    return stats.round(4).reset_index().rename(columns={"index": "column"})


def strongest_pair(matrix):
    """Return ((name_a, name_b), value) for the largest absolute correlation
    above the diagonal, or None when the matrix has no valid pair."""
    if matrix is None or matrix.shape[0] < 2:
        return None
    above_diagonal = np.triu(np.ones(matrix.shape, dtype=bool), k=1)
    pairs = matrix.where(above_diagonal).stack().dropna()
    if pairs.empty:
        return None
    best = pairs.abs().idxmax()
    return best, float(pairs[best])


def correlation_analysis(data, order_level):
    items, products = data["order_items"], data["products"]
    cols = ["product_weight_g", "product_length_cm", "product_height_cm",
            "product_width_cm", "product_photos_qty"]
    line = items.merge(products[["product_id"] + cols], on="product_id",
                       how="left", validate="many_to_one")
    item_cols = ["price", "freight_value"] + cols
    order_cols = ["item_lines", "items_price", "items_freight", "total_payment"]
    used = order_level.dropna(subset=order_cols)

    result = {}
    for label, df, c in [("item", line, item_cols), ("order", used, order_cols)]:
        if len(df) < 30:        # too few rows to be meaningful
            print(f"  skipped {label}-level correlation (fewer than 30 rows)")
            continue
        result[f"{label}_spearman"] = df[c].corr(method="spearman")   # main
        result[f"{label}_pearson"] = df[c].corr(method="pearson")     # reference
    result["order_level_rows_used"] = len(used)
    return result


# ----------------------------------------------------------------------
# 7. Charts
# ----------------------------------------------------------------------
def hbar(ax, labels, values, color=BLUE, fmt="{:,.0f}"):
    ax.barh(labels, values, color=color)
    ax.invert_yaxis()
    ax.bar_label(ax.containers[0], labels=[fmt.format(v) for v in values],
                 padding=3, fontsize=9)
    ax.margins(x=0.12)


def make_charts(overview, missing, status, monthly, cats, states, pay_type,
                installments, items, corr, fig_dir, state_note=""):
    set_style()

    # 1. Rows per table
    fig, ax = plt.subplots(figsize=(9, 4.5))
    o = overview.sort_values("rows", ascending=False)
    hbar(ax, o["table"], o["rows"])
    ax.set_title("Rows in each cleaned table")
    ax.set_xlabel("Number of rows")
    thousands(ax, "x")
    save_fig(fig, fig_dir, "01_rows_per_table.png")

    # 2. Missing values
    m = missing[missing["missing"] > 0].copy()
    if not m.empty:
        m["label"] = m["table"] + "." + m["column"]
        m = m.sort_values("missing", ascending=False)
        fig, ax = plt.subplots(figsize=(9, 0.45 * len(m) + 2))
        hbar(ax, m["label"], m["missing"])
        ax.set_title("Missing values by column (columns with at least one)")
        ax.set_xlabel("Number of missing values")
        thousands(ax, "x")
        save_fig(fig, fig_dir, "02_missing_values.png")

    # 3. Order status
    fig, ax = plt.subplots(figsize=(9, 4.5))
    hbar(ax, status["order_status"], status["orders"])
    ax.set_title("Orders by order status")
    ax.set_xlabel("Number of distinct orders (a status is not a return)")
    thousands(ax, "x")
    save_fig(fig, fig_dir, "03_order_status.png")

    # 4. Monthly orders
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.plot(monthly["month"], monthly["orders"], color=BLUE, linewidth=2,
            marker="o", markersize=4)
    ax.set_title("Orders placed per month")
    ax.set_xlabel("Purchase month")
    ax.set_ylabel("Distinct orders")
    ax.tick_params(axis="x", rotation=60)
    thousands(ax)
    save_fig(fig, fig_dir, "04_monthly_orders.png")

    # 5. Delivered vs not delivered by month
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.bar(monthly["month"], monthly["delivered"], color=BLUE,
           label="Delivered", edgecolor="white", linewidth=1)
    ax.bar(monthly["month"], monthly["not_delivered"],
           bottom=monthly["delivered"], color=GREY,
           label="Other statuses", edgecolor="white", linewidth=1)
    ax.set_title("Orders per month: delivered vs other statuses")
    ax.set_xlabel("Purchase month")
    ax.set_ylabel("Distinct orders")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    thousands(ax)
    save_fig(fig, fig_dir, "05_delivered_vs_other_by_month.png")

    # 6 and 7. Top categories (the Unknown bucket is excluded from ranking)
    known = cats[cats["category"] != UNKNOWN]
    unknown = cats[cats["category"] == UNKNOWN]
    for fname, col, title, xlabel in [
            ("06_top_categories_by_orders.png", "distinct_orders",
             f"Top {TOP_N} categories by distinct orders",
             "Distinct orders containing the category"),
            ("07_top_categories_by_products.png", "products",
             f"Top {TOP_N} categories by number of products",
             "Number of products in the catalogue")]:
        top = known.sort_values(col, ascending=False).head(TOP_N)
        fig, ax = plt.subplots(figsize=(10, 6))
        hbar(ax, top["category"], top[col])
        ax.set_title(title)
        ax.set_xlabel(xlabel)
        if not unknown.empty:
            ax.text(0.99, 0.02,
                    f"Not ranked: '{UNKNOWN}' = {int(unknown[col].iloc[0]):,}",
                    transform=ax.transAxes, ha="right", fontsize=9, color="#555")
        thousands(ax, "x")
        save_fig(fig, fig_dir, fname)

    # 8. Customers by state
    fig, ax = plt.subplots(figsize=(9, 8))
    hbar(ax, states["customer_state"], states["unique_customers"])
    ax.set_title("Unique customers by state")
    ax.set_xlabel("Unique customers (customer_unique_id)"
                  + (f"\n{state_note}" if state_note else ""))
    thousands(ax, "x")
    save_fig(fig, fig_dir, "08_customers_by_state.png")

    # 9. Payment types
    fig, ax = plt.subplots(figsize=(9, 4.5))
    hbar(ax, pay_type["payment_type"], pay_type["payment_rows"])
    ax.set_title("Payment records by payment type")
    ax.set_xlabel("Payment rows (an order can have several)")
    thousands(ax, "x")
    save_fig(fig, fig_dir, "09_payment_types.png")

    # 10. Price distribution (log scale because prices are spread out)
    price = items["price"][items["price"] > 0]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.hist(price, bins=np.logspace(np.log10(price.min()),
                                    np.log10(price.max()), 50), color=BLUE)
    ax.set_xscale("log")
    ax.set_title("Distribution of order-item price")
    ax.set_xlabel("Item price (log scale)")
    ax.set_ylabel("Order-item lines")
    thousands(ax)
    save_fig(fig, fig_dir, "10_price_distribution.png")

    # 11. Freight distribution (shown up to the 99th percentile)
    freight = items["freight_value"]
    cap = freight.quantile(0.99)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.hist(freight[freight <= cap], bins=50, color=BLUE)
    ax.set_title("Distribution of freight value (up to the 99th percentile)")
    ax.set_xlabel("Freight value")
    ax.set_ylabel("Order-item lines")
    thousands(ax)
    save_fig(fig, fig_dir, "11_freight_distribution.png")

    # 12. Price vs freight (random sample so the chart stays readable)
    pos = items[(items["price"] > 0) & (items["freight_value"] > 0)]
    sample = pos.sample(min(20000, len(pos)), random_state=42)
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(sample["price"], sample["freight_value"], s=6, alpha=0.25,
               color=BLUE, edgecolors="none")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title("Item price vs freight value")
    ax.set_xlabel("Item price (log scale)")
    ax.set_ylabel("Freight value (log scale)")
    ax.text(0.01, 0.99,
            f"Random sample of {len(sample):,} lines; zero-freight lines not shown",
            transform=ax.transAxes, va="top", fontsize=9, color="#555")
    save_fig(fig, fig_dir, "12_price_vs_freight.png")

    # 13. Correlation heatmaps (Spearman = main method)
    if "item_spearman" in corr and "order_spearman" in corr:
        fig, axes = plt.subplots(1, 2, figsize=(16, 6.5))
        for ax, key, title in [
                (axes[0], "item_spearman", "Order-item level"),
                (axes[1], "order_spearman", "Order level")]:
            sns.heatmap(corr[key], annot=True, fmt=".2f", cmap="RdBu_r",
                        vmin=-1, vmax=1, center=0, square=True, ax=ax,
                        cbar_kws={"shrink": 0.8})
            ax.set_title(f"Spearman correlation: {title}")
        save_fig(fig, fig_dir, "13_correlation_heatmaps.png")


# ----------------------------------------------------------------------
# 8. Observations (text built from the calculated tables)
# ----------------------------------------------------------------------
def build_observations(overview, status, monthly, cats, states, pay_type,
                       pf_stats, corr, order_level, recon,
                       state_overlap):
    obs = []
    total_orders = int(overview.loc[overview["table"] == "orders", "rows"].iloc[0])

    top = status.iloc[0]
    obs.append(f"Most common order status: '{top['order_status']}' with "
               f"{int(top['orders']):,} orders ({top['pct_of_orders']}% of "
               f"{total_orders:,}). Status counts describe orders only; "
               "cancelled or unavailable orders are not product returns.")

    peak = monthly.loc[monthly["orders"].idxmax()]
    obs.append(f"Busiest purchase month: {peak['month']} with "
               f"{int(peak['orders']):,} orders. Monthly range covers "
               f"{len(monthly)} calendar months ({monthly['month'].iloc[0]} to "
               f"{monthly['month'].iloc[-1]}).")
    for _, r in monthly[monthly["note"] != ""].iterrows():
        obs.append(f"Month {r['month']}: {r['note']}.")

    known = cats[cats["category"] != UNKNOWN]
    c1 = known.sort_values("distinct_orders", ascending=False).iloc[0]
    c2 = known.sort_values("products", ascending=False).iloc[0]
    obs.append(f"Category in the most distinct orders: {c1['category']} "
               f"({int(c1['distinct_orders']):,} orders). Category with the "
               f"most products: {c2['category']} ({int(c2['products']):,}).")

    s = states.iloc[0]
    ov = state_overlap.iloc[0]
    obs.append(f"State with the most unique customers: {s['customer_state']} "
               f"({int(s['unique_customers']):,} state-level count, "
               f"{s['pct_of_state_level_total']}% of the "
               f"{int(ov['sum_of_state_level_unique_customers']):,} "
               "state-level total).")
    if int(ov["customers_in_more_than_one_state"]) == 0:
        obs.append("Every customer_unique_id appears in exactly one state, so "
                   "state counts are mutually exclusive and add up to "
                   f"{int(ov['overall_unique_customers']):,} unique customers.")
    else:
        obs.append(f"{int(ov['customers_in_more_than_one_state']):,} "
                   "customer_unique_id values appear in more than one state. "
                   "State counts are not mutually exclusive: they add up to "
                   f"{int(ov['sum_of_state_level_unique_customers']):,}, "
                   f"while overall unique customers are "
                   f"{int(ov['overall_unique_customers']):,}. Percentages use "
                   "the state-level total as denominator.")

    p = pay_type.iloc[0]
    obs.append(f"Most frequent payment type: {p['payment_type']} "
               f"({p['pct_of_payment_rows']}% of payment rows). Payments are "
               "order-level, and one order can have several payment rows.")

    price = pf_stats.loc[pf_stats["column"] == "price"].iloc[0]
    fr = pf_stats.loc[pf_stats["column"] == "freight_value"].iloc[0]
    obs.append(f"Item price: median {price['50%']:.2f}, mean {price['mean']:.2f}, "
               f"maximum {price['max']:.2f}, skewness {price['skew']:.2f}.")
    obs.append(f"Freight value: median {fr['50%']:.2f}, mean {fr['mean']:.2f}, "
               f"{int(fr['zero_values']):,} lines with zero freight.")

    multi = int((order_level["item_lines"] > 1).sum())
    obs.append(f"{multi:,} orders have more than one item line "
               f"({pct(multi, total_orders):.1f}% of orders).")

    r = recon.iloc[0]
    obs.append(f"Of {int(r['orders_compared']):,} orders with both items and "
               f"payments, {int(r['payment_equals_price_plus_freight (within 0.01)']):,} "
               "have a total payment equal to price + freight (within 0.01); "
               f"payment is higher for {int(r['payment_higher']):,} and lower "
               f"for {int(r['payment_lower']):,}. Item price and payment value "
               "are different measures.")

    for key, label in [("item_spearman", "item level"),
                       ("order_spearman", "order level")]:
        best = strongest_pair(corr.get(key))
        if best is None:
            continue          # no valid pair: skip this observation
        (name_a, name_b), value = best
        obs.append(f"Strongest Spearman correlation at {label}: "
                   f"{name_a} vs {name_b} = {value:.2f}. "
                   "Correlation does not show cause.")
    return obs


# ----------------------------------------------------------------------
# 9. Main
# ----------------------------------------------------------------------
def run(clean_dir, out_dir, fig_dir, make_plots):
    data_root = (PROJECT_DIR / "data").resolve()
    for target in (out_dir, fig_dir):
        if data_root in target.resolve().parents or target.resolve() == data_root:
            raise ValueError("Outputs must not be written inside data/")
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    checks = Checks()
    print("Loading cleaned data (read-only) ...")
    data = load_data(clean_dir)

    print("Running validation checks ...")
    validate_data(data, checks)
    order_level = build_order_level(data, checks)

    print("Calculating EDA tables ...")
    overview, distinct = dataset_overview(data)
    desc = descriptive_stats(data)
    missing = missing_value_table(data)
    dtypes = column_data_types(data)
    missing_dates = missing_dates_by_status(data["orders"], checks)
    status = status_distribution(data["orders"], checks)
    monthly = monthly_orders(data["orders"], checks)
    cats = category_analysis(data, checks)
    states, state_overlap = customers_by_state(data, checks)
    pay_type, installments, rows_per_order = payment_analysis(data["payments"], checks)
    pf_stats = price_freight_analysis(data["order_items"])
    recon = order_reconciliation(order_level)
    corr = correlation_analysis(data, order_level)

    tables = {
        "01_dataset_overview.csv": overview, "02_distinct_counts.csv": distinct,
        "01b_column_data_types.csv": dtypes,
        "04b_missing_dates_by_status.csv": missing_dates,
        "08b_customer_state_overlap.csv": state_overlap,
        "03_descriptive_statistics.csv": desc, "04_missing_values.csv": missing,
        "05_order_status.csv": status, "06_monthly_orders.csv": monthly,
        "07_category_analysis.csv": cats, "08_customers_by_state.csv": states,
        "09_payment_types.csv": pay_type, "10_payment_installments.csv": installments,
        "11_payment_rows_per_order.csv": rows_per_order,
        "12_price_freight_statistics.csv": pf_stats,
        "13_order_payment_reconciliation.csv": recon,
    }
    for name, df in tables.items():
        save_table(df, out_dir, name)
    for key, df in corr.items():
        if isinstance(df, pd.DataFrame):
            save_table(df.round(4), out_dir, f"14_corr_{key}.csv", index=True)

    if make_plots:
        print("Creating charts ...")
        ov = state_overlap.iloc[0]
        state_note = ""
        if int(ov["customers_in_more_than_one_state"]) > 0:
            state_note = (f"A customer is counted in every state where they "
                          f"appear ({int(ov['customers_in_more_than_one_state']):,} "
                          "appear in more than one state)")
        make_charts(overview, missing, status, monthly, cats, states, pay_type,
                    installments, data["order_items"], corr, fig_dir,
                    state_note)

    observations = build_observations(overview, status, monthly, cats, states,
                                      pay_type, pf_stats, corr, order_level, recon,
                                      state_overlap)
    (out_dir / "observations.txt").write_text("\n".join(observations), encoding="utf-8")

    check_df = checks.frame()
    save_table(check_df, out_dir, "00_validation_checks.csv")
    summary = {
        "rows_per_table": {r["table"]: int(r["rows"]) for _, r in overview.iterrows()},
        "integrity_checks": int((check_df["kind"] == "integrity").sum()),
        "integrity_failures": checks.failures(),
        "reference_matches": int((check_df["result"] == "MATCH").sum()),
        "reference_differences": int((check_df["result"] == "DIFFERENT").sum()),
        "order_level_rows_used_for_correlation": int(corr.get("order_level_rows_used", 0)),
        "customer_state_overlap": state_overlap.iloc[0].to_dict(),
        "observations": observations,
    }
    (out_dir / "eda_summary.json").write_text(
        json.dumps(summary, indent=2,
                   default=lambda o: o.item() if hasattr(o, "item") else str(o)),
        encoding="utf-8")

    print("\n================ VALIDATION RESULTS ================")
    print(check_df.to_string(index=False))
    print("\n================ OBSERVATIONS ================")
    for line in observations:
        print("-", line)
    print(f"\nIntegrity checks failed: {checks.failures()}")
    print(f"Reference comparisons that differ from P6/P8: "
          f"{summary['reference_differences']}")
    return checks.failures()


def main():
    parser = argparse.ArgumentParser(description="P9 Exploratory Data Analysis")
    parser.add_argument("--clean-dir", type=Path, default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--fig-dir", type=Path, default=DEFAULT_FIG_DIR)
    parser.add_argument("--skip-plots", action="store_true")
    args = parser.parse_args()
    try:
        failures = run(args.clean_dir, args.out_dir, args.fig_dir,
                       not args.skip_plots)
    except (FileNotFoundError, ValueError) as error:
        print(f"\nERROR: {error}")
        return 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
