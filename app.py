
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "synthetic"
REPORTS = ROOT / "reports" / "p10"
CLEAN = ROOT / "data" / "clean"


# --------------------------------------------------
# 2. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Product Returns & Refund Analysis",
    page_icon="📊",
    layout="wide"
)


# --------------------------------------------------
# 3. DATA LOADING FUNCTIONS
# --------------------------------------------------

@st.cache_data
def load_data(scenario):

    folder = DATA / scenario

    returns = pd.read_csv(folder / "returns.csv")
    refunds = pd.read_csv(folder / "refunds.csv")
    transactions = pd.read_csv(folder / "refund_transactions.csv")
    ledger = pd.read_csv(folder / "returns_ledger.csv")

    return returns, refunds, transactions, ledger


@st.cache_data
def load_scenarios():

    return pd.read_csv(
        REPORTS / "01_scenario_comparison.csv"
    )


@st.cache_data
def load_category_data(returns):

    items = pd.read_csv(
        CLEAN / "order_items_clean.csv"
    )

    products = pd.read_csv(
        CLEAN / "products_clean.csv"
    )

    # Join selected scenario returns with order items
    category_data = returns[
        ["order_id", "order_item_id"]
    ].merge(
        items[
            ["order_id", "order_item_id", "product_id"]
        ],
        on=["order_id", "order_item_id"],
        how="left",
        validate="many_to_one"
    )

    # Join product category information
    category_data = category_data.merge(
        products[
            ["product_id", "product_category_name_english"]
        ],
        on="product_id",
        how="left",
        validate="many_to_one"
    )

    # Retain missing categories as Unknown
    category_data[
        "product_category_name_english"
    ] = (
        category_data[
            "product_category_name_english"
        ]
        .fillna("Unknown")
    )

    # Calculate category-wise return records
    categories = (
        category_data.groupby(
            "product_category_name_english"
        )
        .size()
        .reset_index(name="return_records")
        .sort_values(
            "return_records",
            ascending=False
        )
    )

    unknown_count = (
        category_data[
            "product_category_name_english"
        ] == "Unknown"
    ).sum()

    return categories, unknown_count


# --------------------------------------------------
# 4. DASHBOARD HEADER
# --------------------------------------------------

st.title("Product Returns & Refund Analysis")

st.caption(
    "Brazilian E-Commerce | Olist Dataset | "
    "Synthetic Returns and Refunds"
)

st.warning(
    "Important: The original Olist dataset contains no actual "
    "return or refund records. All return and refund data "
    "displayed here is synthetic and generated using "
    "documented assumptions. This dashboard presents "
    "scenario-based analysis, not observed customer behaviour."
)


# --------------------------------------------------
# 5. SIDEBAR CONTROLS
# --------------------------------------------------

st.sidebar.header("Dashboard Controls")

scenario_options = {
    "Low — 3%": "low_3pct",
    "Base — 6%": "base_6pct",
    "High — 10%": "high_10pct"
}

selected_label = st.sidebar.selectbox(
    "Select return scenario",
    list(scenario_options.keys()),
    index=1
)

selected_scenario = scenario_options[selected_label]


# --------------------------------------------------
# 6. LOAD SELECTED SCENARIO DATA
# --------------------------------------------------

returns, refunds, transactions, ledger = load_data(
    selected_scenario
)

scenario_table = load_scenarios()

# Convert dates
returns["return_date"] = pd.to_datetime(
    returns["return_date"]
)

returns["return_month"] = (
    returns["return_date"]
    .dt.to_period("M")
    .astype(str)
)


# --------------------------------------------------
# 7. SCENARIO-SPECIFIC ANALYSIS
# --------------------------------------------------

# Return reasons
reasons = (
    returns.groupby("return_reason")
    .size()
    .reset_index(name="return_records")
    .sort_values(
        "return_records",
        ascending=False
    )
)

# Return outcomes
outcomes = (
    ledger.groupby("outcome_class")
    .size()
    .reset_index(name="return_records")
)

