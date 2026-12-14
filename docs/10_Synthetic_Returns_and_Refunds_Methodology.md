# P10 – Synthetic Returns and Refunds: Methodology

**Project:** Product Returns and Refund Analysis
**Author:** Aprajita Mall, B.Tech CSE (2nd year), ABES Engineering College
**Stage:** P10 – Methodology only
**Status:** DRAFT FOR APPROVAL, revision 5. No synthetic records have been generated and no generator has been written. No SQL schema, source data or earlier document (P1–P9) has been changed.
**Date:** 14 December 2026

**Revision history**

| Revision | Summary |
|---|---|
| 1 | First draft: existing tables, evaluation of the five assumptions, quantity decision, payment allocation, return rate, refund rules, checks and conflicts. |
| 2 | Weighted fixed-count calibration of the return rate; quantity helper table; separation of production and constructed test records; refund status limits; star-schema migration plan; decisions D11 and D12. |
| 3 | C0 result (7,088) recorded with its limits; provisional D1 (Option B, 0.05, 0.25, 3); integer-cent allocation; sequential repeated-return dates; refunds finalised before the return status; two-part exclusion report; `dim_date` end date; deterministic output writing; decision and parameter registers. |
| 4 | Allocation sequence corrected so that quantities are assigned before unit allocation (Sections 6.1 and 8.1); order-level and item-line-level reconciliation with the new primary reason `no_eligible_item_lines` (Section 10.1); finite one-retry rule (Section 9.1); fixed-count allocation of reasons (Section 8.4); clarified definition of `K` (Section 5.5); explicit quantity consumption (Section 5.3); helper table restricted to eligible lines (Section 5.1); validation checks revised. Nothing is approved beyond the provisional D1. |
| 5 | Clarified the order eligibility and allocation sequence; added non-negative, decimal-safe monetary input validation; defined round-half-up for configured-share-to-count conversions; tightened retry timing and eligibility; strengthened order/item-line reconciliation identities. Nothing is approved beyond the provisional D1. |
| 6 | Defined repeated-return reason, quantity and outcome allocation; corrected the refund-state step reference; removed a duplicate validation heading. Recommended configuration defaults remain explicitly pending approval. |

---

## 0. How to read this document

Every statement carries one of these labels.

| Label | Meaning |
|---|---|
| **[VERIFIED]** | Read from a project file or from output you produced, with the source named. |
| **[PROPOSED]** | An assumption or rule suggested for this project. It is a choice, not a fact. |
| **[DECISION]** | Needs your approval before the generator is written (summary in Section 13). |
| **[UNVERIFIED]** | Believed true but not confirmed with the data or a source. It must be checked before it is relied on. |
| **[PROVISIONAL]** | A choice you have recorded, used for planning, and still open to change until final approval. |
| **[PENDING]** | Not yet decided. No value marked pending is approved. |

**Count-rounding convention [PROPOSED]:** whenever a configured share or rate is converted to an integer count, use `round_half_up(x) = floor(x + 0.5)` for non-negative `x`, evaluating `x` with decimal or exact rational arithmetic rather than binary floating-point. Do not use a language default `round()` that may use ties-to-even. This convention applies to `n_multi`, `n_3`, scenario `K`, and every other configured-share-to-count conversion. It does not replace largest-remainder allocation for money or for reason counts.

**Rule for the whole project:** Olist is the real base dataset. Returns, refunds, return reasons and their statuses are **synthetic**. Any pattern found later in them comes from the rules in this document, not from customers. Section 14 gives the wording to use in reports. The return rate in particular is a configured simulation parameter, not a statistic about Olist (Section 7.1).

---

## 1. Purpose and scope

Olist has no return, refund, return-reason or return-status records (P4, P5, P9). The later stages (SQL analysis of returns, KPIs, the Power BI dashboard, the test cases in the SRS) need such records. This document defines how a separate synthetic layer will be built on top of the real Olist orders so that it is transparent, reproducible and clearly labelled.

**In scope:** the generation rules, the payment allocation, the refund rules, the validation checks and the conflicts with the existing schemas.
**Out of scope here:** writing the generator, producing any record, changing `sql/schema.sql` or `sql/star_schema.sql`.

---

## 2. Verified facts about the real data

| # | Fact | Source |
|---|---|---|
| F1 | Olist has no return, refund, return-reason or return-status columns. | P4, P5, P9 |
| F2 | `order_items` has no quantity column. Each row is one item line, keyed by `(order_id, order_item_id)`. `order_item_id` is not unique on its own. | P5; your key test in P4 |
| F3 | 112,650 order-item rows across 99,441 orders. 9,803 orders (9.9%) have more than one item line. | P9 §3 (Figure 1 text) |
| F4 | Payments are recorded per order, not per item. An order can have several payment rows. | P5, P9 §11 |
| F5 | 96,478 orders (97.02%) have status `delivered`. Other statuses: shipped 1,107, canceled 625, unavailable 609, invoiced 314, processing 301, created 5, approved 2. | P9 Table 8 |
| F6 | 8 of the 96,478 delivered orders have no customer delivery date. | P9 Table 6 |
| F7 | 775 orders have no item line. 1 order has no payment record. | P9 Table 15 |
| F8 | Of 98,665 orders that have both items and payments, 98,284 have total payment equal to item price plus freight (within 0.01). In 291 the payment is higher and in 90 it is lower. The reason for the differences is unknown. | P9 Table 15 |
| F9 | 189 orders have a flagged date anomaly: carrier date before purchase (166) and customer delivery before carrier date (23). They were kept in the data. | P6 §5 |
| F10 | Purchase dates run from 2016-09-04 to 2018-10-17. September and October 2018 have almost no orders (16 and 4). | P9 §8 |
| F11 | The cleaned order dates are parsed as datetimes; invalid dates stop the cleaning script. | `src/clean_data.py` |
| F12 | Check C0 returned **7,088** for the query that counts `(order_id, product_id)` combinations with more than one item line. You reported this as 7,088 orders. The query counts combinations, so the number of distinct orders is not yet confirmed (check C0b). This is supporting evidence only. It does not prove that each line is one physical unit. | Your run of C0 (Section 5) |

**Not verified yet (checks listed in Section 10 as pre-flight checks):**
- How many delivered orders also have items, payments and no flagged anomaly (the exact eligible count).
- The number of distinct orders and lines behind the 7,088 repeated-product combinations (check C0b, Section 5).
- The latest customer delivery date in the data.

---

## 3. The existing `returns` and `refunds` tables

Source: `sql/schema.sql` (P7). All rows in both tables are meant to be synthetic.

### 3.1 `returns`

| Column | Type | Constraint in the schema | Notes |
|---|---|---|---|
| `return_id` | TEXT | PRIMARY KEY, NOT NULL | One row per return record. |
| `order_id` | TEXT | NOT NULL, part of composite FK | |
| `order_item_id` | INTEGER | NOT NULL, part of composite FK | |
| `return_date` | TEXT | NOT NULL | No format or range check. |
| `returned_quantity` | INTEGER | NOT NULL, `CHECK (returned_quantity > 0)` | No upper limit. |
| `return_reason` | TEXT | NOT NULL | Free text, no allowed list. |
| `return_status` | TEXT | NOT NULL | Free text, no allowed list. |
| `data_source` | TEXT | NOT NULL, DEFAULT `'synthetic'`, `CHECK (data_source = 'synthetic')` | Only the value `synthetic` is accepted. |
| `test_case` | TEXT | nullable | Label for deliberate test rows. |

Foreign key: `(order_id, order_item_id)` → `order_items(order_id, order_item_id)`. Index `idx_returns_order_item` exists.

### 3.2 `refunds`

| Column | Type | Constraint in the schema | Notes |
|---|---|---|---|
| `refund_id` | TEXT | PRIMARY KEY, NOT NULL | One row per refund transaction. |
| `return_id` | TEXT | NOT NULL, FK → `returns(return_id)` | One return can have many refunds. |
| `refund_date` | TEXT | NOT NULL | No format or range check. |
| `refund_amount` | REAL | NOT NULL, `CHECK (refund_amount >= 0)` | Zero is allowed. |
| `refund_status` | TEXT | NOT NULL | Free text, no allowed list. |
| `data_source` | TEXT | NOT NULL, DEFAULT `'synthetic'`, `CHECK (data_source = 'synthetic')` | |
| `test_case` | TEXT | nullable | |

Index `idx_refunds_return` exists. The tests in `src/test_schema_constraints.py` already show that a refund for a missing return and a non-synthetic `data_source` are rejected, and that two refunds can be linked to one return.

### 3.3 What the schema enforces and what it does not

| Rule | Enforced by the schema? |
|---|---|
| Return points to an existing order item | **Yes** (foreign key, when `PRAGMA foreign_keys = ON`) |
| Refund points to an existing return | **Yes** |
| Unique `return_id` and `refund_id` | **Yes** (primary keys) |
| Positive returned quantity, non-negative refund amount | **Yes** (CHECK) |
| Every row labelled synthetic | **Yes** (CHECK) |
| Return after delivery, within a window | **No** |
| Refund date not before return date | **No** |
| Cumulative returned quantity ≤ ordered quantity | **No** |
| Cumulative refunds ≤ allocated paid amount | **No** |
| Allowed lists for reasons and statuses | **No** |
| Return only for delivered orders | **No** |

Everything in the "No" rows must be guaranteed by the generator and proved by the validation checks in Section 10. The schema will not catch a mistake.

---

## 4. Evaluation of the five proposed assumptions

### 4.1 Summary

| # | Assumption | Verdict | Recommendation |
|---|---|---|---|
| A1 | Only delivered orders are eligible | **Sound**, with three extra conditions | Adopt. Add the conditions below. |
| A2 | 30-day return window after delivery | **Reasonable as a parameter**, not an Olist fact | Adopt as `return_window_days = 30`, configurable. |
| A3 | One unit per order-item row | **Weak on its own** | Decide between two options (Section 5). |
| A4 | Documented list of reasons and statuses | **Needed** | Adopt the lists in Section 4.4. |
| A5 | Fixed random seed | **Necessary but not sufficient** | Adopt, with the extra reproducibility steps below. |

### 4.2 A1 – Only delivered orders

Delivered orders are the only ones where a customer has received a product that can be sent back. This also respects your rule that canceled and unavailable orders are not returns (F5).

**[PROPOSED]** An order line is eligible only if all of these are true:
1. `order_status = 'delivered'`.
2. `order_delivered_customer_date` is present (this removes the 8 delivered orders without a delivery date, F6).
3. The order has at least one item line and at least one payment row (F7).
4. The order's monetary inputs pass validation and its payment allocation is feasible: every `payment_value`, item `price` and `freight_value` is present, finite, non-negative and exactly representable in cents; the order paid amount and total line weight are both above 0 (Section 6.1). An order with a missing, invalid, non-finite or negative monetary value is excluded under priority 5 in Section 10.1.
5. The order is not among the 189 flagged date anomalies (F9). The delivery date sets the return date, so an order whose dates are doubtful should not drive it. [DECISION D6, approved]
6. At least one item line is **eligible**, meaning its allocation is at least 3 cents, so that each assumed unit (at most 3) carries at least 1 cent. An order that passes conditions 1 to 5 but has no eligible line is excluded as `no_eligible_item_lines` (Section 10.1).

The upper limit on eligible orders is 96,470 (96,478 minus 8). The real count will be lower after conditions 3 to 6 and will be printed by the generator's pre-flight report.

**Limitation:** real shops also refund canceled or undelivered orders (for example, a failed delivery). Those are cancellations, not product returns, and are excluded on purpose.

### 4.3 A2 – 30-day window

The window is a modelling assumption. Olist does not publish a return policy in this dataset (F1). A return date must be after the delivery date and no later than 30 days after it. The approved value of return_window_days is 30 (Decision D2 is unrelated to this parameter; see the approved parameter register in Section 13.2).
**[UNVERIFIED]** I recall that Brazilian consumer law gives a short withdrawal period for online purchases, but I have not checked it here. Do not cite any legal period in your report without a source. A configurable window lets you change it later.

The lag within the window is not uniform. The approved distribution is: days 1–3 (20%), days 4–7 (30%), days 8–14 (30%), and days 15–30 (20%). These are illustrative simulation assumptions, not measured customer behaviour. The generator uses this configured distribution to assign return dates.

### 4.4 A4 – Return reasons and statuses

**[APPROVED] Return reasons** (stored in `returns.return_reason` and later in `dim_return_reason`):

| Reason | Meaning |
|---|---|
| `defective_product` | Item does not work properly |
| `damaged_in_transit` | Item arrived damaged |
| `wrong_item_received` | Different item from the one ordered |
| `not_as_described` | Item differs from the listing |
| `changed_mind` | Customer no longer wants it |
| `late_delivery` | Item arrived later than the customer accepted |
| `other` | Any other reason |

The approved reason weights are illustrative synthetic simulation parameters (Decision D4). They are defined in `config/p10_config.json` and must not be interpreted as observed Olist customer behaviour.

**[APPROVED] Return statuses** (one status per return):

| Status | Meaning | May have refunds? |
|---|---|---|
| `requested` | Customer asked for a return, not yet decided | No |
| `approved` | Return accepted | Yes |
| `received` | Item received back by the seller | Yes |
| `refunded` | Refund completed | Yes, and every refund is `processed` |
| `rejected` | Return not accepted | **No** |

**[APPROVED] Refund statuses** (one per refund transaction): `pending`, `processed`, `failed`.

The final return status is **derived after** the refund transactions are finalised (Section 9.3). In particular, `refunded` is used only when the planned refund value is fully processed.

Neither list is enforced by the current schema (Section 3.3). The generator and the validation checks must enforce them.

### 4.5 A5 – Fixed seed

A fixed seed makes the output repeatable, but only if the rest of the process is also fixed. **[PROPOSED]**
- Use `numpy.random.default_rng` with one documented seed (default 42). Create **independent random streams** from it with `numpy.random.SeedSequence(seed).spawn(...)`: one each for quantities, product weights, line selection, return attributes, refund splits and test fixtures. A change in one step then does not shift the random numbers of another.
- Sort the eligible item lines by `(order_id, order_item_id)` before drawing any random number, so file order does not change the result.
- Save a `generation_manifest.json` with the seed, the full configuration, the library versions (NumPy 2.5.3, Pandas 3.0.6), the input row counts, the output row counts and a SHA-256 hash of each output file.
- Record that NumPy does not promise the same random stream across versions. The saved hash is the real proof of reproducibility.
- Write the outputs in a fixed, deterministic format (Section 8.2), so that identical input gives byte-identical files.
- Run the generator with several different seeds and report how much the main KPIs change. This shows that the findings do not depend on one lucky seed.

---

## 5. Quantity: the main open decision

**The problem.** Olist has no quantity column (F2). Your SRS asks for partial returns, repeated returns and a cumulative returned quantity that does not exceed the ordered quantity (FR-11, FR-12, FR-27, V-02). All of these need an ordered quantity, which does not exist in the data. Any value used is an assumption and must never be called "actual ordered quantity".

**Pre-flight check C0: executed.** You ran this query on the database:

```sql
SELECT COUNT(*) AS orders_with_repeated_product
FROM (
    SELECT order_id, product_id
    FROM order_items
    GROUP BY order_id, product_id
    HAVING COUNT(*) > 1
);
```

**Result: 7,088** **[VERIFIED by your run]**. You reported this as 7,088 orders with repeated product IDs across multiple order-item lines.

**Precision [PENDING check C0b].** As written, the query counts `(order_id, product_id)` combinations that appear on more than one item line. That equals the number of orders only if no order has two different repeated products. The number of distinct orders, and the number of lines inside these groups, are not yet known and must not be quoted until this follow-up is run:

```sql
SELECT COUNT(DISTINCT order_id) AS distinct_orders,
       COUNT(*)                 AS repeated_groups,
       SUM(n)                   AS lines_in_repeated_groups
FROM (
    SELECT order_id, product_id, COUNT(*) AS n
    FROM order_items
    GROUP BY order_id, product_id
    HAVING COUNT(*) > 1
);
```

**What C0 shows, and what it does not (supporting evidence only).** C0 shows that the same product ID is often listed on several lines of one order. That fits a dataset in which each line is one unit, so "one unit per line" is a **more reasonable working assumption**. It does **not** prove that each line is one physical unit. Repeated lines could have other recording reasons, and Olist does not document how units are recorded (F2). C0 is therefore **supporting evidence only**, never proof of physical item quantity. No report may say that C0 verified quantities.

**A tension to disclose.** If each Olist line really is one unit, then the assumed quantities 2 and 3 in Option B are an extra invention on top of the data. This is a stated limitation. It is accepted in D1 only so that partial and repeated returns can be tested (Section 5.3).

**[DECISION D1: APPROVED] Option B is the approved quantity assumption.**

| | Option A: one unit for every line | Option B: one unit for most lines, a configurable share with 2 or 3 |
|---|---|---|
| Rule | `assumed_ordered_quantity = 1` for all item lines. | 1 for most lines. A configurable share of eligible lines gets 2 or 3 (Section 5.2). |
| Schema change | None. | A new helper table `synthetic_item_quantity` (Section 5.1), created by a new script. The existing P7 tables stay untouched. |
| Partial returns by quantity | **Not possible.** A line of 1 unit is either returned or not. Partial returns could only be shown as partial refunds. | **Possible.** Returned quantity can be less than the assumed ordered quantity. |
| Repeated (legitimate) returns | Only possible after a `rejected` return, because rejected returns do not use up quantity (Section 5.3). | Possible for lines with quantity above 1, and also after a rejected return. |
| SRS fit | FR-11 and the partial-return test of FR-27 are only partly met. | FR-11, FR-12 and FR-27 can be met. |
| Risk | Simple, but weaker for the SRS. | More invented structure on real lines. It must be labelled as an assumption everywhere. |

**Approved D1 decision: Option B**, with these values:
| Parameter | Approved value |
|---|---|
| Option | **B** (helper table, a share of lines with assumed quantity 2 or 3) |
| `multi_quantity_share` | **0.05** |
| `quantity_3_share_of_multi` | **0.25** |
| `max_returns_per_line` | **3** |

The Option B quantity assumptions are approved under Decision D1. All quantities must remain labelled as **assumed synthetic quantities** in the helper table, reports, charts and KPIs. They must never be presented as original Olist values.

### 5.1 Helper table `synthetic_item_quantity` (Option B)

**[PROPOSED]** The helper table contains **only eligible item lines**, with one row for every eligible line, including lines with quantity 1. A missing row therefore never has to mean "1".

- Its row count equals the eligible item-line count `N` (Section 10.1).
- Each eligible line appears **exactly once**.
- **Excluded item lines never appear in it.** This covers lines below 3 cents, lines of orders that failed an order-level check, and lines of orders with no eligible line.
- It is written in step 7 of Section 6.1 and in step 7 of Section 8.1, after the eligible lines are known and before any unit allocation.

| Column | Type | Constraint | Meaning |
|---|---|---|---|
| `order_id` | TEXT | NOT NULL, part of primary key | Order of the item line |
| `order_item_id` | INTEGER | NOT NULL, part of primary key | Item line within the order |
| `assumed_ordered_quantity` | INTEGER | NOT NULL, `CHECK (assumed_ordered_quantity IN (1, 2, 3))` | **Assumed** units on the line. Not an Olist value. |
| `quantity_basis` | TEXT | NOT NULL, DEFAULT `'assumed_synthetic'`, `CHECK (quantity_basis = 'assumed_synthetic')` | Label that the quantity is an assumption |
| `data_source` | TEXT | NOT NULL, DEFAULT `'synthetic'`, `CHECK (data_source = 'synthetic')` | Same convention as `returns` and `refunds` |

- **Key and links:** primary key `(order_id, order_item_id)`, foreign key `(order_id, order_item_id)` → `order_items(order_id, order_item_id)`. `returns` keeps its own foreign key to `order_items`. Cumulative-quantity checks join `returns` to this table on the same two columns.
- **Storage:** a table in `data/product_returns.db`, created by a **new** script (proposed name `sql/migrations/P10_001_synthetic_item_quantity.sql`), and a CSV copy `data/synthetic/synthetic_item_quantity.csv`. `sql/schema.sql` is not edited.
- **Relational schema:** one new table that references `order_items`. No existing table or column changes.
- **Star schema:** no new dimension. The star facts keep `returned_quantity`. The assumed ordered quantity, which is needed for the product-unit return rate, is read from the relational helper table. An optional copy of it on `fact_returns` is part of the star migration (Section 12.1, decision D9).
- **Labelling:** the column name contains "assumed", the `quantity_basis` column repeats it, and any chart, table or KPI that uses it says "assumed quantity".

If D1 is Option A, the table is not needed and every quantity is 1.

### 5.2 How the assumed quantities are generated

**[APPROVED, D1]** Two config parameters:

| Parameter | Approved value | Meaning |
|---|---|---|
| `multi_quantity_share` | 0.05 | Share of eligible lines with an assumed quantity above 1 |
| `quantity_3_share_of_multi` | 0.25 | Share of those lines that get 3 instead of 2 |

This stage follows the line allocations (Section 6.1, steps 1 to 5) and the eligibility rules, and it comes **before** the unit allocations (Section 6.1, steps 8 to 10). It applies to the **eligible lines only**. Steps, with a fixed seed and **fixed counts** (not independent coin flips):
1. Sort the eligible lines by `(order_id, order_item_id)`. Let their number be `N`.
2. `n_multi = round_half_up(multi_quantity_share × N)` and `n_3 = round_half_up(quantity_3_share_of_multi × n_multi)`, using the convention in Section 0.
3. Using the quantity random stream (Section 4.5), draw a random permutation of the `N` lines.
4. The first `n_3` lines in the permutation get quantity 3, the next `n_multi − n_3` get 2, and all others get 1.

Properties: the same seed and the same eligible lines give the same table. The realised shares equal the configured shares to within one line. The choice does not depend on price, product or category, so it adds no hidden pattern. Quantities are assigned **before** returning lines are selected and are independent of the product propensity in Section 7.

### 5.3 Rejected returns, repeated returns and cumulative limits

**Definitions [PROPOSED].**
- `Q` = assumed ordered quantity of an item line.
- **Consumed quantity** of a line = the sum of `returned_quantity` over its returns whose status is **not** `rejected` (that is `requested`, `approved`, `received` or `refunded`). An undecided `requested` return counts, which is the cautious choice.
- **Remaining quantity** = `Q` − consumed quantity.