# Monthly return trend
monthly = (
    returns.groupby("return_month")
    .size()
    .reset_index(name="return_records")
    .sort_values("return_month")
)

# Refund attempts by status
refund_status = (
    refunds.groupby("refund_status")
    .size()
    .reset_index(name="attempts")
)

# Category analysis for selected scenario
categories, unknown_category_count = load_category_data(
    returns
)


# --------------------------------------------------
# 8. REFUND AMOUNT CALCULATIONS
# --------------------------------------------------

processed_amount = refunds.loc[
    refunds["refund_status"] == "processed",
    "refund_amount"
].sum()

pending_amount = refunds.loc[
    refunds["refund_status"] == "pending",
    "refund_amount"
].sum()

failed_amount = refunds.loc[
    refunds["refund_status"] == "failed",
    "refund_amount"
].sum()


# --------------------------------------------------
# 9. KEY PERFORMANCE INDICATORS
# --------------------------------------------------

total_returns = len(returns)
total_transactions = len(transactions)
total_attempts = len(refunds)

accepted_returns = (
    ledger["outcome_class"] == "accepted"
).sum()

st.subheader(
    f"Overview — {selected_label} Scenario"
)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Return Records",
    f"{total_returns:,}"
)

col2.metric(
    "Refund Attempts",
    f"{total_attempts:,}"
)

col3.metric(
    "Unique Refund Transactions",
    f"{total_transactions:,}"
)

col4.metric(
    "Processed Refund Amount",
    f"R$ {processed_amount:,.2f}"
)

col5, col6, col7 = st.columns(3)

col5.metric(
    "Pending Refund Amount",
    f"R$ {pending_amount:,.2f}"
)

col6.metric(
    "Failed Attempt Amount",
    f"R$ {failed_amount:,.2f}"
)

col7.metric(
    "Accepted Return Outcomes",
    f"{accepted_returns:,}"
)

st.divider()


# --------------------------------------------------
# 10. SCENARIO COMPARISON
# --------------------------------------------------

st.subheader("1. Return Scenario Comparison")

fig_scenario = px.bar(
    scenario_table,
    x="scenario",
    y="generated_return_records",
    color="scenario",
    text="generated_return_records",
    title="Generated Return Records Across Scenarios"
)

fig_scenario.update_layout(
    xaxis_title="Scenario",
    yaxis_title="Return Records",
    showlegend=False
)

st.plotly_chart(
    fig_scenario,
    width="stretch"
)


# --------------------------------------------------
# 11. RETURN REASONS AND OUTCOMES
# --------------------------------------------------

st.subheader("2. Return Reasons and Outcomes")

left, right = st.columns(2)

with left:

    fig_reasons = px.bar(
        reasons,
        x="return_records",
        y="return_reason",
        orientation="h",
        title="Return Reasons",
        text="return_records"
    )

    fig_reasons.update_layout(
        yaxis={
            "categoryorder": "total ascending"
        },
        xaxis_title="Return Records",
        yaxis_title="Reason"
    )

    st.plotly_chart(
        fig_reasons,
        width="stretch"
    )


with right:

    fig_outcomes = px.pie(
        outcomes,
        names="outcome_class",
        values="return_records",
        title="Return Outcome Distribution",
        hole=0.4
    )

    st.plotly_chart(
        fig_outcomes,
        width="stretch"
    )


# --------------------------------------------------
# 12. REFUND PROCESSING ANALYSIS
# --------------------------------------------------

st.subheader("3. Refund Processing Analysis")

left, right = st.columns(2)

with left:

    fig_refunds = px.bar(
        refund_status,
        x="refund_status",
        y="attempts",
        color="refund_status",
        text="attempts",
        title="Refund Attempts by Status"
    )

    fig_refunds.update_layout(
        xaxis_title="Refund Status",
        yaxis_title="Number of Attempts",
        showlegend=False
    )

    st.plotly_chart(
        fig_refunds,
        width="stretch"
    )