| Rule | Definition |
|---|---|
| RQ1 | A `rejected` return consumes no quantity and has no refunds, so it also uses no refund headroom. |
| RQ2 | After a rejected return, the full remaining quantity is available again. The customer may try again with a **new** `return_id`. |
| RQ3 | A later return of the same line is allowed only if its `returned_quantity` is at least 1 and not above the remaining quantity at that time. |
| RQ4 | **Return dates are generated one return at a time, in order.** A further return must be dated at least 1 day after the previous return of that line **and** no later than the delivery date plus `return_window_days`. The date is drawn from the lag distribution cut to the days that are still valid. If no valid day remains, **no further return is generated** for that line (Section 8.1, step 11). |
| RQ5 | A line has at most `max_returns_per_line` return records (**Approved value 3**, D1). Every return record counts, including `rejected` ones. |
| RQ6 | Under Option B, a second return after an `approved`, `received` or `refunded` first return exists only when quantity remains (for example, `Q` = 3, first return 1 unit, second return 1 or 2 units). Under Option A (`Q` = 1), a second return exists only after a `rejected` first return. |
| RQ7 | **Refund limits apply to the item line, across all of its returns.** The committed refund amounts (Section 9.1) of every return of the line add up to no more than `allocated(i)`. |

**Quantity consumption by status.** The outcome class of a return (Section 9.3) is fixed before any refund is planned, so a later status change can never alter consumption.

| Return status | Consumes units? | Quantity consumed |
|---|---|---|
| `rejected` | **No** | **0** |
| `requested` | Yes | its `returned_quantity` |
| `approved` | Yes | its `returned_quantity` |
| `received` | Yes | its `returned_quantity` |
| `refunded` | Yes | its `returned_quantity` |

The cumulative quantity consumed by the non-rejected returns of a line must **never exceed** the assumed quantity of that line. Repeated returns obey the same limit. Each later return must also satisfy the sequential date and return-window rule (RQ4).

The refund base of a return is the sum of the **unit allocations** of the units it covers (Section 6.1). The units of a line are used once each, in order, by the non-rejected returns. Their allocations add up to the line allocation exactly, in integer cents, so the refund bases of all non-rejected returns can never exceed `allocated(i)`. The limit is still checked at line level (checks AM3, UA1 to UA3 and Q2).

### 5.4 Rules that apply to both options

- The assumed ordered quantity is always called an **assumed synthetic quantity**.
- The product-unit return rate in the SRS (returned units ÷ sold units) can only be calculated with assumed sold units. It must be labelled as based on assumed quantities.

### 5.5 First returns, `K` and repeated returns

- **`K`** is the exact number of **distinct eligible item lines** selected for a first return in a scenario (Section 7.3).
- Each of these `K` lines receives **exactly one first return**. A first return is the return with sequence number 1 for its line.
- A **repeated return** is a further return record on a line that already has a first return (sequence number 2 or 3). It is a **separate record**. Repeated returns are generated only on lines that were already selected, and they **do not increase `K`**.
- The approved scenario rates (3%, 6% and 10%, Decision D2) apply to the **first-return selection**, not to the total number of return records. The total number of return records in a scenario is `K` plus the number of repeated returns.

---

## 6. Item-level payment allocation

**The problem.** Payment values exist per order (F4). A refund for one item cannot be checked against "the amount paid for that item" unless an item-level paid amount is defined. P5 rule V-05 says an allocation method must be documented first. This section defines it. The result is an **allocated** amount, never an actual item payment. The payment records are real Olist data. The split across items, and the quantities used to split a line into units, are assumptions.

### 6.1 Proposed rule (all arithmetic in integer cents, in a fixed order)

**[PROPOSED]** No floating-point money is used. Every amount is converted once to **integer cents** from its decimal text value (for example with a decimal type, or by reading the digits), never by multiplying a float.

**The sequence is fixed. A unit allocation can only be calculated after the assumed quantity of its line is known, so the quantities are assigned in the middle of the sequence (steps 6 and 7).**

*Stage A: order and line allocation (real payment records, no quantities needed)*

1. **Order paid amount.** For an order that has passed order-level priorities 1 to 4 in Section 10.1, `P(o)` is the sum of `payment_value` in cents over all its real Olist payment rows. Every `payment_value` must be present, finite, non-negative and exactly representable in cents. A payment row with a missing, invalid, non-finite or negative value makes the order fail monetary validation.
2. **Line weights.** For each item line `i` of the order: `w(i) = price_cents(i) + freight_cents(i)`. Every `price` and `freight_value` must be present, finite, non-negative and exactly representable in cents. Thus each `w(i) ≥ 0`, and `W = SUM of w(i)`. The order passes payment-allocation feasibility only if `P > 0` and `W > 0`, and every item line has valid monetary inputs. A failure is recorded under order-level priority 5 in Section 10.1.
3. **Date-anomaly exclusion before allocation.** After priorities 1 to 5 have been applied, apply priority 6 (the flagged date-anomaly check). Do not allocate lines for an order excluded by that priority. Only orders passing priorities 1 to 6 proceed to line allocation.
4. **Proportional allocation.** For each order passing priorities 1 to 6, allocate the paid amount across **all of its item lines**, including lines that may later fall below the 3-cent eligibility threshold. `base(i) = floor(P × w(i) / W)` in integer division.
5. **Deterministic integer-cent rounding (largest remainder).** `R = P − SUM of base(i)`, so `0 ≤ R < number of lines`. Give 1 extra cent to the `R` lines with the largest remainder `(P × w(i)) mod W`. Ties go to the smaller `order_item_id`. The result is `line_alloc(i)` in cents, and the sum of the line allocations across all weighted lines of the order equals `P(o)` **exactly**.

   A weighted line is **eligible** only if `line_alloc(i) ≥ 3` cents, so that every unit of a line with at most 3 units can carry at least 1 cent. Lines below 3 cents are excluded from return generation. **They are not re-allocated**, so the order still reconciles to `P(o)`. The sum of the allocations of the eligible lines is therefore at most `P(o)`.

*Stage B: assumed quantities (only for eligible lines)*

6. **Assign the assumed quantities** to the eligible lines using the approved quantity configuration (Decision D1) and the fixed-count method described in Section 5.2. The quantity is an **assumed synthetic quantity**, never an Olist value.
7. **Record the quantities** in `synthetic_item_quantity` (Section 5.1), one row per eligible line.

*Stage C: unit allocation (needs the quantities of step 6)*

8. **Divide each line across its assumed units.** With `Q(i)` the assumed quantity: `u = floor(line_alloc(i) / Q(i))` and `r = line_alloc(i) mod Q(i)`.
9. **Distribute the remaining cents deterministically.** Units are numbered 1 to `Q(i)`, a stable order. Units 1 to `r` receive `u + 1` cents and the other units receive `u` cents.
10. **Check the reconciliation.** The unit allocations of a line add up to `line_alloc(i)` **exactly**, and no unit allocation is larger than its line allocation. Nothing is divided again later.

*At return time (not part of the allocation sequence)*

11. **Refund base of a return.** The non-rejected returns of a line, in chronological order (ties by creation order), take the next unused unit numbers. The refund base of a return is the **sum of the unit allocations** of its units, in cents. Units are never shared or reused (Section 5.3).

**Limits that always hold:**
- A unit allocation is never calculated before the quantity of its line is assigned.
- The sum of the line allocations of an order never exceeds `P(o)`, and equals it exactly over the weighted lines.
- The sum of the unit allocations of a line equals its line allocation, and never exceeds it.
- The refund bases of all non-rejected returns of a line add up to at most `line_alloc(i)`, with no rounding error.

**Arithmetic illustration only (invented numbers, not data):** `line_alloc` = 1,001 cents and `Q` = 3 gives `u` = 333 and `r` = 2. The three units are 334, 334 and 333 cents, and 334 + 334 + 333 = 1,001. A return of 2 units would have a refund base of 668 or 667 cents, depending on which units it takes.

### 6.2 Why this rule

- For 98,284 of 98,665 compared orders, total payment already equals price plus freight (F8). In those orders the rule returns exactly price plus freight for each line.
- The rule always uses the real order payment as the total, so the item amounts add up to what the data says was paid.
- It also handles the 381 orders where payment and price-plus-freight differ (291 higher, 90 lower) without choosing a reason for the difference.
- Integer cents make every total exact, so checks need no tolerance.
- Allocating over all weighted lines first, and excluding small lines afterwards, avoids a circular rule: the 3-cent test needs the allocation, and the allocation must not depend on the test.

### 6.3 Alternatives and why they were not chosen

| Alternative | Problem |
|---|---|
| Use `price` alone as the paid amount | Ignores freight and any difference between payment and price. P5 and P9 say price must not be presented as the amount paid. |
| Split the order payment equally across lines | Gives an expensive and a cheap item the same amount. |
| Use `payment_value` directly as the item refund | Not allowed: it is an order-level amount. |
| Divide by quantity at the return step (`allocated / Q × returned_quantity`) | Produces fractions of a cent, and the parts may not add up to the line amount. Replaced by the unit allocation in steps 8 to 10. |
| Allocate only across lines that already pass the 3-cent test | Circular, because the test needs the allocation. It would also move the payment of a small line onto other lines. |

### 6.4 Limitations (must appear in the report)

1. It is an **assumed** split. Olist does not say how an order payment relates to each item.
2. The 381 orders with a different payment may include interest on instalments, vouchers or discounts (cause unknown, F8). The rule spreads the difference across lines in proportion to their weight, which may not match what happened.
3. Payment types are mixed (credit card, boleto, voucher, debit card). The refund method is not modelled.
4. Orders without items (775) or without payments (1) are not eligible (F7).
5. An order whose payment total or weight total is 0, or that has a line without a price or freight value, cannot be allocated and is excluded. It is counted in the pre-flight report. Whether any such order exists is **not yet verified**.
6. Freight is included in the allocation weight. Therefore, a full refund in this project includes the allocated freight share. **[DECISION D7, APPROVED]**
7. Within a line, the units that carry an extra cent are fixed by their number. This is arbitrary but deterministic, and it changes no total.
8. The assumed quantities used to divide a line into units are synthetic assumptions, not Olist quantities.

---

## 7. Synthetic return rate

### 7.1 What the rate is (and is not)

**The return rate is a configured simulation parameter. It is not a statistic about Olist, it was not measured, and it must never be reported as a finding or compared with a real return rate.** Olist has no return records (F1), so no rate can be derived from it. The rate is an input chosen by the project to make the later stages demonstrable.

**[PROPOSED] Definition used for calibration.** The **line return rate** is the share of eligible item lines that receive **at least one return record of any status**. The generator is calibrated to exactly this quantity. Other rates are **outputs** that follow from the generated data and are never configured values:
- the order return rate (orders with at least one return ÷ eligible orders),
- the product-unit return rate (returned units ÷ assumed units),
- the accepted-return rate (returns that are not `rejected`),
- every refund total.

### 7.2 Choosing the scenario values

- No outside industry figure is cited, because none has been verified.
- Choose a modest value, large enough that small categories still get enough returns for stable results. As an illustration, a rate of 6% applied to the smallest top-15 category (about 2,767 item lines in the P9 table) would give about 166 returns. That is arithmetic, not a finding.
- Run three **named scenarios** so that readers see the effect of the choice: `low`, `base` and `high`. **[DECISION D2]** I suggest 3%, 6% and 10% as illustrative inputs. They are my suggestion for you to approve or change, and have no empirical source.

### 7.3 Calibration: weighted fixed-count sampling

**[PROPOSED]** Instead of giving each line an independent probability, the generator selects **exactly `K` lines**, where

```
N = number of eligible item lines
K = round_half_up(rate × N)   (rate = 0.03, 0.06 or 0.10 for the chosen scenario; Section 0)
```

**`K` counts first returns only.** `K` is the exact number of **distinct eligible item lines** selected for a first return. Each of them receives exactly one first return. Repeated returns are separate records on the same lines and **do not increase `K`** (Section 5.5). The scenario rates apply to this first-return selection, not to the total number of return records.

**Why not an independent probability per line?** With a product propensity `m`, the probability of a line would be `rate × m`. That has two problems:
1. It can exceed 1 for a high-propensity product. A probability above 1 is invalid, and clipping it to 1 would change the realised rate.
2. The realised number of returning lines would vary from run to run. Its standard deviation is about `sqrt(N × rate × (1 − rate))`. For an upper bound of `N` = 112,650 and a rate of 6% this is about 80 lines (0.07 percentage points). That is small, but it means the configured rate is not met exactly.

Fixed-count selection removes both problems. It never computes a probability above 1, because a line is chosen by rank, and the realised count is exactly `K`.

**Product propensity.**
1. Each product receives one weight `w`, drawn once from a Gamma distribution with mean 1, then clipped to the range `[w_min, w_max]`. All lines of a product share its weight.
2. Approved config parameters (Decision D3): gamma distribution with shape = 2.0, scale = 0.2 and maximum weight = 5.0. These are illustrative synthetic simulation parameters, not empirical Olist measurements.
3. Every weight is strictly positive, so every eligible line can be selected and `K ≤ N` is always feasible.
4. The weight raises the **chance** of a line being selected. It does not multiply a probability.

**Selection (weighted sampling without replacement).**
1. For each line, draw `u` from a uniform distribution on (0, 1) using the selection random stream.
2. Compute the key `log(u) / w` (equivalent to the Efraimidis–Spirakis method).
3. Select the `K` lines with the largest keys.

Each line is selected at most once, and the same seed gives the same selection. A heavier product's lines are more likely to be selected, but the selection probability is **not exactly proportional** to the weight, and the effect flattens as `K / N` grows. The `high` scenario is therefore less product-specific than the `low` scenario.

**Nested scenarios [PROPOSED].** The keys are computed once per seed and reused for every scenario. The `low` selection is then a subset of the `base` selection, which is a subset of the `high` selection. Scenario comparisons then differ only by the rate and not by luck. State this in the report.

**Feasibility checks before selection (HARD):** `0 < rate < 1`, `K ≥ 1`, `K ≤ N`, `w_min > 0`, `w_min ≤ w_max`.

**Tolerance.** The configured rate must be achieved within **one line**: the number of selected lines equals `K` exactly, and `|realised rate − rate| ≤ 1 / N`. A failure stops the run (check S1).

**What the propensity does and does not do.** It makes some products return more often than others by random chance. Differences between products and categories in the output are therefore random artifacts of the seed, not discoveries about the market. Small products with few lines will have noisy rates. Any dashboard or report that ranks products or categories by return rate must say so.

### 7.4 Disclosure

Every output file, table, chart and report that uses synthetic data states: the scenario, the configured rate, `N` and `K`, the seed, and that the rate is a **configured simulation parameter, not an Olist statistic**. Section 14 gives the wording.

---

## 8. Generation steps (method only; nothing is run)

### 8.1 Steps

The order of the steps follows the eligibility and allocation sequence in Sections 6.1 and 10.1. Monetary feasibility is checked before the date-anomaly exclusion; actual line allocation is performed only for orders that pass priorities 1 to 6. A unit allocation is never calculated before the assumed quantity of its line exists.

1. Read the cleaned Olist tables (read-only). Never overwrite them.
2. Apply order-level exclusion priorities 1 to 4 in Section 10.1: non-delivered status, missing customer delivery date, no item lines, and no payment rows. Record the first applicable reason for each excluded order.
3. For orders that pass priorities 1 to 4, validate every payment `payment_value` and every item-line `price` and `freight_value`. Each value must be present, finite, non-negative and exactly representable in cents. Compute `P(o)` and `W(o)` using decimal-safe integer cents. Require `P(o) > 0` and `W(o) > 0`. An order failing any check is excluded under priority 5; do not allocate it.
4. Apply priority 6 (the flagged date-anomaly exclusion) to orders that pass priorities 1 to 5. Record the first applicable reason. Do not allocate lines for orders excluded here.
5. **Stage A line allocation.** For each order that passes priorities 1 to 6, allocate its paid amount across all item lines using largest-remainder rounding in integer cents (Section 6.1, steps 1 to 5). Do not remove or redistribute any line before this allocation is complete.
6. **Line eligibility and pre-flight report.** Mark a line eligible when its allocation is at least 3 cents. Keep lines below 3 cents in the allocation ledger, but exclude them from return generation; do not redistribute their allocations. If an order passing priorities 1 to 6 has no eligible line, assign the primary order-level reason `no_eligible_item_lines` (priority 7). Otherwise it is an eligible order. Write all order- and line-level reconciliation reports (Section 10.1), establish the eligible orders and lines and calculate `N`. Report C0 and C0b here.
7. **Assume the quantities.** Assign assumed ordered quantities to eligible lines only, using fixed counts (Section 5.2), and write the helper table (Section 5.1, Section 6.1 steps 6 and 7).
8. **Stage C unit allocation.** Divide each eligible line across its assumed units and distribute remaining cents by unit number (Section 6.1, steps 8 to 10).
9. Draw product weights, compute line keys, and select exactly `K` eligible lines for the scenario (Section 7.3). `K` counts distinct lines. Each selected line gets exactly one first return, and the scenario rate applies to this selection only (Section 5.5).
10. **First returns.** For each of the `K` lines, draw the reason, return date, returned quantity and outcome class:
    - **Reason:** by fixed-count allocation (Section 8.4), not by independent draws.
    - **Return date:** the number of days after delivery is drawn from the lag distribution, between 1 and `return_window_days` (delivery date means the calendar date of `order_delivered_customer_date`).
    - **Returned quantity:** 1 if the assumed quantity is 1. Otherwise the full quantity, except for a configurable `partial_return_share` of lines where it is drawn between 1 and the assumed quantity minus 1.
    - **Outcome class:** `rejected`, `not_yet_decided` or `accepted`. The class decides which units a return takes (Section 5.3) and whether it can have refunds. It is not the final return status.
11. **Repeated returns, generated sequentially.** For each selected line, use the configured `repeat_return_share` to decide whether to attempt another return, subject to RQ1–RQ6 (Section 5.3), the return-window limit and `max_returns_per_line`. Generate at most one additional return at a time. Its date must be at least 1 day after the previous return on that line and no later than delivery + `return_window_days`; draw the day from the lag distribution restricted to that valid range. If no valid day remains, stop generating returns for that line.
    - **Reason:** allocate reasons using the same configured reason weights and the same fixed-count/largest-remainder procedure as first returns, but calculate a separate allocation for the repeated-return cohort. Do not change first-return reason counts.
    - Outcome class: use the approved shares (accepted 70%, rejected 20%, not_yet_decided 10%) and the fixed-count/largest-remainder method used for first returns. Calculate the allocation separately for the repeated-return cohort. These are illustrative synthetic simulation assumptions, not empirical Olist measurements.
    - **Returned quantity:** for a `rejected` return, draw an integer uniformly from 1 to the assumed quantity `Q`; it consumes zero units. For `not_yet_decided` or `accepted`, draw an integer uniformly from 1 to the remaining assumed quantity. If no quantity remains, do not create a non-rejected repeat; a rejected repeat may still be created if the other limits permit it. Use the dedicated return-attribute random stream so this draw is reproducible.
    - Continue only while the line remains below `max_returns_per_line`. Every non-rejected return consumes its returned quantity; rejected returns consume none. The cumulative non-rejected quantity must never exceed the assumed quantity. Repeated returns are separate records and are not counted in `K`.
12. **Assign units and plan refunds.** For each line, give units to its non-rejected returns in date order (Section 6.1, step 11), which fixes each refund base. For accepted returns, draw the refund ratio, plan the value (rule R3), split it into planned transactions (rule R4), and draw attempts under the caps and one-retry rule of Section 9.1. Finalise every refund transaction, including retries, in this step.
13. **Assign the final return status** from the outcome class and finalised refund state (Section 9.3). A return is `refunded` only when its planned refund value is fully processed, with no pending transaction and no unrefunded amount.
14. Assign identifiers in a fixed order: `SYN-RET-00000001` and `SYN-REF-00000001` and so on. Returns are sorted by return date, then by `(order_id, order_item_id)`. Refunds follow their creation order, so a retry always has a higher number than the failed row it follows. The prefix makes a synthetic row recognisable outside the table.
15. Write production output files, ledgers and manifest (Section 8.2). Run validation checks (Section 10). Stop with an error if a hard check fails. Every production row has an empty `test_case` (check L6).
16. Deliberately constructed test records (Section 11) are not part of this run. They come from a separate, deterministic test step and never enter the production tables.

The generator has been implemented and executed. All three scenarios passed generator-level validation and the independent validation script. See the generated manifests and validation report in data/synthetic/. The synthetic outputs are excluded from Git.

### 8.2 Deterministic output writing

**[PROPOSED]** The same seed, configuration and input data must give **byte-identical files**. The following rules apply to every output file.

| Topic | Rule |
|---|---|
| Row order | `returns` sorted by `return_id`. `refunds` sorted by `refund_id`. Helper table and ledger sorted by `(order_id, order_item_id)` and by `return_id`. The sort is done by the generator, never left to a database. |
| Column order | Fixed and equal to the column order of the table in `sql/schema.sql` (and of the helper-table definition in Section 5.1). |
| File format | CSV, UTF-8 **without** BOM, LF line endings, comma delimiter, one header row, minimal quoting, no trailing spaces, no blank lines. |
| Dates | `YYYY-MM-DD` for every date column. No time of day. |
| Money | Held as integer cents inside the program. Written as text with exactly two decimals (for example `12.30`), formatted from the integer, never from a float. |
| Integers | Plain digits, no thousands separators and no leading zeros. |
| Missing values | Written as an empty field. In production files `test_case` is always empty. |
| Text values | Reason and status values are lower-case from the agreed lists. |
| Manifest | `generation_manifest.json`: keys **sorted**, 2-space indent, UTF-8, no BOM, LF, no timestamp and no machine path. It holds the seed, scenario, configuration, library versions, input row counts, output row counts and the SHA-256 of each output file. |
| Hashes | SHA-256 of the file bytes. The manifest does not hash itself. |
| Database load | Rows are inserted in file order. Hashes are compared on the CSV files and on a logical dump of the tables, **not** on the SQLite file, which holds internal metadata. |
| Output files | `returns`, `refunds`, `synthetic_item_quantity` (eligible lines only), the **allocation ledger** (order, line, line allocation, assumed quantity, unit allocations), the **returns ledger** (`return_id`, `return_sequence`, outcome class, planned refund value, unit numbers) and the **refunds ledger** (`refund_id`, planned transaction, attempt number, link to the failed transaction it retries). The ledgers are not loaded into the database. All follow the rules in this table. |
| Run log | Anything that depends on time or on the computer (start time, duration, paths) goes only in a separate log that is not hashed. |

Checks OUT1 to OUT5 (Section 10.8) verify these rules.

### 8.3 Required end date of `dim_date`