with right:

    refund_amounts = pd.DataFrame({
        "Refund Status": [
            "Processed",
            "Pending",
            "Failed attempts"
        ],
        "Amount (R$)": [
            processed_amount,
            pending_amount,
            failed_amount
        ]
    })

    fig_amounts = px.bar(
        refund_amounts,
        x="Refund Status",
        y="Amount (R$)",
        color="Refund Status",
        text_auto=".2f",
        title="Refund Amount by Attempt Status"
    )

    st.plotly_chart(
        fig_amounts,
        width="stretch"
    )

st.caption(
    "Processed amounts represent successful refund attempts. "
    "Pending amounts are not yet refunded. Failed attempts are "
    "not counted as successful refunds. Retries can cause "
    "attempts to exceed transactions."
)


# --------------------------------------------------
# 13. MONTHLY RETURN TREND
# --------------------------------------------------

st.subheader("4. Monthly Return Trend")

fig_monthly = px.line(
    monthly,
    x="return_month",
    y="return_records",
    markers=True,
    title="Monthly Synthetic Return Records"
)

fig_monthly.update_layout(
    xaxis_title="Return Month",
    yaxis_title="Return Records"
)

st.plotly_chart(
    fig_monthly,
    width="stretch"
)


# --------------------------------------------------
# 14. PRODUCT CATEGORY ANALYSIS
# --------------------------------------------------

st.subheader("5. Product Category Analysis")

st.info(
    f"Category analysis is based on the selected "
    f"{selected_label} scenario. "
    f"{unknown_category_count:,} return records with missing "
    "English product categories are retained under Unknown."
)

fig_categories = px.bar(
    categories.sort_values(
        "return_records"
    ).tail(10),
    x="return_records",
    y="product_category_name_english",
    orientation="h",
    text="return_records",
    title="Top 10 Product Categories by Return Records"
)

fig_categories.update_layout(
    xaxis_title="Return Records",
    yaxis_title="Product Category"
)

st.plotly_chart(
    fig_categories,
    width="stretch"
)


# --------------------------------------------------
# 15. DETAILED RECORDS
# --------------------------------------------------

st.subheader("6. Detailed Records")

tab1, tab2, tab3 = st.tabs([
    "Returns",
    "Refund Attempts",
    "Refund Transactions"
])


with tab1:

    st.dataframe(
        returns,
        width="stretch"
    )

    st.download_button(
        "Download Returns CSV",
        returns.to_csv(
            index=False
        ).encode("utf-8"),
        "returns.csv",
        "text/csv"
    )


with tab2:

    st.dataframe(
        refunds,
        width="stretch"
    )

    st.download_button(
        "Download Refund Attempts CSV",
        refunds.to_csv(
            index=False
        ).encode("utf-8"),
        "refunds.csv",
        "text/csv"
    )


with tab3:

    st.dataframe(
        transactions,
        width="stretch"
    )

    st.download_button(
        "Download Refund Transactions CSV",
        transactions.to_csv(
            index=False
        ).encode("utf-8"),
        "refund_transactions.csv",
        "text/csv"
    )


# --------------------------------------------------
# 16. METHODOLOGY AND LIMITATIONS
# --------------------------------------------------

st.divider()

st.subheader("Methodology and Limitations")

st.markdown("""
- Original source: Olist Brazilian E-Commerce Public Dataset.
- Return and refund records are synthetically generated.
- Return scenarios: 3%, 6%, and 10%.
- Category analysis is recalculated for the selected scenario.
- Missing English product categories are retained under Unknown.
- Assumed quantities are synthetic because the original item data
  has no quantity column.
- Order-level payments are allocated to item lines before
  refund calculations.
- Monetary values are shown in Brazilian reais (R$).
- No product cost data is available; profit is not calculated.
- Pending and failed refund attempts are not treated as
  processed refunds.
""")

st.success(
    "Dashboard loaded successfully."
)