`dim_date` must contain every date used by a return or refund (conflict K7).

The required end date for any future star-schema implementation is:

```text
dim_date_end = latest eligible delivery date
               + return_window_days
               + max_refund_lag_days
```

- **Latest eligible delivery date:** The maximum customer delivery date among eligible lines, obtained from the pre-flight report. It is calculated at run time and is not hard-coded.
- **Return window:** The approved maximum period between customer delivery and a return date is 30 days.
- **Maximum refund lag:** The approved maximum period between a return date and any associated refund transaction, including split transactions and retries, is 14 days.
- Every return date must fall within the approved 30-day return window. Every refund date must fall within the approved 14-day refund lag. Therefore, the formula above provides a conservative upper bound for the required date dimension.

**P10 implementation status:** The existing date dimension has not been extended during P10. Synthetic return and refund dates may extend beyond the original Olist date range. The date-dimension migration is deferred under Decision D5, and the star-schema migration is deferred under Decision D9. The existing date dimension covers the original Olist dates; it is not assumed to cover all future synthetic dates.

### 8.4 Fixed-count allocation of return reasons

**[APPROVED]** The reasons of the first returns are allocated by **fixed counts**, in the same spirit as the fixed-count selection of lines. Each procedure step below is deterministic given the seed. Repeated returns use the same procedure and configured weights, calculated as a separate cohort after the number of repeated returns is known (Section 8.1, step 11).

1. **Inputs.** The configured reason weights, used exactly as configured and never changed here, and `F`, the total number of first returns (`F = K`).
2. **Expected counts.** `expected(j) = F × weight(j) / SUM of all weights`. The weights need not add up to 1, because they are divided by their sum.
3. **Integer counts, largest remainder.** `count(j) = floor(expected(j))`. The `F − SUM of count(j)` missing returns go, one each, to the reasons with the largest fractional remainder.
4. **Ties.** Equal remainders are resolved by a stable, documented reason order: the order of the list in Section 4.4 (`defective_product`, `damaged_in_transit`, `wrong_item_received`, `not_as_described`, `changed_mind`, `late_delivery`, `other`).
5. **Exact sum.** The final counts add up to `F` exactly.
6. **Assignment.** A list holding each reason `count(j)` times is shuffled with the seeded return-attribute random stream, and the reasons are given in order to the first returns sorted by `(order_id, order_item_id)`.
7. **Validation.** The generated reason counts are compared with these deterministic expected counts (checks RS1 to RS3, Section 10.8). They must match **exactly**.

The reason weights have been approved as illustrative synthetic simulation parameters (Decision D4 and Section 16). They are configured in config/p10_config.json and are not measured Olist customer behaviour. The generator validates the weights before allocation. Each weight must be finite and non-negative, and their sum must be greater than zero (check P4).

Repeated-return reason allocation [APPROVED, D4]:apply the same configured weights, largest-remainder calculation and stable tie order to the repeated-return cohort separately. This preserves the first-return reason counts and avoids treating repeated returns as additional first returns.

**Disclosure.** The reason weights are **illustrative synthetic simulation parameters**. They are not Olist data and do not describe how real customers behave.

### 8.5 Fixed-count allocation of outcome classes

**[APPROVED]** Allocate outcome classes separately for first returns and repeated returns. Use the approved shares: rejected 20%, not_yet_decided 10% and accepted 70%. Apply fixed-count/largest-remainder allocation separately to each cohort. These are illustrative synthetic simulation parameters, not measured customer behaviour.

1. For the relevant cohort, let `F` be its number of return records.
2. Calculate each expected count as `F × configured_share / sum_of_shares`.
3. Take the floor of each expected count. Distribute the remaining records one at a time to the largest fractional remainders. Resolve ties in this fixed order: `rejected`, `not_yet_decided`, `accepted`.
4. The final counts must sum to `F` exactly. Shuffle the resulting class list with the seeded return-attribute random stream and assign it to the cohort's returns in stable order.
5. Validate the exact counts separately for first returns and repeated returns. A zero-sized cohort has zero of every class.

The approved shares are synthetic simulation parameters, not measured customer behaviour. The generator validates the shares and uses them for deterministic fixed-count allocation.

---

## 9. Refund calculation rules

### 9.1 Transaction statuses, caps and the retry rule

**Terms [PROPOSED].**
- **Refundable amount of a return** = its refund base, the sum of the unit allocations of its units, in integer cents (rule R2). The **planned refund value** (rule R3) never exceeds it.
- **Cap of an item line** = `line_alloc(i)` (Section 6.1), shared by **all** returns of that line.
- **Committed amount** = the sum of transactions whose status is `pending` or `processed`. A `pending` transaction **reserves** its amount: it uses up headroom even though it has not been paid yet.
- **Final refunded amount** = the sum of `processed` transactions only. This is the amount reported as "refunded" in KPIs. Pending amounts are reported separately as "pending refunds".
- A `failed` transaction counts in neither amount. It **does not reserve** headroom after it has failed.
- **Unrefunded amount** = the amount of a planned transaction whose attempts have all failed (a failed transaction with no retry, or a failed retry).

| Refund status | Reserves headroom (committed) | Counts in final refunded amount | Meaning |
|---|---|---|---|
| `pending` | **Yes** | No | Approved but not yet paid. Amount reserved. |
| `processed` | Yes | **Yes** | Paid. |
| `failed` | **No** | **No** | The attempt failed. The amount is released. |

**Limits that must hold for every return, and for the committed amounts of every item line:**

```
final refunded amount  ≤  committed amount  ≤  planned refund value  ≤  refund base (refundable amount)
```

The processed amount plus the pending amount of a return never exceeds its refundable amount.

**The retry rule (finite and deterministic).**

| Rule | Definition |
|---|---|
| RR1 | A planned transaction has an initial attempt. If it fails, it may receive **at most one retry**. |
| RR2 | The retry amount equals the failed transaction's amount **exactly**. |
| RR3 | A retry may itself fail. A **failed retry cannot be retried again**. Its amount stays unrefunded. |
| RR4 | A retry is dated **after** the failed transaction (at least 1 day later) and no later than `return_date + max_refund_lag_days`. If no valid day remains, **no retry is created** and the amount stays unrefunded. |
| RR5 | A retry is created only after its predecessor has reached a final `failed` status. It is never created while the predecessor is `pending` or after it is `processed`. The failed row has released its amount, so the retry does not add a second committed amount for the same planned transaction. |
| RR6 | Whether a final failed initial attempt is retried is decided by `retry_share` (approved value: 0.90, D12), but only if a valid retry date remains within the maximum lag. A retry fails according to the configured `failed_transaction_share`. A pending or processed attempt is never retried. |
Every planned transaction therefore has **at most two rows**: an initial attempt and at most one retry. There is no unlimited retry and no unspecified retry behaviour. The link between a retry and the failed row it follows is kept in the refunds ledger (Section 8.2), not in the database.

**Generator procedure for caps.** Before creating any transaction, the generator computes the **headroom** = planned refund value − committed amount, where the committed amount counts pending and processed rows only. It creates the transaction only if its amount is at most the headroom. A retry that repeats the failed amount always fits, because the failed amount has been released.

The plain sum of **all** rows of a return, including failed rows and their retries, can exceed the cap. That is expected. The checks use only non-failed rows (AM2, AM3, RT7).

### 9.2 Rules

| Rule | Definition |
|---|---|
| R1 | Only returns with status `approved`, `received` or `refunded` can have refunds. `requested` and `rejected` returns have none. |
| R2 | Refund base for a return = the **sum of the unit allocations** of the units it takes (Section 6.1, steps 8 to 11), in integer cents. No division happens at this step. |
| R3 | **Planned refund value** of an `accepted` return. **Full refund:** the refund base. **Partial refund:** `floor(refund base × pct / 100)` cents, with `pct` an integer drawn with the seed (for example between 20 and 95). The share of partial refunds is a config parameter. The planned value is at least 1 cent because every unit carries at least 1 cent (Section 6.1). |
| R4 | **Multiple transactions:** the planned value may be split into 2 (rarely 3) planned transactions, each at least 1 cent. The last takes the remainder so the total is exact. |
| R5 | Every transaction amount is greater than 0 and has at most 2 decimals. (The schema allows 0, see conflict K11 in Section 12.) |
| R6 | Dates: **every** transaction of a return, including splits and retries, is dated from the return date to `return_date + max_refund_lag_days`. Later planned transactions are on or after the previous one. This bound fixes the end date of `dim_date` (Section 8.3). |
| R7 | **Caps:** committed amounts of a return ≤ its planned refund value ≤ its refund base, and committed amounts across **all returns of an item line** ≤ `line_alloc(i)` (Section 9.1 and rule RQ7). |
| R8 | **Failures and retries:** 3% of refund attempts are configured as failed (`failed_transaction_share`, approved under D12). The retry rules RR1 to RR6 apply. |
| R9 | **Pending:** a `pending` transaction is allowed only for returns whose final status is `approved` or `received`. |
| R10 | A return is `refunded` **only if** its processed amount equals its planned refund value, it has no `pending` transaction, and it has no unrefunded amount. See Section 9.3. |
| R11 | Refund identifiers are assigned in the order the transactions are created, so a retry always has a higher number than the failed row it follows. |

A partial refund on a full-quantity return is a **partial refund**, not a partial return. A partial return is a returned quantity below the assumed ordered quantity (SRS definition). The two terms must not be mixed in the report.

**KPI wording.** "Refunded amount" in a KPI means processed amounts only. Pending refunds are a separate measure. Failed amounts, and unrefunded amounts, are never added to either.

### 9.3 Finalising refunds before the return status

**[APPROVED]** The final `return_status` is **derived after** all refund transactions of the return, including retries, are finalised (Section 8.1, steps 12 and 13). It is never assigned first and then adjusted to fit.

Each return has an **outcome class** (drawn in Section 8.1, steps 10 or 11) and a **refund state** (known after Section 8.1, step 12). The outcome class is also what decides whether the return consumes units (Section 5.3), so a later change of status cannot change consumption. The generator keeps the outcome class and the planned refund value of every return in the **returns ledger**, which is written next to the outputs, hashed in the manifest and **not** loaded into the database. The checks use it.

| Outcome class | Refund state after Section 8.1, step 12 | Final `return_status` |
|---|---|---|
| `rejected` | No refunds | `rejected` |
| `not_yet_decided` | No refunds | `requested` |
| `accepted` | Processed amount = planned value, no `pending`, no unrefunded amount | **`refunded`** |
| `accepted` | Anything else (some value pending, an unrefunded amount after a failed retry or a failed attempt without retry, or not yet started) | `approved` or `received`, drawn with a configurable `received_share` (approved value: 0.50, D12) |

Consequences:
- `refunded` is the only status that means the planned refund value has been fully processed.
- An `accepted` return that is fully processed can never be left as `approved` or `received`.
- `requested` and `rejected` returns never have refunds (rule R1).
- If a retry fails, that amount remains unrefunded and the return cannot be `refunded`.

---

## 10. Validation checks

Run after generation. A check marked **HARD** stops the script if it fails. Results are saved to a CSV and a short summary, with the expected and actual values.

The generator and independent validator have been executed. All three scenarios passed the implemented validation checks. This section records the validation rules and expected checks. Refer to data/synthetic/validation_report.json and the scenario manifests for recorded results. Checks relating to deferred database and star-schema work remain outside P10.
### 10.1 Pre-flight (before generation)

| ID | Check |
|---|---|
| C0 | Count `(order_id, product_id)` combinations that repeat across item lines (Section 5). Already run: 7,088. Report only. |
| C0b | Count the distinct orders and the lines inside those combinations (Section 5). Pending. Report only. |
| P1 | Order-level and item-line-level reconciliation, in the format below. Every reconciliation identity is HARD. |
| P2 | Order-to-line reconciliation: for every order that was allocated, the line allocations add up to the order paid amount `P(o)` **exactly, in integer cents** (no tolerance). HARD. |
| P3 | Parameter feasibility: `0 < rate < 1`, `1 ≤ K ≤ N`, `w_min > 0`, `w_min ≤ w_max`, shares between 0 and 1. HARD. |
| P4 | Reason weights are present and valid: every weight is finite and non-negative, and their sum is greater than zero. The approved weights are loaded from `config/p10_config.json` (Decision D4). HARD. |
| MON1 | For orders reaching eligibility priority 5, every `payment_value`, `price` and `freight_value` is present, finite, non-negative and exactly representable in cents; `P(o) > 0` and `W(o) > 0`. Invalid or negative monetary input excludes the entire order under priority 5. HARD. |

**Allocation-sequence and allocation checks (run after step 8 of Section 8.1).**

| ID | Check |
|---|---|
| AL1 | **Correct sequence:** every line that has unit allocations is in `synthetic_item_quantity`, and its number of units equals `assumed_ordered_quantity`. No unit allocation exists for a line without a helper row. HARD. |
| AL2 | The sum of the allocations of the **eligible** lines of an order is at most `P(o)`. HARD. |
| AL3 | Line-to-unit reconciliation: for every eligible line, the unit allocations add up to `line_alloc(i)` **exactly, in integer cents**. HARD. |
| AL4 | No unit allocation is above its line allocation, and every unit allocation is at least 1 cent. HARD. |
| AL5 | The rounding is deterministic: the extra cents of a line go to the lowest unit numbers, and the extra cents of an order go by largest remainder with ties to the smaller `order_item_id`. HARD. |

**Reconciliation format (check P1).** Orders and item lines are reconciled **separately**, each in two tables that must not be mixed.

*Table 1: order-level primary reasons, mutually exclusive.* Every considered order is assigned to **exactly one** row: the first reason that applies, in the fixed priority order below. The **considered orders** are all orders in the data (99,441). The rows plus the eligible orders equal the number of considered orders, and these counts **can be added up**.

| Priority | Primary order-level reason |
|---|---|
| 1 | Status is not `delivered` |
| 2 | Delivered, but no customer delivery date |
| 3 | No item lines |
| 4 | No payment rows |
| 5 | Payment allocation not possible: a payment/item monetary value is missing, invalid, non-finite, negative or not exactly representable in cents; or order paid amount `P(o) ≤ 0`; or total line weight `W(o) ≤ 0` |
| 6 | Flagged date anomaly (one of the 189) |
| 7 | **`no_eligible_item_lines`**: the order passed priorities 1 to 6, but every one of its item lines is excluded by the item-line rules |
| | **Eligible orders** (passed 1 to 6, and have at least one eligible item line) |
| | **Considered orders** (must equal the sum of all rows above) |

**Priority 7 is evaluated last.** First the rules of priorities 1 to 6 are applied in order. Only for the orders that pass them are the item lines evaluated. If no line remains eligible, the primary reason is `no_eligible_item_lines`. If at least one eligible line remains, the order is eligible. An order whose lines are all excluded is therefore **never** counted as eligible.

*Table 2: overlapping order-level conditions (diagnostic only).* Each condition is counted **independently**, over all orders. An order with two conditions appears in both rows. **These counts must never be added together** or added to the primary totals. They show how often each condition occurs.

*Table 3: item-line-level primary reasons, mutually exclusive.* The **considered item lines** are exactly all item lines of orders that passed priorities 1 to 6 and therefore received a valid line allocation. Every such line has valid price and freight inputs. Every considered line belongs to **exactly one** row:

| Primary line-level reason |
|---|
| Line allocation below 3 cents |
| **Eligible item lines** |
| **Considered item lines** (must equal the sum of the rows above) |

*Table 4: overlapping item-line conditions (diagnostic only).* Counted independently and never added to Table 3.

**Reconciliation identities (all HARD).**
1. Order level: `eligible orders + SUM of Table 1 reasons = considered orders`.
2. Item-line level: `eligible lines + lines below 3 cents = considered lines`; considered lines are exactly all item lines of orders passing priorities 1 to 6.
3. **Exact order/line membership:** every eligible line belongs to an order passing priorities 1 to 6; every eligible order has at least one eligible line; and no order excluded by priorities 1 to 6 has an eligible line in the considered-line set.
4. Every `no_eligible_item_lines` order has zero eligible lines, and all of its item lines are in the "below 3 cents" row.
5. The helper table contains exactly the eligible item lines, once each; its row count equals `N`. No below-3-cent line, no line of an order excluded by priorities 1 to 6, and no line of a `no_eligible_item_lines` order appears in it.
6. `N` = the number of eligible lines = `SUM over eligible orders of their eligible lines`. This `N` is used in Sections 5.2 and 7.3.

### 10.2 Foreign keys and links

| ID | Check |
|---|---|
| FK1 | Every return links to an existing order item through `(order_id, order_item_id)`. HARD. |
| FK2 | Every refund links to an existing return. HARD. |
| FK3 | Every returned order has `order_status = 'delivered'`. HARD. |
| FK4 | No return belongs to a canceled, unavailable or other non-delivered order. HARD. |
| FK5 | Star-schema foreign-key and trigger checks are deferred to the future star-schema migration (Decision D9). NOT EXECUTED IN P10. |
| FK6 | Every return belongs to an **eligible item line** (one with a helper row). HARD. |

### 10.3 Dates

| ID | Check |
|---|---|
| DT1 | `return_date` is after the customer delivery date and not later than delivery + `return_window_days`. HARD. |
| DT2 | `refund_date` is not before its return date, and not later than return date + `max_refund_lag_days`. HARD. |
| DT3 | Dates use one format (`YYYY-MM-DD`) and parse without error. HARD. |
| DT4 | Every return and refund date must exist in `dim_date` after the future date-dimension extension. NOT EXECUTED IN P10; the date-dimension migration is deferred (Decision D5). |
| DT5 | Returns of one line are dated in sequence: each is at least 1 day after the previous one and no later than delivery + `return_window_days` (rule RQ4). HARD. |
| DT6 | A retry is dated **after** the failed transaction it follows (at least 1 day later) and not later than return date + `max_refund_lag_days` (rule RR4). HARD. |
| DT7 | The future `dim_date` must end on or after `latest eligible delivery date + return_window_days + max_refund_lag_days` (Section 8.3). NOT EXECUTED IN P10; deferred under Decision D5. |

### 10.4 Quantities, consumption and the helper table

| ID | Check |
|---|---|
| Q1 | `returned_quantity` is a positive integer (also enforced by the schema). HARD. |
| Q2 | For each item line, the cumulative `returned_quantity` of **non-rejected** returns ≤ the assumed ordered quantity. HARD. |
| Q3 | Partial returns (returned < assumed ordered) and repeated returns are counted and listed. Report only. |
| Q4 | Rejected returns have no refunds, and a second return of a line with `Q` = 1 exists only after a `rejected` first return (RQ1, RQ6). HARD. |
| Q5 | No line has more than `max_returns_per_line` return records (RQ5). Every return record counts, including rejected ones. HARD. |
| Q6 | **Quantity consumption:** a `rejected` return holds no unit and consumes 0. For every other status, the units held equal `returned_quantity`. The consumed quantity of a line equals the sum of `returned_quantity` over its non-rejected returns. HARD. |
| H1 | **Helper-table row count and uniqueness:** the number of helper rows equals `N`, the eligible-line count. Each eligible line appears exactly once. HARD. |
| H2 | `assumed_ordered_quantity` is 1, 2 or 3. The numbers of lines with 2 and with 3 equal `n_multi − n_3` and `n_3` exactly (Section 5.2). HARD. |
| H3 | Every helper row has `quantity_basis = 'assumed_synthetic'` and `data_source = 'synthetic'`. HARD. |
| H4 | **No excluded line is in the helper table:** no line below 3 cents, no line of a non-eligible order, and no line of a `no_eligible_item_lines` order. Every helper row links to `order_items`. HARD. |
| UA1 | For every line, the unit allocations add up to the line allocation exactly, in cents. HARD. |
| UA2 | For every non-rejected return, the refund base equals the sum of the unit allocations of its units. HARD. |
| UA3 | No unit belongs to more than one non-rejected return, and no rejected return holds a unit. HARD. |

### 10.5 Refund amounts and retries

| ID | Check |
|---|---|
| AM1 | Every refund amount is above 0 and has at most 2 decimals. HARD. |
| AM2 | Per return, the committed amount (pending + processed) ≤ the planned refund value ≤ the refund base. HARD. |
| AM3 | Per item line, the committed amount across **all** its returns ≤ the allocated line amount. HARD. |
| AM4 | Returns with status `requested` or `rejected` have no refunds. HARD. |
| AM5 | Every `refunded` return has processed amount = planned refund value (from the returns ledger), no `pending` transaction and no unrefunded amount (rule R10). HARD. |
| AM6 | Final refunded amount (processed only) ≤ committed amount, for every return and line. Failed and unrefunded amounts appear in neither. HARD. |
| AM7 | `pending` transactions occur only on returns with status `approved` or `received` (rule R9). HARD. |
| AM8 | **Status derivation:** every return's status equals the status derived from its outcome class and refund state (Section 9.3). In particular, no fully processed `accepted` return is `approved` or `received`. HARD. |
| RT1 | **At most one retry per failed transaction.** No failed transaction has two retries. HARD. |
| RT2 | **The retry amount equals the failed transaction's amount exactly.** HARD. |
| RT3 | **No retry after a failed retry.** No chain has more than two rows. A failed retry has no successor. HARD. |
| RT4 | A retry is created only after its predecessor is `failed`, never after a `pending` or `processed` row. HARD. |
| RT5 | **No duplicate committed amount:** for every planned transaction, at most one row is non-failed. HARD. |
| RT6 | A retry exists only when a valid date remained (rule RR4 of Section 9.1). A failed transaction with no valid date has no retry. HARD. |
| RT7 | The processed amount plus the pending amount of a return never exceeds the refundable amount (refund base), at any point in date order. HARD. |

### 10.6 Duplicates

| ID | Check |
|---|---|
| U1 | `return_id` and `refund_id` are unique. HARD. |
| U2 | No two returns for the same item line have identical date, quantity and reason. |
| U3 | Repeated returns of one item line are listed and are legitimate only if they pass Q2. |

### 10.7 Synthetic labels

| ID | Check |
|---|---|
| L1 | `data_source = 'synthetic'` on every row. HARD. |
| L2 | Every identifier starts with `SYN-RET-` or `SYN-REF-`. HARD. |
| L3 | `return_reason`, `return_status` and `refund_status` are in the agreed lists. HARD. |
| L5 | The manifest names the seed, the scenario, the configured rate, `N`, `K` and the config hash. HARD. |
| L6 | **`test_case` is empty (NULL) on every production row of `returns` and `refunds`.** HARD. |

### 10.8 Calibration, first returns, reasons and reproducibility

| ID | Check |
|---|---|
| S1 | Calibration: the number of lines with a first return equals `K` exactly, and `|realised line return rate − configured rate| ≤ 1 / N`. HARD. |
| KF1 | **Exactly `K` first returns in each scenario:** the number of returns with sequence number 1 equals `K`, and they sit on `K` **distinct** eligible lines. HARD. |
| KF2 | Each selected line has exactly one first return, and no unselected line has a return. HARD. |
| KF3 | **Repeated returns are excluded from `K`:** returns with sequence number above 1 sit only on selected lines. The total number of return records equals `K` plus the number of repeated returns. HARD. |
| RS1 | Expected reason counts are recomputed from the approved configured weights and `F` using the largest-remainder method and documented tie order (Section 8.4). HARD. |
| RS2 | **Reason counts equal the expected counts exactly,** for every reason, among the first returns. HARD. |
| RS3 | The reason counts add up to the number of first returns exactly. HARD. |
| S3 | Running the generator twice with the same seed and data gives files with the same SHA-256, including the ledgers and the manifest. HARD. |
| S4 | Running with several seeds shows how much the main KPIs vary. |
| S5 | Scenarios are nested: the `low` selection is contained in the `base` selection, which is contained in the `high` selection (Section 7.3). |

### 10.9 Output format checks

| ID | Check |
|---|---|
| OUT1 | Rows are sorted as in Section 8.2, and columns are in the fixed order. HARD. |
| OUT2 | Every date matches `YYYY-MM-DD`. Every amount matches `^[0-9]+\.[0-9]{2}$`. HARD. |
| OUT3 | Files are UTF-8 without BOM, with LF line endings and no blank lines. HARD. |
| OUT4 | The manifest has sorted keys and contains no timestamp or path. HARD. |
| OUT5 | Money in the database, converted back to cents, equals the money in the CSV file. DEFERRED: database insertion is disabled in P10 (`insert_into_database: false`). |

### 10.10 Migration checks

The migration-specific tests M1 to M11 are defined in Section 12.1. The migration has not been started.

**Important:** these checks prove that the synthetic data obey the rules. They do **not** prove that the data are realistic.

---
**Validation scope:** The independent validator checks the implemented P10 rules against the generated CSV outputs and source data. Checks marked as deferred, not executed, report-only or migration-specific are not included in the P10 pass result. A successful scenario validation must not be interpreted as proof that every check listed in this methodology has been executed.

## 11. Production records and constructed test records

**P10 implementation status:** Synthetic production records have been generated and independently validated. The separate constructed-fixture tests described in Sections 11.2–11.4 have not yet been executed. Their completion is not included in the P10 validation result.

The SRS requires four test cases (FR-27): unmatched returns, partial returns, repeated returns, and missing or invalid values. Two kinds of record must be kept apart.

### 11.1 Two classes of record

| | **Production records** | **Constructed test records** |
|---|---|---|
| How they arise | Naturally, from the generation rules (Sections 5 to 9) | Deliberately built by hand or by a separate, deterministic test step |
Generated scenario CSV files under `data/synthetic/` during P10. The relational `returns` and `refunds` tables remain empty because database insertion is disabled.
| `test_case` column | **Always empty (NULL).** Check L6 is HARD. | Filled with a label such as `unmatched_return`, `duplicate_return_id`, `missing_value`, `invalid_value`, `partial_return`, `repeated_return` |
| Identifiers | `SYN-RET-…`, `SYN-REF-…` | `SYN-TST-…`, so they can never collide with production IDs |
| Purpose | The data that the analysis, KPIs and dashboard use | Proving that the validators and constraints work |

### 11.2 Where each SRS test case is tested

| Test case | Production rows? | How it is tested |
|---|---|---|
| Return without a matching order (unmatched) | **No.** The foreign key rejects it. | Constructed fixture. The validator must flag it, and an insert into the in-memory database must be rejected. |
| Duplicate `return_id` | **No.** The primary key rejects it. | Constructed fixture, same two proofs. |
| Missing or invalid values | **No.** NOT NULL and CHECK reject them. | Constructed fixture, same two proofs. |
| Partial return (valid) | **Yes**, arising naturally under Option B. They are **not** labelled. | (1) A detection query on the production data lists the rows that match the rule "returned quantity < assumed ordered quantity". (2) A constructed fixture checks that the validator treats a valid partial return as valid and an over-return as invalid. |
| Repeated return (valid) | **Yes**, arising naturally. They are **not** labelled. | (1) A detection query lists lines with more than one return record where non-rejected quantity ≤ assumed quantity. (2) A constructed fixture checks a valid second return and an invalid one (over the remaining quantity). |

### 11.3 How valid scenarios are tested without marking production rows

1. **Detection on production data.** A query finds the natural examples by rule. The test report records the expected result ("at least one") and the actual count, with a few example `return_id` values. The production rows keep `test_case` empty.
2. **Constructed fixtures.** A handful of small, hand-built scenarios, with `SYN-TST-` identifiers and labelled `test_case`, are loaded into a temporary in-memory database. The validators run against it. Each fixture has an expected and an actual result, as FR-27 asks.
3. **Coverage guard.** If the production data contains **no** natural partial or repeated return under the chosen configuration, the test report says so. The fix is to change the configuration (for example `multi_quantity_share` or `repeat_return_share`) and re-run. **No production row is ever labelled or added to fill the gap.**

### 11.4 Invalid fixtures

For the unmatched, duplicate and invalid cases, the fixture file is read by the Python validators, which must flag each row (FR-10, FR-12). The same rows are then inserted into the in-memory database, where the foreign key, primary key, NOT NULL or CHECK rule must reject them. Both results are recorded. Flagged rows are written to a rejected-records report. None of them is loaded into the production database.

The `test_case` column stays in `returns` and `refunds` because the schema defines it. In the production database it is empty.

---

## 12. Conflicts with the existing schemas and documents

| ID | Conflict | Effect | Suggested handling |
|---|---|---|---|
| K1 | Unmatched returns, duplicate return IDs and missing or invalid values cannot be inserted in `returns` because of the foreign key, primary key, NOT NULL and CHECK rules. | The SRS test cases cannot be loaded into the production tables. | Use the constructed-fixture process in Section 11 (separate test database, never the production tables). No schema change. |
| K2 | There is no quantity column, but the SRS (Order Items entity, V-02, the product-unit return rate) uses ordered and sold quantity. | Quantity must be assumed. | Decision D1. Label every quantity as assumed. |
| K3 | The schema does not enforce cumulative returned quantity or cumulative refund limits, return-after-delivery, the return window, or refund-after-return. | A bug in the generator would not be caught by the database. | Enforce in the generator and the checks in Section 10. Optional later: triggers **[DECISION D8]**. |
| K4 | `return_reason`, `return_status` and `refund_status` are free text with no allowed list. | Misspelt or new values would load silently. | Check L3. Optional later: CHECK constraints or lookup tables. |
| K5 | The star schema has `dim_return_reason` but no table or column for return status or refund status. | KPIs by status (for example approved versus rejected returns) cannot be built from the star schema. | Decision D9: add status columns or a status dimension in a **new migration script** (Section 12.1), not by editing the P7 files. |
| K6 | `fact_returns` and `fact_refunds` have no `order_item_id`. The item line is lost. | Two lines of the same product in one order (or one product on several lines) cannot be told apart in the star schema. Cumulative checks cannot be repeated there. | Same migration as K5 (Section 12.1), or run line-level checks only on the relational tables and state this. |
| K7 | Return and refund dates can fall after the last Olist date (the last purchase is 2018-10-17, F10). `dim_date` must contain every date used. | A fact row with a date missing from `dim_date` breaks the foreign key. | Check DT4. Extend `dim_date` to the required end date in Section 8.3 before loading. |
| K8 | `return_date` and `refund_date` are TEXT with no format check. Olist timestamps are datetimes. | Mixed formats would break date arithmetic. | Use `YYYY-MM-DD` for all synthetic dates (check DT3). |
| K9 | `refund_amount` is REAL. | Floating-point rounding can break exact totals. | Calculate everything in integer cents (Section 6). Store the amount with 2 decimals and compare after converting back to cents. Use `NUMBER(12,2)` in the Oracle scripts. |
| K10 | The SRS defines a partial return as returned quantity below ordered quantity. With Option A (one unit per line) this cannot happen. | The partial-return test case could not be met. | Choose Option B, or change the SRS test-case wording. |
| K11 | The schema allows `refund_amount = 0`. | A zero refund has no meaning in this model. | Rule R5 (amount above 0) in the generator and check AM1. |
| K12 | The star schema has no `data_source` column. | Synthetic labelling relies on the whole star schema being synthetic for returns and refunds. | State this in the report. All returns and refunds are synthetic. |
| K14 | The schema has no way to express that pending refunds reserve headroom or that failed refunds release it. | The reservation rule (Section 9.1) lives only in the generator and the checks AM2, AM3, AM6 and RT1 to RT7. | Enforce in the generator and checks. Optional later: triggers (decision D8). |
| K13 | P5 rule V-03 says "return date not before the order date". | Not a conflict: the new rule (after delivery, within the window) is stricter and also satisfies V-03. | None. 

 ### 12.1 Future star-schema migration (deferred)
 **P10 status:** No star-schema migration has been written or executed. This work is deferred under Decision D9. The date-dimension extension is separately deferred under Decision D5. The proposals below are future design considerations, not completed P10 work.

Conflicts K5, K6 and K12 need changes to the star schema. **[PROPOSED]** They are made by a **new** migration script. **`sql/schema.sql` and `sql/star_schema.sql` (P7) are not edited.** Only new files are added.

| Item | Proposal |
|---|---|
| New script | `sql/migrations/P10_002_star_schema_status_and_item_line.sql`. The helper-table script `P10_001_synthetic_item_quantity.sql` (Section 5.1) is separate. |
| New test script | `src/test_migration_p10.py` (tests M1 to M11 below). |
| Candidate changes | `fact_returns`: add `order_item_id` and a return-status column or a `dim_return_status` key. `fact_refunds`: add `order_item_id` and a refund-status column or a `dim_refund_status` key. Optionally `fact_returns.assumed_ordered_quantity`. Extend the dimension-consistency triggers so that `order_item_id` must also match the originating return. |
| Status in star | Return and refund statuses as small dimensions or as plain text columns. Not decided. |

**Required first step: inspect the actual database.** I have read `sql/star_schema.sql`, but the database file `data/product_returns.db` may differ from the script (for example if it was altered or already holds rows). **No migration statement will be written until you run these on the real database and send me the output:**

```sql
SELECT type, name, sql FROM sqlite_master
WHERE name LIKE 'fact_%' OR name LIKE 'dim_%' OR name LIKE 'trg_%' OR name LIKE 'idx_fact_%';

PRAGMA table_info(fact_returns);
PRAGMA table_info(fact_refunds);
PRAGMA foreign_key_list(fact_returns);
PRAGMA foreign_key_list(fact_refunds);
PRAGMA index_list(fact_returns);
PRAGMA index_list(fact_refunds);

SELECT 'fact_returns' AS tbl, COUNT(*) FROM fact_returns
UNION ALL SELECT 'fact_refunds', COUNT(*) FROM fact_refunds
UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
UNION ALL SELECT 'dim_return_reason', COUNT(*) FROM dim_return_reason;
```

**[UNVERIFIED]** I do not know whether the fact tables hold rows. The method depends on it:

| Situation | Method |
|---|---|
| Fact tables are empty | Drop and recreate the two fact tables, their indexes and their triggers in one transaction. |
| Fact tables hold rows | Create new tables, copy the rows (the new columns are filled by a join to `returns`), drop the old tables, rename the new ones, and recreate the indexes and triggers. In SQLite, `ALTER TABLE … ADD COLUMN` cannot add a NOT NULL column without a default or a new foreign key reliably. |

**Safety rules:** the migration runs first on a **copy** of the database, inside a single transaction, and the original is backed up before it is run on the real file. Foreign-key enforcement is switched on again afterwards.

**Migration-specific validation tests (`src/test_migration_p10.py`):**

| ID | Test |
|---|---|
| M1 | The original P7 files `sql/schema.sql` and `sql/star_schema.sql` have the same SHA-256 hash as before the migration. |
| M2 | The expected new columns exist, with the expected types, in `PRAGMA table_info`. |
| M3 | Every index and trigger that existed before exists afterwards, or is replaced by a named equivalent. |
| M4 | The existing P7 tests (`test_star_schema.py`, `test_star_schema_constraints.py`) still pass on the migrated copy, or fail only where a documented change applies. |
| M5 | Row counts and key values of the old data are the same before and after. |
| M6 | New rules work: a fact row without a status is rejected, an invalid status is rejected, and a refund whose `order_item_id` differs from its return is rejected on insert and on update. |
| M7 | `PRAGMA foreign_key_check` returns no rows. |
| M8 | `PRAGMA integrity_check` returns `ok`. |
| M9 | Running the migration a second time makes no change and gives no error (or stops with a clear "already applied" message). |
| M10 | After loading, the number of returns and refunds and the total refund amount in the star schema equal those in the relational tables (processed and committed amounts reconciled separately). |
| M11 | The migration was run on a copy first, and the original database file was not modified. |

---



## 13. Decisions and parameters

The decision register below records the choices approved for P10 on 14 December 2026. The approved simulation assumptions are illustrative and are not measured Olist customer behaviour. Section 16 provides the approval record. The configuration file `config/p10_config.json` is the executable source of the simulation parameters.

### 13.1 Decision register

| ID | Decision | Status | Approved decision / implementation |
|---|---|---|---|
| D1 | Quantity assumptions | **Approved** | Option B: 5% of item lines receive an assumed quantity greater than one; 25% of those multi-quantity lines receive quantity 3; maximum 3 return records per line. All quantities are synthetic assumptions. |
| D2 | Return-rate scenarios | **Approved** | 3%, 6% and 10% first-return item-line rates. Scenarios are nested, so lower-rate selections are included in higher-rate selections. |
| D3 | Rate variation | **Approved** | Random product propensity using a gamma distribution with shape 2.0, scale 0.2 and maximum weight 5.0. |
| D4 | Return reasons, outcomes and allocation | **Approved** | Use the reason categories and illustrative weights in Section 16, the outcome shares in Section 16, and fixed-count allocation. These weights are simulation assumptions, not empirical Olist statistics. |
| D5 | Return and refund dates beyond the Olist date range | **Approved** | Synthetic return and refund dates may extend beyond the last Olist date. Any future date-dimension extension belongs to a separate star-schema implementation. |
| D6 | Date-anomaly eligibility | **Approved** | Exclude orders flagged by the date-anomaly checks from synthetic return eligibility. |
| D7 | Freight allocation | **Approved** | Include freight value in the item-line allocation weight when allocating order-level payment amounts. |
| D8 | Database triggers | **Deferred** | No additional database triggers are implemented in P10. Business-rule validation is performed by the Python generator and independent validator. |
| D9 | Star-schema migration | **Deferred** | No star-schema migration is performed in P10. It will be considered as a separate later stage; the existing relational database is not modified by synthetic generation. |
| D10 | Generated CSV files in GitHub | **Decided** | Keep generated scenario CSVs and other generated synthetic data files local and excluded from Git. Track the generator, configuration, methodology and an appropriate compact validation summary instead. |
| D11 | Testing and validation | **Approved** | Run the generator's validation checks and the independent validator for all three scenarios. Confirm that the database remains unchanged and that generated outputs pass validation. |
| D12 | Refund-status and retry rules | **Approved** | Use the configured refund outcomes, a 3% failed-transaction share, a 90% retry share after failure, and a maximum of two attempts per transaction (one retry). Use the approved received share of 50%. |

### 13.2 Approved parameter register

| Parameter | Approved value | Status |
|---|---|---|
| `random_seed` | 42 | **Approved** |
| First-return line-rate scenarios | 3%, 6%, 10% | **Approved** |
| `nested_scenarios` | `true` | **Approved** |
| `return_window_days` | 30 days | **Approved** |
| `maximum_refund_lag_days` | 14 days | **Approved** |
| `minimum_allocated_line_payment_cents` | 3 cents | **Approved** |
| `exclude_date_anomalies` | `true` | **Approved** |
| `require_delivery_date` | `true` | **Approved** |
| `multi_quantity_share` | 0.05 | **Approved (D1)** |
| `quantity_3_share_of_multi` | 0.25 | **Approved (D1)** |
| `max_returns_per_line` | 3 | **Approved (D1)** |
| `partial_return_share` | 0.20 | **Approved** |
| `repeat_return_share` | 0.10 | **Approved** |
| `minimum_days_between_returns` | 1 day | **Approved** |
| Return-lag distribution | 1–3 days: 20%; 4–7 days: 30%; 8–14 days: 30%; 15–30 days: 20% | **Approved** |
| Return reason weights | Defective: 20%; damaged in transit: 15%; wrong item: 15%; not as described: 15%; changed mind: 20%; late delivery: 10%; other: 5% | **Approved (D4)** |
| Return outcome shares | Accepted: 70%; rejected: 20%; not yet decided: 10% | **Approved (D4)** |
| `partial_refund_share` | 0.20 | **Approved** |
| Partial-refund fraction | 0.20–0.95 | **Approved** |
| `failed_transaction_share` | 0.03 | **Approved (D12)** |
| `retry_share_of_failed` | 0.90 | **Approved (D12)** |
| `maximum_attempts_per_transaction` | 2 | **Approved (D12)** |
| `received_share` | 0.50 | **Approved (D12)** |
| Refund transaction split | One: 89%; two: 10%; three: 1% | **Approved** |
| Product propensity distribution | Gamma | **Approved (D3)** |
| Product propensity shape | 2.0 | **Approved (D3)** |
| Product propensity scale | 0.2 | **Approved (D3)** |
| Maximum product propensity weight | 5.0 | **Approved (D3)** |
| Payment allocation weight | Item price plus freight value | **Approved (D7)** |
| Database insertion during generation | `false` | **Approved** |

All approved values are illustrative synthetic simulation assumptions. They must not be interpreted as actual Olist return rates, customer behaviour, or refund performance.

The generator and independent validator completed successfully for the low, base and high scenarios. Generated synthetic records remain separate from the original Olist data and were not inserted into the relational database.


## 14. Limitations

1. The returns and refunds are artificial. They show what the rules produce, not what customers do.
2. **The return rate is a configured simulation parameter, not an Olist statistic.** Return rates, reason shares, refund ratios, failure shares and lags are inputs chosen by the project. Findings about them show only that the pipeline works.
3. The ordered quantity is an assumption (Section 5).
4. The allocated paid amount is an assumption (Section 6.4).
5. Olist has no return policy, seller behaviour on returns, or refund method, so none is modelled.
6. The validation checks prove consistency with the rules, not realism.
7. Real Olist figures (orders, items, payments, categories, states, prices) stay real. A synthetic refund must never be added to a real payment total and described as a real figure.
8. Weighted sampling without replacement does not give selection chances exactly proportional to the product weights, and the effect flattens at higher rates. Differences between products and categories are random artifacts of the seed.
9. The nested scenarios (3%, 6%, 10%) are not independent samples. They share the same keys.
10. "Refunded amount" means processed amounts only. Pending refunds reserve headroom but are not refunded. A pending amount may look like a refund in a raw sum, so reports must keep the measures apart.
11. The C0 result (7,088 repeated-product combinations) is supporting evidence only. Repeated product IDs do not prove that each line is one physical unit, and the quantities 2 and 3 in Option B are an extra assumption on top of it.
12. Allocations are calculated in integer cents. An extra cent inside a line goes to a fixed unit number. This is deterministic and changes no total, but it is an arbitrary convention.
13. The reason weights, outcome-class shares, failure and retry shares and all other generation shares are **illustrative synthetic simulation parameters**. They are not Olist data and do not describe real customer behaviour. The reason weights are still undefined.
14. A failed retry leaves its amount unrefunded. Such amounts are never shown as refunded or as pending.
15. Lines below 3 cents are excluded from return generation, but their payment stays inside the order allocation. The eligible lines of an order can therefore add up to less than the order payment.

### Wording to use in reports and dashboards

> "Olist provides real order, item, product, customer and payment data. It contains no return or refund records. All returns, refunds, return reasons and statuses in this project are synthetic. They were generated with seed [seed], scenario [name] and a configured return rate of [rate]. The rate is a simulation parameter chosen by the project, not an Olist statistic. Ordered quantities and item-level paid amounts are assumptions. Patterns in the synthetic data reflect these assumptions and do not describe real customer behaviour."

Every synthetic table, chart and KPI should carry a short label such as **"Synthetic data"**.

---

## 15. Next step


1. P10 synthetic generation and independent validation are complete. The approved decisions and parameters are recorded in Section 13 and Section 16.
2. Check C0b remains a report-only follow-up if its distinct-order and line counts are required for further analysis.
3. Star-schema migration is deferred. Before implementing it, inspect the existing schema and plan the date-dimension extension and synthetic fact-table integration separately.

Then the configuration file and the generator can be written, and only after that is any synthetic record produced. No file in P1–P9 will be changed.


## 16. Approved simulation parameter decisions — 14 December 2026

The following values are approved for the synthetic simulation. They are
illustrative assumptions, not measured Olist customer behaviour.

| Parameter | Approved value |
|---|---:|
| Random seed | 42 |
| First-return line-rate scenarios | 3%, 6%, 10% (nested) |
| Return window | 30 days |
| Maximum refund lag | 14 days |
| Multi-quantity line share | 5% |
| Quantity-3 share among multi-quantity lines | 25% |
| Maximum return records per line | 3 |
| Partial-return share | 20% |
| Repeated-return attempt share | 10% |
| Partial-refund share | 20% |
| Partial-refund percentage range | 20%–95% |
| Failed refund attempt share | 3% |
| Retry share after final failure | 90% |
| Received share among accepted returns not fully refunded | 50% |

### Reason weights

The following illustrative weights are approved:

| Reason | Weight |
|---|---:|
| defective_product | 20% |
| damaged_in_transit | 15% |
| wrong_item_received | 15% |
| not_as_described | 15% |
| changed_mind | 20% |
| late_delivery | 10% |
| other | 5% |

### Outcome-class shares

- accepted: 70%
- rejected: 20%
- not_yet_decided: 10%

### Refund transaction splitting

- One transaction: 89%
- Two transactions: 10%
- Three transactions: 1%

The return-lag distribution remains the configured distribution in
`config/p10_config.json`: days 1–3 (20%), 4–7 (30%), 8–14 (30%),
and 15–30 (20%).

All these values are synthetic simulation parameters. They must be
recorded in the generation manifest and disclosed in project reports.
