"""
build_eda_report.py - builds the P9 EDA report as a PDF.

Reads the saved EDA results and charts and writes
    docs/09_Exploratory_Data_Analysis_Report.pdf

Every number in the report is read from:
    reports/eda_outputs/*.csv, eda_summary.json, observations.txt
The 13 charts are read from visualizations/*.png. Nothing is estimated.

How to run (from the project root):
    pip install reportlab
    python src/build_eda_report.py

The script only READS the results and charts. It never changes the cleaned
data, the EDA outputs or any earlier project file.
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                CondPageBreak, ListFlowable, ListItem,
                                NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

# ----------------------------------------------------------------------
# 1. Paths and settings
# ----------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_DIR / "reports" / "eda_outputs"
FIG_DIR = PROJECT_DIR / "visualizations"
PDF_PATH = PROJECT_DIR / "docs" / "09_Exploratory_Data_Analysis_Report.pdf"

TITLE = "09 – Exploratory Data Analysis (EDA) Report"
SUBTITLE = "Product Returns and Refund Analysis"
AUTHOR = "Aprajita Mall"
REPORT_DATE = "13 December 2026"
REPO_URL = "https://github.com/aprajitamall/Product-Returns-and-Refund-Analysis"
UNKNOWN = "Unknown (no English name)"

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#52606d")
RULE = colors.HexColor("#c8d0d8")
HEAD_BG = colors.HexColor("#e4eaf0")
ZEBRA = colors.HexColor("#f6f8fa")
BLUE = (42, 111, 176)

# Findings already verified by the project author. They are used ONLY to
# cross-check the numbers calculated from the CSV files (see check_verified).
VERIFIED = {
    "total orders": 99441, "delivered orders": 96478,
    "delivered share %": 97.02, "busiest month": "2017-11",
    "orders in busiest month": 7544, "orders in 2018-09": 16,
    "top category by distinct orders": "bed_bath_table",
    "top category distinct orders": 9417, "top state": "SP",
    "top state unique customers": 40302,
    "customer_unique_id in several states": 39,
    "top payment type": "credit_card", "credit_card share %": 73.92,
    "median item price": 74.99, "median freight": 16.26,
    "item-level strongest Spearman": 0.6308,
    "order-level strongest Spearman": 0.9897,
}


# ----------------------------------------------------------------------
# 2. Read the saved results
# ----------------------------------------------------------------------
def read_csv(name, **kw):
    path = OUT_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Result file not found: {path}")
    return pd.read_csv(path, **kw)


def load_results():
    r = {}
    r["checks"] = read_csv("00_validation_checks.csv")
    r["overview"] = read_csv("01_dataset_overview.csv")
    r["distinct"] = read_csv("02_distinct_counts.csv")
    r["desc"] = read_csv("03_descriptive_statistics.csv")
    r["missing"] = read_csv("04_missing_values.csv")
    r["mdates"] = read_csv("04b_missing_dates_by_status.csv")
    r["status"] = read_csv("05_order_status.csv")
    r["monthly"] = read_csv("06_monthly_orders.csv")
    r["cats"] = read_csv("07_category_analysis.csv")
    r["states"] = read_csv("08_customers_by_state.csv")
    r["overlap"] = read_csv("08b_customer_state_overlap.csv").iloc[0]
    r["pay"] = read_csv("09_payment_types.csv")
    r["inst"] = read_csv("10_payment_installments.csv")
    r["rpo"] = read_csv("11_payment_rows_per_order.csv")
    r["pf"] = read_csv("12_price_freight_statistics.csv").set_index("column")
    r["recon"] = read_csv("13_order_payment_reconciliation.csv").iloc[0]
    for key in ("item_spearman", "item_pearson", "order_spearman", "order_pearson"):
        r[key] = read_csv(f"14_corr_{key.replace('_', '_', 1)}.csv", index_col=0)
    r["summary"] = json.loads((OUT_DIR / "eda_summary.json").read_text(encoding="utf-8"))
    r["observations"] = (OUT_DIR / "observations.txt").read_text(encoding="utf-8")
    missing_charts = [f for f in CHART_FILES if not (FIG_DIR / f).exists()]
    if missing_charts:
        raise FileNotFoundError(f"Chart(s) not found in {FIG_DIR}: {missing_charts}")
    return r


CHART_FILES = [
    "01_rows_per_table.png", "02_missing_values.png", "03_order_status.png",
    "04_monthly_orders.png", "05_delivered_vs_other_by_month.png",
    "06_top_categories_by_orders.png", "07_top_categories_by_products.png",
    "08_customers_by_state.png", "09_payment_types.png",
    "10_price_distribution.png", "11_freight_distribution.png",
    "12_price_vs_freight.png", "13_correlation_heatmaps.png",
]


# ----------------------------------------------------------------------
# 3. Formatting helpers
# ----------------------------------------------------------------------
def n(x):
    return f"{int(round(float(x))):,}"


def f2(x):
    return f"{float(x):,.2f}"


def f4(x):
    return f"{float(x):.4f}"


def pc(x, d=2):
    return f"{float(x):.{d}f}%"


def month_name(m):
    return pd.Period(m, freq="M").strftime("%B %Y")


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


# ----------------------------------------------------------------------
# 4. Styles
# ----------------------------------------------------------------------
BASE = dict(fontName="Helvetica", textColor=INK)
S = {
    "body": ParagraphStyle("body", fontSize=10, leading=14.5, spaceAfter=6,
                           alignment=TA_LEFT, **BASE),
    "H1": ParagraphStyle("H1", fontName="Helvetica-Bold", fontSize=15,
                         leading=19, spaceBefore=6, spaceAfter=8,
                         textColor=INK, keepWithNext=1),
    "H2": ParagraphStyle("H2", fontName="Helvetica-Bold", fontSize=11.5,
                         leading=15, spaceBefore=8, spaceAfter=4,
                         textColor=INK, keepWithNext=1),
    "caption": ParagraphStyle("caption", fontName="Helvetica-Bold",
                              fontSize=9, leading=12, spaceBefore=3,
                              spaceAfter=7, textColor=MUTED),
    "tcaption": ParagraphStyle("tcaption", fontName="Helvetica-Bold",
                               fontSize=9, leading=12, spaceBefore=6,
                               spaceAfter=3, textColor=MUTED, keepWithNext=1),
    "note": ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=8.5,
                           leading=11.5, spaceBefore=2, spaceAfter=8,
                           textColor=MUTED),
    "cell_l": ParagraphStyle("cell_l", fontSize=8, leading=10, **BASE),
    "cell_r": ParagraphStyle("cell_r", fontSize=8, leading=10, alignment=2, **BASE),
    "cell_c": ParagraphStyle("cell_c", fontSize=8, leading=10, alignment=1, **BASE),
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=26,
                            leading=32, alignment=TA_LEFT, textColor=INK),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=16,
                               leading=21, alignment=TA_LEFT, textColor=MUTED),
    "cover": ParagraphStyle("cover", fontSize=11, leading=17, **BASE),
    "toc_title": ParagraphStyle("toc_title", fontName="Helvetica-Bold",
                                fontSize=15, leading=19, spaceAfter=10,
                                textColor=INK),
}
TOC_L0 = ParagraphStyle("toc0", fontName="Helvetica-Bold", fontSize=10,
                        leading=15, leftIndent=0, textColor=INK)
TOC_L1 = ParagraphStyle("toc1", fontName="Helvetica", fontSize=9,
                        leading=13, leftIndent=16, textColor=MUTED)


def header_style(base):
    return ParagraphStyle(base.name + "_h", parent=base,
                          fontName="Helvetica-Bold")


# ----------------------------------------------------------------------
# 5. Document template (cover, page numbers, contents entries)
# ----------------------------------------------------------------------
class ReportDoc(BaseDocTemplate):
    def __init__(self, filename):
        super().__init__(filename, pagesize=A4, leftMargin=2.2 * cm,
                         rightMargin=2.2 * cm, topMargin=2.2 * cm,
                         bottomMargin=2.3 * cm, title=TITLE, author=AUTHOR,
                         subject="Product Returns and Refund Analysis - P9 EDA")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width,
                      self.height, id="main", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[frame]),
            PageTemplate(id="body", frames=[frame], onPage=self.draw_footer),
        ])
        self._seq = 0

    @staticmethod
    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        y = 1.7 * cm
        canvas.line(doc.leftMargin, y + 0.35 * cm,
                    A4[0] - doc.rightMargin, y + 0.35 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(doc.leftMargin, y, f"{SUBTITLE} – EDA Report")
        canvas.drawRightString(A4[0] - doc.rightMargin, y, f"Page {doc.page}")
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H1", "H2"):
            level = 0 if flowable.style.name == "H1" else 1
            text = flowable.getPlainText()
            # The key must be the same on every pass, so build it from the text.
            key = "sec_" + re.sub(r"[^A-Za-z0-9]+", "_", text)[:60]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level, closed=False)
            self.notify("TOCEntry", (level, text, self.page, key))


# ----------------------------------------------------------------------
# 6. Story-building helpers
# ----------------------------------------------------------------------
story = []
counters = {"table": 0, "figure": 0}
TEXT_W = A4[0] - 4.4 * cm


def H1(text):
    story.append(CondPageBreak(5.5 * cm))     # no heading alone at a page bottom
    story.append(Paragraph(esc(text), S["H1"]))


def H2(text):
    story.append(Paragraph(esc(text), S["H2"]))


def P(text, style="body"):
    """Paragraph. Basic tags <b> and <i> are allowed in the text."""
    story.append(Paragraph(text, S[style]))


def bullets(items, numbered=False):
    flow = ListFlowable(
        [ListItem(Paragraph(t, S["body"]), leftIndent=14) for t in items],
        bulletType="1" if numbered else "bullet", leftIndent=14,
        bulletFontName="Helvetica", bulletFontSize=9 if not numbered else 9.5,
        start=None if numbered else "•")
    story.append(flow)
    story.append(Spacer(1, 4))


def table(caption, header, rows, widths, aligns=None, shade=None,
          bold_last=False):
    """Add a captioned table. rows = list of lists of strings."""
    counters["table"] += 1
    aligns = aligns or "l" * len(header)
    style_for = {"l": S["cell_l"], "r": S["cell_r"], "c": S["cell_c"]}
    data = [[Paragraph(esc(h), header_style(style_for[a]))
             for h, a in zip(header, aligns)]]
    for i, row in enumerate(rows):
        cells = []
        for c, a in zip(row, aligns):
            st = style_for[a]
            if bold_last and i == len(rows) - 1:
                st = header_style(st)
            cells.append(Paragraph(esc(c), st))
        data.append(cells)
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, MUTED),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, MUTED),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
    if shade:
        cmds.extend(shade)
    t.setStyle(TableStyle(cmds))
    cap = Paragraph(f"Table {counters['table']}. {esc(caption)}", S["tcaption"])
    if len(data) <= 14:
        story.append(KeepTogether([cap, t, Spacer(1, 8)]))
    else:
        story.extend([cap, t, Spacer(1, 8)])


def split_panels(filename):
    """Cut the two-panel heatmap image at its widest white gap near the middle.
    The pieces are only enlarged views of the same chart."""
    import io
    import numpy as np
    with PILImage.open(FIG_DIR / filename) as im:
        im = im.convert("RGB")
        arr = np.asarray(im)
    blank = (arr.min(axis=(0, 2)) >= 250)        # columns that are all white
    w = len(blank)
    lo, hi = int(w * 0.3), int(w * 0.7)
    best, run_start, best_start = 0, None, None
    for x in range(lo, hi):
        if blank[x]:
            run_start = x if run_start is None else run_start
            if x - run_start + 1 > best:
                best, best_start = x - run_start + 1, run_start
        else:
            run_start = None
    if best == 0:
        return []
    cut = best_start + best // 2
    parts = []
    for box in [(0, 0, cut, arr.shape[0]), (cut, 0, w, arr.shape[0])]:
        buf = io.BytesIO()
        PILImage.fromarray(arr[:, box[0]:box[2]]).save(buf, format="PNG")
        buf.seek(0)
        parts.append((buf, box[2] - box[0], arr.shape[0]))
    return parts


def figure(filename, title, max_h=12.0):
    """Add a chart with a numbered caption."""
    counters["figure"] += 1
    path = FIG_DIR / filename
    with PILImage.open(path) as im:
        w, h = im.size
    width = TEXT_W
    height = width * h / w
    if height > max_h * cm:
        height = max_h * cm
        width = height * w / h
    img = Image(str(path), width=width, height=height)
    cap = Paragraph(f"Figure {counters['figure']}. {esc(title)} "
                    f"<font name='Helvetica' size='8'>(source file: {filename})</font>",
                    S["caption"])
    story.append(KeepTogether([img, cap]))


# ----------------------------------------------------------------------
# 7. Report content
# ----------------------------------------------------------------------
def build_story(r):
    ov, distinct, desc = r["overview"], r["distinct"], r["desc"]
    missing, mdates, status = r["missing"], r["mdates"], r["status"]
    monthly, cats, states = r["monthly"], r["cats"], r["states"]
    overlap, pay, inst, rpo = r["overlap"], r["pay"], r["inst"], r["rpo"]
    pf, recon, checks, summ = r["pf"], r["recon"], r["checks"], r["summary"]
    obs = r["observations"]

    rows_of = dict(zip(ov["table"], ov["rows"]))
    cols_of = dict(zip(ov["table"], ov["columns"]))
    total_orders = int(rows_of["orders"])
    total_rows = int(ov["rows"].sum())
    dist = dict(zip(distinct["entity"], distinct["distinct"]))

    # --- values shared by several sections ---------------------------
    deliv = status[status["order_status"] == "delivered"].iloc[0]
    not_deliv = total_orders - int(deliv["orders"])
    st = {row.order_status: row for row in status.itertuples()}
    peak = monthly.loc[monthly["orders"].idxmax()]
    sep = monthly[monthly["month"] == "2018-09"].iloc[0]
    octo = monthly[monthly["month"] == "2018-10"].iloc[0]
    zero_months = monthly.loc[monthly["orders"] == 0, "month"].tolist()
    start_note = monthly["note"].dropna().iloc[0]
    end_note = monthly["note"].dropna().iloc[-1]
    start_date = re.search(r"\d{4}-\d{2}-\d{2}", start_note).group()
    end_date = re.search(r"\d{4}-\d{2}-\d{2}", end_note).group()
    multi_line = re.search(r"([\d,]+) orders have more than one item line "
                           r"\(([\d.]+)% of orders\)", obs)
    known = cats[cats["category"] != UNKNOWN]
    unk = cats[cats["category"] == UNKNOWN].iloc[0]
    top_cat = known.sort_values("distinct_orders", ascending=False).iloc[0]
    top_cat_prod = known.sort_values("products", ascending=False).iloc[0]
    top_cat_val = known.sort_values("sum_line_price", ascending=False).iloc[0]
    orders_with_items = int(recon["orders_total"] - recon["orders_without_items"])
    cat_order_sum = int(cats["distinct_orders"].sum())
    top_state = states.sort_values("unique_customers", ascending=False).iloc[0]
    top3_share = states.sort_values("unique_customers", ascending=False) \
        .head(3)["pct_of_state_level_total"].sum()
    least_state = states.sort_values("unique_customers").iloc[0]
    top_pay = pay.iloc[0]
    price, freight, ratio = pf.loc["price"], pf.loc["freight_value"], pf.loc["freight_to_price"]
    paid_rows = int(rpo["orders"].sum())
    multi_pay_orders = int(rpo.loc[rpo["payment_rows_per_order"] > 1, "orders"].sum())
    one_inst = int(inst.loc[inst["payment_installments"] == 1, "payment_rows"].iloc[0])
    total_pay_rows = int(inst["payment_rows"].sum())
    item_sp, item_pe = r["item_spearman"], r["item_pearson"]
    ord_sp, ord_pe = r["order_spearman"], r["order_pearson"]

    def strongest(m):
        import numpy as np
        above = np.triu(np.ones(m.shape, dtype=bool), k=1)
        pairs = m.where(above).stack().dropna()
        if pairs.empty:
            return None
        key = pairs.abs().idxmax()
        return key[0], key[1], float(pairs[key]), pairs.abs().sort_values(ascending=False)

    item_best = strongest(item_sp)
    order_best = strongest(ord_sp)

    # ================= COVER =========================================
    story.append(Spacer(1, 3.2 * cm))
    story.append(Paragraph(esc(TITLE), S["title"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"Project: {SUBTITLE}", S["subtitle"]))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph("Retail and E-commerce Data Analytics Project", S["subtitle"]))
    story.append(Spacer(1, 2.2 * cm))
    for line in [f"<b>Prepared by:</b> {AUTHOR}",
                 "<b>Programme:</b> B.Tech Computer Science and Engineering (2nd year)",
                 "<b>Institution:</b> ABES Engineering College",
                 f"<b>Date:</b> {REPORT_DATE}",
                 "<b>Data source:</b> Brazilian E-Commerce Public Dataset by Olist "
                 "(orders from 2016 to 2018), licence CC BY-NC-SA 4.0",
                 f"<b>Repository:</b> {REPO_URL}"]:
        story.append(Paragraph(line, S["cover"]))
    story.append(Spacer(1, 2.0 * cm))
    note_tbl = Table([[Paragraph(
        "<b>Scope note.</b> This report describes <b>real</b> Olist orders, items, "
        "products, customers and payments. The Olist dataset contains <b>no product "
        "returns, refund records or return reasons</b>, so no return or refund result "
        "appears in this report. Return and refund records used later in the project "
        "will be synthetic and clearly labelled as such.", S["cell_l"])]],
        colWidths=[TEXT_W])
    note_tbl.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, MUTED),
                                  ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 8),
                                  ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                  ("TOPPADDING", (0, 0), (-1, -1), 7),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(note_tbl)
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # ================= CONTENTS ======================================
    story.append(Paragraph("Table of Contents", S["toc_title"]))
    toc = TableOfContents()
    toc.levelStyles = [TOC_L0, TOC_L1]
    toc.dotsMinLevel = 0
    story.append(toc)
    story.append(PageBreak())

    # ================= 1 INTRODUCTION ================================
    H1("1. Introduction")
    P("The project <i>Product Returns and Refund Analysis</i> studies how product "
      "returns and refunds can be analysed in a retail and e-commerce setting, using "
      "Python, Pandas, SQL, Power BI and GitHub. Before any returns analysis can be "
      "built, the underlying orders data must be understood. This report covers that "
      "step: an exploratory data analysis (EDA) of the cleaned Brazilian E-Commerce "
      "Public Dataset by Olist.")
    P("The Olist dataset describes customer orders placed on a Brazilian marketplace "
      "between 2016 and 2018. It records orders, order items, products, customers and "
      "payments. It does <b>not</b> record product returns, refunds, return reasons "
      "or return statuses. A <b>canceled</b> or <b>unavailable</b> order is an order "
      "that did not complete. It is not a product return, and this report never "
      "treats it as one.")
    P("The project plan therefore uses a second, separate layer for returns and "
      "refunds. Those records will be <b>synthetic</b> and will be clearly labelled "
      "as synthetic wherever they appear. This EDA uses only the real Olist data.")
    P("Earlier stages of the project produced the cleaned datasets, a relational "
      "database schema and a SQL analysis. The SQL analysis was performed in "
      "<b>SQLite</b>. Oracle SQL versions of the queries have <b>not</b> been "
      "executed at this stage. The EDA described here was produced by the script "
      "<font name='Courier' size='9'>src/eda_analysis.py</font>, and a companion "
      "Jupyter notebook presents the same saved results.")

    # ================= 2 OBJECTIVES ==================================
    H1("2. Objectives of the EDA")
    bullets([
        "Describe the size, structure and quality of the six cleaned Olist tables.",
        "Check data integrity: row counts, duplicates, keys, orphan rows, invalid "
        "values and missing values.",
        "Describe the distribution of order statuses and the monthly order trend.",
        "Describe product categories, the geographic spread of customers and the "
        "payment methods used.",
        "Describe the distributions of item price and freight value.",
        "Measure relationships between numeric columns using Spearman (main) and "
        "Pearson (reference) correlation.",
        "Record the findings and the limitations that the later returns and refunds "
        "stages must respect.",
    ], numbered=True)

    # ================= 3 DATASET OVERVIEW ============================
    H1("3. Dataset overview and description")
    P("The analysis uses six cleaned tables derived from the Olist dataset "
      "(licence CC BY-NC-SA 4.0). The cleaned files are read-only inputs and were "
      "never modified by the EDA.")
    grain = {"customers": "One customer record (customer_id)",
             "orders": "One order",
             "order_items": "One item line of an order",
             "payments": "One payment record of an order",
             "products": "One product",
             "category_translation": "One category-name translation"}
    key = {"customers": "customer_id", "orders": "order_id",
           "order_items": "(order_id, order_item_id)",
           "payments": "(order_id, payment_sequential)",
           "products": "product_id", "category_translation": "product_category_name"}
    rows = [[t, n(rows_of[t]), str(cols_of[t]), grain[t], key[t]]
            for t in ["customers", "orders", "order_items", "payments",
                      "products", "category_translation"]]
    rows.append(["Total", n(total_rows), "", "Sum of table sizes", ""])
    table("The six cleaned tables", ["Table", "Rows", "Columns", "One row is", "Key"],
          rows, [3.2, 1.8, 1.6, 4.9, 5.1], "lrrll", bold_last=True)
    P(f"The row total of {n(total_rows)} is a sum of table sizes. It is not a count "
      "of unique records. The cleaned products table has one more column than the "
      "raw file because the English category name was added during cleaning.", "note")
    P("<b>Keys.</b> In the order-items table, <font name='Courier' size='9'>"
      "order_item_id</font> numbers the items within one order, so it is not unique "
      "on its own. An item line is identified by the pair "
      "<font name='Courier' size='9'>(order_id, order_item_id)</font>.")
    rows = [[k, n(v)] for k, v in dist.items()]
    table("Distinct entities in the data", ["Entity", "Count"], rows, [8.0, 3.0], "lr")
    P(f"The purchase dates run from {start_date} to {end_date}, covering "
      f"{len(monthly)} calendar months. The first and last months may be partial "
      "(Section 8).")
    P("<b>What the data does not contain.</b> There is no returns table, refund "
      "table, return reason, return status, product cost, product quantity or "
      "item-level payment. Payments are recorded per order. Monetary values are "
      "shown as recorded in the data, without a currency symbol.")
    figure("01_rows_per_table.png", "Number of rows in each cleaned table", 7.5)
    P(f"<b>Interpretation.</b> The order-items table is the largest "
      f"({n(rows_of['order_items'])} rows), followed by payments "
      f"({n(rows_of['payments'])}). Orders and customers each have "
      f"{n(rows_of['orders'])} rows, and products {n(rows_of['products'])}. The "
      f"translation table has only {n(rows_of['category_translation'])} rows. "
      "Order items outnumber orders because some orders contain several item lines"
      + (f" ({multi_line.group(1)} orders, {multi_line.group(2)}% of orders)."
         if multi_line else ".")
      + " Payment rows outnumber orders because some orders have several payment "
        "records.")

    # ================= 4 TOOLS =======================================
    H1("4. Tools and technologies used")
    rows = [
        ["Python 3.14", "Programming language for the EDA script and this report"],
        ["Pandas 3.0.6", "Reading the cleaned CSV files, grouping, aggregation, tables"],
        ["NumPy 2.5.3", "Numerical operations"],
        ["Matplotlib 3.11.2", "Static charts"],
        ["Seaborn 0.13.2", "Chart styling and correlation heatmaps"],
        ["Plotly 7.1.0", "Installed in the environment; the charts in this report "
                         "were produced with Matplotlib and Seaborn"],
        ["Jupyter Notebook", "Companion notebook presenting the saved results"],
        ["SQLite", "Local relational database used for the SQL analysis in the "
                   "earlier stage"],
        ["Oracle SQL", "Planned for the final database scripts; not executed in "
                       "this EDA"],
        ["ReportLab", "Generation of this PDF report from the saved results"],
        ["Git and GitHub", "Version control and project documentation"],
    ]
    table("Tools and libraries", ["Tool", "Use in this stage"], rows, [4.0, 12.6], "ll")

    # ================= 5 METHODOLOGY =================================
    H1("5. Methodology")
    P("The EDA follows the steps below. Every number in this report is calculated "
      "by the script from the cleaned files and saved to CSV, JSON and text files. "
      "It is then read from those files into this report.")
    bullets([
        "<b>Load read-only.</b> The six cleaned CSV files are read. ZIP prefixes are "
        "read as text and dates are parsed as datetimes; an invalid date stops the "
        "script instead of becoming a missing value.",
        "<b>Validate.</b> Row counts, duplicate rows, key uniqueness, orphan rows, "
        "negative or non-positive values and missing values are checked (Section 6).",
        "<b>Count the right thing.</b> Order-level figures use <b>distinct "
        "orders</b>. Category figures separate distinct products, order-item "
        "records, distinct orders and total product line value (Section 9).",
        "<b>Avoid row multiplication.</b> Order items and payments are both "
        "one-to-many with orders. Each is aggregated to one row per order "
        "<b>separately</b>, and only then combined. The script checks that the "
        "combined table still has one row per order and that totals are unchanged.",
        "<b>Keep missing values.</b> Missing values are described, not filled in.",
        "<b>Correlation.</b> Spearman correlation (rank based) is the main method "
        "because price and freight are strongly right-skewed. Pearson correlation is "
        "shown as a reference. Correlation does not establish causation.",
        "<b>Charts.</b> Thirteen charts are saved as PNG files with a consistent style "
        "and are included in this report without modification.",
    ], numbered=True)

    # ================= 6 DATA QUALITY ================================
    H1("6. Data quality and missing-value analysis")
    H2("6.1 Validation results")
    integ = checks[checks["kind"] == "integrity"]
    ref = checks[checks["kind"] == "reference"]
    info = checks[checks["kind"] == "info"]
    rows = [
        ["Integrity checks (must pass)", n(len(integ)),
         f"{n((integ['result'] == 'PASS').sum())} passed, "
         f"{n((integ['result'] == 'FAIL').sum())} failed"],
        ["Comparisons with earlier report figures", n(len(ref)),
         f"{n((ref['result'] == 'MATCH').sum())} match, "
         f"{n((ref['result'] == 'DIFFERENT').sum())} differ"],
        ["Information items", n(len(info)), "Not pass/fail tests"],
    ]
    table("Summary of validation checks", ["Check type", "Number", "Result"],
          rows, [7.0, 2.5, 7.1], "lrl")
    P("The integrity checks cover duplicate rows, duplicate keys, orphan rows "
      "between related tables, negative or non-positive values, and aggregation "
      "accuracy (no row multiplication, and unchanged totals of price, freight and "
      "payment value after aggregation). The comparisons check the row counts, "
      "missing-value counts, status counts and yearly order counts against the "
      "figures reported in the earlier cleaning and SQL reports.")
    info_row = info.iloc[0] if len(info) else None
    if info_row is not None:
        P(f"The single information item records that {n(info_row['actual'])} "
          "<font name='Courier' size='9'>customer_unique_id</font> values appear in "
          "more than one state (Section 10).")

    H2("6.2 Missing values")
    m = missing[missing["missing"] > 0].sort_values("missing", ascending=False)
    rows = [[f"{r_.table}.{r_.column}", n(r_.missing), pc(r_.missing_pct, 3)]
            for r_ in m.itertuples()]
    table("Columns with at least one missing value", ["Column", "Missing", "Share of rows"],
          rows, [8.4, 3.0, 3.6], "lrr")
    P("The 623 missing English category names are made up of 610 products with no "
      "category and 13 products whose category is absent from the translation table "
      "(see the cleaning report). Missing values were kept, not filled in.", "note")
    figure("02_missing_values.png", "Missing values by column (columns with at least one)", 9.5)
    worst = m.iloc[0]
    phys = m[m["column"].str.contains("weight|_cm")]
    P(f"<b>Interpretation.</b> {len(m)} columns contain missing values. The largest "
      f"count is {worst['table']}.{worst['column']} with {n(worst['missing'])} "
      f"missing values ({pc(worst['missing_pct'])} of rows). Order date columns and "
      "product description attributes account for most of the gaps, and the physical "
      f"size columns (weight, length, height, width) are missing for only "
      f"{n(phys['missing'].max())} products each. All other columns have no "
      "missing values.")

    H2("6.3 Missing order dates by order status")
    rows = []
    for r_ in mdates.itertuples():
        rows.append([r_.order_status, n(r_.orders),
                     f"{n(r_.order_approved_at_missing)} ({pc(r_.order_approved_at_missing_pct, 1)})",
                     f"{n(r_.order_delivered_carrier_date_missing)} ({pc(r_.order_delivered_carrier_date_missing_pct, 1)})",
                     f"{n(r_.order_delivered_customer_date_missing)} ({pc(r_.order_delivered_customer_date_missing_pct, 1)})"])
    table("Missing order dates by order status, count (% of that status)",
          ["Order status", "Orders", "Approved date", "Carrier date", "Customer delivery date"],
          rows, [2.9, 1.9, 3.5, 3.7, 4.6], "lrrrr", bold_last=True)
    sh = mdates[mdates["order_status"] == "shipped"].iloc[0]
    ca = mdates[mdates["order_status"] == "canceled"].iloc[0]
    de = mdates[mdates["order_status"] == "delivered"].iloc[0]
    P(f"Missing delivery dates are concentrated in orders whose status is not "
      f"delivered. For example, {n(sh['order_delivered_customer_date_missing'])} of "
      f"{n(sh['orders'])} shipped orders and "
      f"{n(ca['order_delivered_customer_date_missing'])} of {n(ca['orders'])} "
      f"canceled orders have no customer delivery date, compared with "
      f"{n(de['order_delivered_customer_date_missing'])} of {n(de['orders'])} "
      "delivered orders. The estimated delivery date is never missing. This table "
      "describes the data only and does not explain individual cases.")

    story.append(CondPageBreak(9.5 * cm))     # keep heading with its table
    H2("6.4 Descriptive statistics of numeric columns")
    rows = [[f"{r_.table}.{r_.column}", n(r_.count), f2(r_.mean), f2(r_.median),
             f2(r_.p95), f2(r_.max), f2(r_.skew)] for r_ in desc.itertuples()]
    table("Descriptive statistics of the numeric measurement columns",
          ["Column", "Count", "Mean", "Median", "95th pct.", "Maximum", "Skewness"],
          rows, [5.6, 1.8, 1.7, 1.7, 1.8, 2.0, 2.0], "lrrrrrr")
    P("Identifier columns and counters are not summarised. A mean above the median "
      "together with a large positive skewness indicates a long tail of high values. "
      "This is the case for item price, freight value and payment value.", "note")

    # ================= 7 ORDER STATUS ================================
    H1("7. Order-status analysis")
    P("Every order has one status. The table counts distinct orders per status. A "
      "status describes the state of an order. It is <b>not</b> a return indicator.")
    rows = [[r_.order_status, n(r_.orders), pc(r_.pct_of_orders)]
            for r_ in status.itertuples()]
    rows.append(["Total", n(status["orders"].sum()), pc(status["pct_of_orders"].sum())])
    table("Orders by order status", ["Order status", "Orders", "Share of orders"],
          rows, [5.0, 3.0, 3.5], "lrr", bold_last=True)
    figure("03_order_status.png", "Distinct orders by order status", 7.5)
    P(f"<b>Interpretation.</b> {n(deliv['orders'])} of {n(total_orders)} orders "
      f"({pc(deliv['pct_of_orders'])}) are delivered. The other {len(status) - 1} "
      f"statuses together contain {n(not_deliv)} orders "
      f"({pc(100 * not_deliv / total_orders)}). The largest of these are shipped "
      f"({n(st['shipped'].orders)}), canceled ({n(st['canceled'].orders)}), "
      f"unavailable ({n(st['unavailable'].orders)}), invoiced "
      f"({n(st['invoiced'].orders)}) and processing ({n(st['processing'].orders)}). "
      "<b>Canceled and unavailable orders are orders that did not complete. They are "
      "not product returns</b>, and the data contains no return records.")

    # ================= 8 MONTHLY =====================================
    story.append(CondPageBreak(16 * cm))      # keep heading with Table 9
    H1("8. Monthly order trend analysis")
    P("Orders are counted by the month of the purchase timestamp. Months with no "
      "orders inside the range are kept with a count of zero.")
    rows = []
    for r_ in monthly.itertuples():
        if pd.isna(r_.mom_change_pct):
            prev_zero = r_.Index > 0 and monthly.loc[r_.Index - 1, "orders"] == 0
            mom = "undefined (previous month 0)" if prev_zero else "n/a (first month)"
        else:
            mom = f"{r_.mom_change_pct:,.1f}%"
        note = "" if pd.isna(r_.note) else r_.note
        rows.append([r_.month, n(r_.orders), n(r_.delivered), n(r_.not_delivered), mom, note])
    table("Orders per purchase month", ["Month", "Orders", "Delivered", "Other statuses",
                                        "Month-over-month change", "Note"],
          rows, [1.6, 1.5, 1.7, 1.9, 4.7, 5.2], "lrrrrl")
    figure("04_monthly_orders.png", "Orders placed per month", 7.5)
    yr18 = monthly[monthly["month"].between("2018-01", "2018-08")]
    P(f"<b>Interpretation.</b> Monthly orders rise through 2017 and reach their "
      f"maximum in {month_name(peak['month'])} with {n(peak['orders'])} orders. "
      f"From {month_name('2018-01')} to {month_name('2018-08')}, monthly orders stay "
      f"between {n(yr18['orders'].min())} and {n(yr18['orders'].max())}. The line "
      f"then drops to {n(sep['orders'])} orders in {month_name('2018-09')} and "
      f"{n(octo['orders'])} in {month_name('2018-10')}.")
    figure("05_delivered_vs_other_by_month.png", "Orders per month: delivered versus other statuses", 7.5)
    big = monthly[monthly["orders"] >= 100]
    share = 100 * big["not_delivered"] / big["orders"]
    P(f"<b>Interpretation.</b> In every month with at least 100 orders, delivered "
      f"orders form the large majority; the share of orders with another status "
      f"ranges from {pc(share.min(), 1)} to {pc(share.max(), 1)}. In "
      f"{month_name('2018-09')} and {month_name('2018-10')} the data contains no "
      "delivered orders.")
    H2("8.1 Months that need careful reading")
    bullets([
        f"<b>September 2018.</b> The data contains only {n(sep['orders'])} orders for "
        "this month: <b>15 canceled and 1 shipped</b>. The same pattern is present in "
        "the raw Olist data, so it is not a cleaning error. <b>The cause is "
        "unknown</b>, and this report does not propose one.",
        f"<b>{month_name(monthly['month'].iloc[0])} (first month).</b> The data "
        f"starts on {start_date}, so this month may be a partial month.",
        f"<b>{month_name('2018-10')}.</b> The data contains only {n(octo['orders'])} "
        f"orders for this month ({n(octo['delivered'])} delivered), and the last "
        f"purchase date in the data is {end_date}. The month is therefore at most "
        "partly covered. <b>The reason for the low count is unknown</b>, and this "
        "report does not propose one.",
        f"<b>{month_name(zero_months[0])}.</b> This month has zero orders "
        f"({', '.join(month_name(z) for z in zero_months)}).",
    ])
    P("<b>Month-over-month percentages.</b> Extreme percentage changes in the table "
      "come from very small previous-month baselines. October 2016 shows "
      f"{monthly.loc[monthly['month'] == '2016-10', 'mom_change_pct'].iloc[0]:,.1f}% "
      "growth over a base of 4 orders, and January 2017 shows "
      f"{monthly.loc[monthly['month'] == '2017-01', 'mom_change_pct'].iloc[0]:,.1f}% "
      "over a base of 1 order. November 2016 had zero orders, so the growth of "
      "December 2016 is <b>undefined</b> (division by zero). These percentages do not "
      "describe real growth and should not be compared with later months.")

    # ================= 9 CATEGORIES ==================================
    H1("9. Product category analysis")
    P("Products are grouped by their English category name from the translation "
      "table. Products without an English name form a separate group, "
      f"<i>{UNKNOWN}</i>, which is shown in the table but not ranked in the charts. "
      "Four different measures are used, and they answer different questions:")
    rows = [
        ["Distinct products", "products", "Different products in the catalogue for the category (some may never be ordered)"],
        ["Order-item records", "item_lines", "Order-item lines in the category. This is not a count of units, because there is no quantity column"],
        ["Distinct orders", "distinct_orders", "Different orders containing at least one item of the category"],
        ["Total product line value", "sum_line_price", "Sum of item prices of the category's lines. It excludes freight and is not revenue or profit"],
    ]
    table("Category measures used in this report", ["Measure", "Column", "Meaning"],
          rows, [3.6, 3.0, 10.0], "lll")
    top15 = known.sort_values("distinct_orders", ascending=False).head(15)
    rk_orders = known["distinct_orders"].rank(ascending=False, method="min")
    rk_prod = known["products"].rank(ascending=False, method="min")
    # Example: among the 15 listed categories, the one whose rank by products
    # and rank by distinct orders differ the most.
    gap = (rk_prod - rk_orders).loc[top15.index].abs()
    ex_idx = gap.idxmax()
    ex = known.loc[ex_idx]
    ex_rk_o, ex_rk_p = int(rk_orders[ex_idx]), int(rk_prod[ex_idx])
    rows = [[r_.category, n(r_.products), n(r_.item_lines), n(r_.distinct_orders),
             f2(r_.sum_line_price)] for r_ in top15.itertuples()]
    rows.append([UNKNOWN + " (not ranked)", n(unk["products"]), n(unk["item_lines"]),
                 n(unk["distinct_orders"]), f2(unk["sum_line_price"])])
    table("Top 15 categories by distinct orders",
          ["Category", "Distinct products", "Order-item records", "Distinct orders",
           "Total product line value"],
          rows, [5.0, 2.6, 2.8, 2.5, 3.7], "lrrrr")
    figure("06_top_categories_by_orders.png", "Top 15 categories by distinct orders", 10.5)
    P(f"<b>Interpretation.</b> {top_cat['category']} appears in the most distinct "
      f"orders ({n(top_cat['distinct_orders'])}), followed by "
      f"{top15.iloc[1]['category']} ({n(top15.iloc[1]['distinct_orders'])}) and "
      f"{top15.iloc[2]['category']} ({n(top15.iloc[2]['distinct_orders'])}). "
      f"The {UNKNOWN} group appears in {n(unk['distinct_orders'])} orders.")
    figure("07_top_categories_by_products.png", "Top 15 categories by number of products", 10.5)
    P(f"<b>Interpretation.</b> {top_cat_prod['category']} also has the most "
      f"products ({n(top_cat_prod['products'])}). The ranking by catalogue size "
      "differs from the ranking by orders. For example, "
      f"{ex['category']} ranks {ex_rk_p} among the {len(known)} named categories by "
      f"number of products but {ex_rk_o} by distinct orders. A large catalogue does "
      "not by itself mean many orders.")
    P(f"<b>Order counts overlap between categories.</b> An order that contains items "
      f"from two categories is counted once in each. The distinct-order counts of all "
      f"categories add up to {n(cat_order_sum)}, which is "
      + ("larger than" if cat_order_sum > orders_with_items else "not larger than")
      + f" the {n(orders_with_items)} orders that have at least one item line. "
        "They must therefore not be added up across categories.")
    P(f"<b>Total product line value is not sales performance.</b> By total product "
      f"line value, {top_cat_val['category']} is first "
      f"({f2(top_cat_val['sum_line_price'])}), while {top_cat['category']} is "
      f"first by distinct orders. The value is a sum of item prices only. There is "
      "no cost data, so no profit is calculated, and no quantity data, so no units "
      "are counted.")

    # ================= 10 STATES =====================================
    H1("10. Customer distribution by state")
    P("Olist has two customer identifiers. <font name='Courier' size='9'>customer_id"
      "</font> identifies a customer record created for one order, whereas "
      "<font name='Courier' size='9'>customer_unique_id</font> is intended to "
      "identify the same customer across several orders. They do not have the same "
      "meaning. State-level counts below use <font name='Courier' size='9'>"
      "customer_unique_id</font>.")
    s_sorted = states.sort_values("unique_customers", ascending=False)
    rows = [[r_.customer_state, n(r_.unique_customers), pc(r_.pct_of_state_level_total),
             n(r_.orders)] for r_ in s_sorted.head(10).itertuples()]
    table(f"Top 10 of {len(states)} states by state-level unique customers",
          ["State", "State-level unique customers", "Share of state-level total", "Orders"],
          rows, [2.2, 5.0, 5.0, 3.0], "lrrr")
    rows = [
        ["Overall unique customers (customer_unique_id)", n(overlap["overall_unique_customers"])],
        ["Sum of the state-level counts", n(overlap["sum_of_state_level_unique_customers"])],
        ["customer_unique_id values appearing in more than one state", n(overlap["customers_in_more_than_one_state"])],
        ["Extra counts caused by the overlap", n(overlap["extra_counts_from_overlap"])],
    ]
    table("Counting method check for state-level customer counts",
          ["Measure", "Value"], rows, [11.0, 3.5], "lr")
    figure("08_customers_by_state.png", "Unique customers by state (state-level counts)", 12.5)
    P(f"<b>Interpretation.</b> {top_state['customer_state']} has by far the largest "
      f"count ({n(top_state['unique_customers'])}, "
      f"{pc(top_state['pct_of_state_level_total'])} of the state-level total). The "
      f"three largest states together hold {pc(top3_share)}. The smallest of the "
      f"{len(states)} states is {least_state['customer_state']} with "
      f"{n(least_state['unique_customers'])}.")
    P(f"<b>The state counts overlap.</b> {n(overlap['customers_in_more_than_one_state'])} "
      "customer_unique_id values appear in more than one state. Each is counted once "
      "in every state where it appears, so the state counts are <b>not mutually "
      f"exclusive</b>. They add up to {n(overlap['sum_of_state_level_unique_customers'])}, "
      f"while the overall number of unique customers is "
      f"{n(overlap['overall_unique_customers'])}. All percentages in this section use "
      "the state-level total as the denominator, not the overall unique-customer "
      "count. Order counts by state do not overlap, because each customer_id belongs "
      "to one state.")

    # ================= 11 PAYMENTS ===================================
    H1("11. Payment-method analysis")
    P("Payments are recorded <b>per order</b>, not per item. One order can have "
      "several payment rows, for example when more than one payment type or "
      "instalment is used. Payment values are therefore order-level amounts. They "
      "are <b>not</b> item-level amounts and <b>not</b> refund amounts.")
    rows = [[r_.payment_type, n(r_.payment_rows), n(r_.distinct_orders),
             pc(r_.pct_of_payment_rows), f2(r_.total_payment_value),
             f2(r_.mean_payment_value), f2(r_.median_payment_value)]
            for r_ in pay.itertuples()]
    table("Payment records by payment type",
          ["Payment type", "Payment rows", "Distinct orders", "Share of rows",
           "Total value", "Mean value", "Median value"],
          rows, [2.6, 2.1, 2.1, 2.0, 3.0, 2.4, 2.4], "lrrrrrr")
    figure("09_payment_types.png", "Payment records by payment type", 7.5)
    P(f"<b>Interpretation.</b> {top_pay['payment_type']} is the most frequent "
      f"payment type with {n(top_pay['payment_rows'])} rows "
      f"({pc(top_pay['pct_of_payment_rows'])}), followed by "
      f"{pay.iloc[1]['payment_type']} ({pc(pay.iloc[1]['pct_of_payment_rows'])}), "
      f"{pay.iloc[2]['payment_type']} ({pc(pay.iloc[2]['pct_of_payment_rows'])}) and "
      f"{pay.iloc[3]['payment_type']} ({pc(pay.iloc[3]['pct_of_payment_rows'])}). "
      f"The payment type not_defined appears in {n(pay.iloc[-1]['payment_rows'])} rows. "
      "Distinct-order counts per type add up to more than the number of orders "
      "because an order can use more than one type. For example, voucher has "
      f"{n(pay[pay['payment_type'] == 'voucher']['payment_rows'].iloc[0])} rows but "
      f"only {n(pay[pay['payment_type'] == 'voucher']['distinct_orders'].iloc[0])} "
      "distinct orders.")
    P(f"<b>Payment rows per order and instalments.</b> {n(rpo.iloc[0]['orders'])} of "
      f"{n(paid_rows)} orders with payments have a single payment row, and "
      f"{n(multi_pay_orders)} have more than one (up to "
      f"{n(rpo['payment_rows_per_order'].max())}). A single instalment is used in "
      f"{n(one_inst)} of {n(total_pay_rows)} payment rows "
      f"({pc(100 * one_inst / total_pay_rows)}); the largest instalment count is "
      f"{n(inst['payment_installments'].max())}.")
    H2("11.1 Item prices compared with order payments")
    P("Items and payments were aggregated separately to one row per order and then "
      "compared. The table reports what the data shows. It does not explain the "
      "differences.")
    rows = [
        ["Orders in the data", n(recon["orders_total"])],
        ["Orders without any item line", n(recon["orders_without_items"])],
        ["Orders without any payment record", n(recon["orders_without_payments"])],
        ["Orders compared (have both items and payments)", n(recon["orders_compared"])],
        ["Total payment equals price + freight (within 0.01)",
         n(recon["payment_equals_price_plus_freight (within 0.01)"])],
        ["Total payment higher than price + freight", n(recon["payment_higher"])],
        ["Total payment lower than price + freight", n(recon["payment_lower"])],
        ["Difference: minimum / median / maximum",
         f"{f2(recon['difference_min'])} / {f2(recon['difference_median'])} / {f2(recon['difference_max'])}"],
    ]
    table("Order-level comparison of total payment with price plus freight",
          ["Measure", "Value"], rows, [11.0, 5.0], "lr")
    eq = recon["payment_equals_price_plus_freight (within 0.01)"]
    P(f"For {pc(100 * eq / recon['orders_compared'])} of the compared orders, the "
      "total payment equals the sum of item prices plus freight. Item price, "
      "freight and payment value remain three different measures, and a payment "
      "value must not be read as an item price or as a refund amount.")

    # ================= 12 PRICE AND FREIGHT ==========================
    H1("12. Product price and freight analysis")
    P("Three money-related measures are kept separate: item <b>price</b> (the price "
      "of one order-item line), <b>freight value</b> (the shipping charge of that "
      "line) and <b>payment value</b> (an order-level amount, Section 11). Item "
      "price is a list price of a line. It is <b>not profit</b>, because the data "
      "has no product cost. Values have no currency symbol.")
    def prow(label, s):
        return [label, n(s["count"]), f2(s["mean"]), f2(s["min"]), f2(s["25%"]),
                f2(s["50%"]), f2(s["75%"]), f2(s["95%"]), f2(s["max"]), f2(s["skew"]),
                n(s["zero_values"])]
    rows = [prow("price", price), prow("freight_value", freight),
            prow("freight_to_price (ratio)", ratio)]
    table("Statistics of price, freight and the freight-to-price ratio per order-item line",
          ["Column", "Lines", "Mean", "Min", "25%", "Median", "75%", "95%", "Max",
           "Skew", "Zero"],
          rows, [3.5, 1.5, 1.35, 1.15, 1.25, 1.35, 1.35, 1.35, 1.6, 1.25, 1.0], "lrrrrrrrrrr")
    figure("10_price_distribution.png", "Distribution of order-item price (log scale)", 7.5)
    P(f"<b>Interpretation.</b> Prices range from {f2(price['min'])} to "
      f"{f2(price['max'])}. Half of all lines cost {f2(price['50%'])} or less "
      f"(median), the mean is higher at {f2(price['mean'])}, and the skewness is "
      f"{f2(price['skew'])}. The log scale is used because a few very high prices "
      f"stretch the range: the 95th percentile is {f2(price['95%'])}. No line has a "
      "price of zero.")
    figure("11_freight_distribution.png", "Distribution of freight value (up to the 99th percentile)", 7.5)
    P(f"<b>Interpretation.</b> The median freight value is {f2(freight['50%'])} and "
      f"the mean {f2(freight['mean'])}. Most lines lie between {f2(freight['25%'])} "
      f"and {f2(freight['75%'])} (25th to 75th percentile), with a long right tail "
      f"(95th percentile {f2(freight['95%'])}, maximum {f2(freight['max'])}, "
      f"skewness {f2(freight['skew'])}). The chart stops at the 99th percentile, so "
      f"the most extreme values are not drawn. {n(freight['zero_values'])} lines "
      f"({pc(100 * freight['zero_values'] / freight['count'])}) have zero freight. "
      "These are real values and were kept.")
    figure("12_price_vs_freight.png", "Item price versus freight value (random sample, log scales)", 10.0)
    sp_pf = item_sp.loc["price", "freight_value"]
    pe_pf = item_pe.loc["price", "freight_value"]
    P(f"<b>Interpretation.</b> Higher-priced lines tend to have higher freight, but "
      f"the relationship is moderate (Spearman {f4(sp_pf)}, Pearson {f4(pe_pf)}). "
      f"The chart shows a random sample of 20,000 lines with positive freight. The "
      f"{n(freight['zero_values'])} zero-freight lines cannot be drawn on a log "
      f"scale and are not shown. Many points share similar freight values at "
      f"different prices, which appears as horizontal bands. The data alone does not "
      f"explain these bands. At the median, freight is "
      f"{pc(100 * ratio['50%'], 1)} of the line price, and the ratio is above 1 for "
      f"some lines (maximum {f2(ratio['max'])}).")

    # ================= 13 CORRELATION ================================
    H1("13. Correlation analysis (Pearson and Spearman)")
    P("<b>Spearman</b> correlation compares ranks and is the main method here, "
      "because price and freight are strongly skewed. <b>Pearson</b> correlation "
      "measures linear association and is shown as a reference. A value near +1 or "
      "-1 means a strong relationship and a value near 0 a weak one. "
      "<b>Correlation does not establish causation.</b>")
    P("Two levels are analysed. At <b>item level</b>, price, freight and product "
      "attributes are compared for each order-item line. At <b>order level</b>, the "
      "number of item lines, the sum of item prices, the sum of freight and the total "
      f"payment are compared for each order ({n(summ['order_level_rows_used_for_correlation'])} "
      "orders that have both items and payments).")

    def short(c):
        return c.replace("product_", "").replace("_value", "")

    def corr_table(caption, m, widths):
        labels = [short(c) for c in m.columns]
        header = [""] + labels
        rows = [[short(idx)] + [f"{m.loc[idx, c]:.4f}" for c in m.columns] for idx in m.index]
        shade = []
        for i, idx in enumerate(m.index, start=1):
            for j, c in enumerate(m.columns, start=1):
                a = abs(m.loc[idx, c])
                if i == j:
                    continue
                mix = tuple(int(255 - (255 - b) * min(a, 1) * 0.55) for b in BLUE)
                shade.append(("BACKGROUND", (j, i), (j, i), colors.Color(*[v / 255 for v in mix])))
        table(caption, header, rows, widths, "l" + "r" * len(m.columns), shade=shade)

    corr_table("Item-level Spearman correlation (main method)", item_sp,
               [2.6] + [2.0] * 7)
    corr_table("Item-level Pearson correlation (reference)", item_pe,
               [2.6] + [2.0] * 7)
    P("Column names are shortened by removing the prefix <i>product_</i> and the "
      "suffix <i>_value</i>. Shading is darker for larger absolute correlation.", "note")
    corr_table("Order-level Spearman correlation (main method)", ord_sp,
               [3.2] + [3.0] * 4)
    corr_table("Order-level Pearson correlation (reference)", ord_pe,
               [3.2] + [3.0] * 4)
    figure("13_correlation_heatmaps.png", "Item-level and order-level Spearman correlation heatmaps "
           "(Pearson values are shown in Tables 18 and 20)", 8.5)
    panels = split_panels("13_correlation_heatmaps.png")
    if panels:
        P("Enlarged views of the two panels of Figure 13 (the same chart, cut in "
          "two so that the labels are readable). The exact values are in Tables 17 "
          "and 19.", "note")
        for buf, pw, ph in panels:
            wd = min(TEXT_W, 14.5 * cm)
            story.append(KeepTogether([Image(buf, width=wd, height=wd * ph / pw),
                                       Spacer(1, 6)]))
    a, b, v, ranked = item_best
    top_item = [(i, j) for (i, j), _ in ranked.items()][:3]
    P(f"<b>Interpretation, item level.</b> The strongest Spearman correlation is "
      f"between {a} and {b} ({f4(v)}): products that are long also tend to be wide. "
      f"The next strongest pairs are "
      + ", ".join(f"{i} and {j} ({f4(item_sp.loc[i, j])})" for i, j in top_item[1:3])
      + f". Price and freight have a moderate correlation ({f4(sp_pf)}). "
        "<font name='Courier' size='9'>product_photos_qty</font> is close to zero "
        "for every pair. Some pairs differ noticeably between the two methods; for "
        f"example price and weight have Spearman {f4(item_sp.loc['price', 'product_weight_g'])} "
        f"but Pearson {f4(item_pe.loc['price', 'product_weight_g'])}. This is "
        "consistent with skewed data and extreme values, which affect Pearson more "
        "than Spearman.")
    a2, b2, v2, _ = order_best
    P(f"<b>Interpretation, order level.</b> The strongest correlation is between "
      f"{a2} and {b2} (Spearman {f4(v2)}, Pearson "
      f"{f4(ord_pe.loc['items_price', 'total_payment'])}). This is expected: "
      "Section 11.1 shows that for most orders the total payment equals item prices "
      "plus freight. The correlation therefore reflects how order totals are made up. "
      "It is not evidence that item prices cause payments in any other sense, and "
      "it does not show item-level payments or refunds. The relationship between "
      f"the number of item lines and the other measures is weak ({f4(ord_sp.loc['item_lines', 'items_price'])} "
      "with the sum of prices).")

    # ================= 14 KEY FINDINGS ===============================
    H1("14. Key findings and observations")
    rows = [
        ["Orders in the data", n(total_orders), "01_dataset_overview.csv"],
        ["Delivered orders", f"{n(deliv['orders'])} ({pc(deliv['pct_of_orders'])})", "05_order_status.csv"],
        ["Busiest month", f"{month_name(peak['month'])} ({n(peak['orders'])} orders)", "06_monthly_orders.csv"],
        ["September 2018", f"{n(sep['orders'])} orders (15 canceled, 1 shipped); cause unknown", "06_monthly_orders.csv; raw-data check"],
        ["October 2018", f"{n(octo['orders'])} orders; data ends {end_date}; reason unknown", "06_monthly_orders.csv"],
        ["Top category by distinct orders", f"{top_cat['category']} ({n(top_cat['distinct_orders'])})", "07_category_analysis.csv"],
        ["Top state by state-level unique customers", f"{top_state['customer_state']} ({n(top_state['unique_customers'])})", "08_customers_by_state.csv"],
        ["customer_unique_id values in more than one state", n(overlap["customers_in_more_than_one_state"]), "08b_customer_state_overlap.csv"],
        ["Most frequent payment type", f"{top_pay['payment_type']} ({pc(top_pay['pct_of_payment_rows'])} of payment rows)", "09_payment_types.csv"],
        ["Median item price", f2(price["50%"]), "12_price_freight_statistics.csv"],
        ["Median freight value", f2(freight["50%"]), "12_price_freight_statistics.csv"],
        ["Strongest item-level Spearman", f"{a} vs {b} ({f4(v)})", "14_corr_item_spearman.csv"],
        ["Strongest order-level Spearman", f"{a2} vs {b2} ({f4(v2)})", "14_corr_order_spearman.csv"],
    ]
    table("Key findings and the files they come from", ["Finding", "Value", "Source"],
          rows, [5.6, 6.2, 4.8], "lll")
    bullets([
        f"The data is dominated by delivered orders ({pc(deliv['pct_of_orders'])}). "
        "Other statuses are small, and none of them is a return.",
        "Order volume grows through 2017 and stays high in the first eight months of "
        "2018. September and October 2018 contain almost no orders, and the cause is "
        "unknown.",
        "A few categories appear in many orders, and the category ranking differs "
        "depending on whether distinct products, order-item records, distinct orders "
        "or total product line value is used.",
        f"Customers are concentrated in a few states. The state counts overlap "
        f"because {n(overlap['customers_in_more_than_one_state'])} customer_unique_id "
        "values appear in more than one state.",
        f"Credit card is the dominant payment type ({pc(top_pay['pct_of_payment_rows'])} "
        "of payment rows). Payments are order-level.",
        "Item price and freight are strongly right-skewed, so medians describe "
        "typical values better than means.",
        "Correlations show association only. They do not establish causation.",
    ])

    # ================= 15 LIMITATIONS ================================
    H1("15. Limitations and data-quality considerations")
    bullets([
        "<b>No returns or refunds.</b> Olist contains no return records, refund "
        "records, return reasons or return statuses. This EDA describes orders, "
        "items, products, customers and payments only.",
        "<b>Cancellations are not returns.</b> Canceled and unavailable orders are "
        "orders that did not complete.",
        "<b>No cost data.</b> Profit cannot be calculated. Product line value is a "
        "sum of item prices, not revenue or profit.",
        "<b>No quantity column.</b> Order-item lines are counted, not units.",
        "<b>Payments are order-level.</b> Item-level payment amounts do not exist in "
        "the data, and payment values are not refund amounts.",
        f"<b>Overlapping state counts.</b> {n(overlap['customers_in_more_than_one_state'])} "
        "customer_unique_id values appear in more than one state.",
        "<b>September 2018.</b> Only 16 orders (15 canceled, 1 shipped) exist for "
        "this month. The cause is unknown.",
        f"<b>October 2018 and the first month.</b> October 2018 has only "
        f"{n(octo['orders'])} orders and the data ends on {end_date}. The reason "
        f"for the low count is unknown. {month_name(monthly['month'].iloc[0])} may "
        "also be a partial month.",
        "<b>Missing values.</b> Missing order dates and missing product attributes "
        "were kept, not filled in. 623 products have no English category name.",
        "<b>Flagged date anomalies.</b> The cleaning stage flagged 189 orders whose "
        "dates are not in the expected order. They were kept in the data and are "
        "not analysed here.",
        "<b>Descriptive analysis only.</b> Correlations show association, not "
        "causation. Percentage changes over very small monthly baselines are not "
        "meaningful.",
        "<b>Currency.</b> Monetary values are shown as recorded, without a currency "
        "symbol or conversion.",
        "<b>SQL scope.</b> The SQL analysis was performed in SQLite. Oracle SQL "
        "versions have not been executed.",
    ])

    # ================= 16 CONCLUSION =================================
    H1("16. Conclusion")
    P(f"The cleaned Olist data passed {n((integ['result'] == 'PASS').sum())} integrity "
      f"checks with no failures, and {n((ref['result'] == 'MATCH').sum())} of "
      f"{n(len(ref))} comparisons with the earlier reports match. The EDA shows a "
      f"data set of {n(total_orders)} orders dominated by delivered orders, with "
      "order volume that grows through 2017, a small number of large product "
      "categories, customers concentrated in a few states, mostly credit-card "
      "payments, and right-skewed prices and freight values.")
    P("The data also has clear limits. It contains no returns, refunds, return "
      "reasons, quantities or product costs, and its payments are recorded per "
      "order. The returns and refunds analysis in the later stages will therefore "
      "use a separate, clearly labelled <b>synthetic</b> layer on top of these real "
      "orders, and it must respect the limits listed in Section 15.")

    # ================= 17 REFERENCES =================================
    H1("17. References")
    refs = [
        "Olist (2018). <i>Brazilian E-Commerce Public Dataset by Olist</i> [Data set]. "
        "Kaggle. https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce. "
        "Licence: CC BY-NC-SA 4.0.",
        "McKinney, W. (2010). Data structures for statistical computing in Python. "
        "<i>Proceedings of the 9th Python in Science Conference</i>, 56-61. "
        "(pandas: https://pandas.pydata.org)",
        "Harris, C. R. et al. (2020). Array programming with NumPy. <i>Nature</i>, "
        "585, 357-362.",
        "Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. <i>Computing in "
        "Science and Engineering</i>, 9(3), 90-95.",
        "Waskom, M. L. (2021). seaborn: statistical data visualization. <i>Journal of "
        "Open Source Software</i>, 6(60), 3021.",
        "Kluyver, T. et al. (2016). Jupyter Notebooks - a publishing format for "
        "reproducible computational workflows. <i>Positioning and Power in Academic "
        "Publishing</i>, 87-90.",
        "SQLite Consortium (n.d.). <i>SQLite documentation</i>. "
        "https://www.sqlite.org/docs.html.",
        "ReportLab (n.d.). <i>ReportLab PDF Toolkit documentation</i>. "
        "https://docs.reportlab.com.",
        f"Mall, A. (2026). <i>Product Returns and Refund Analysis</i> [Project "
        f"repository]. GitHub. {REPO_URL}.",
    ]
    ref_style = ParagraphStyle("ref", parent=S["body"], leftIndent=26,
                               bulletIndent=0, spaceAfter=5)
    story.append(KeepTogether([
        Paragraph(t, ref_style, bulletText=f"[{i}]") for i, t in enumerate(refs, 1)]))


# ----------------------------------------------------------------------
# 8. Cross-check of calculated numbers against verified findings
# ----------------------------------------------------------------------
def check_verified(r):
    status, monthly, cats = r["status"], r["monthly"], r["cats"]
    states, pay, pf = r["states"], r["pay"], r["pf"]
    known = cats[cats["category"] != UNKNOWN].sort_values("distinct_orders", ascending=False)
    deliv = status[status["order_status"] == "delivered"].iloc[0]
    peak = monthly.loc[monthly["orders"].idxmax()]
    top_state = states.sort_values("unique_customers", ascending=False).iloc[0]

    def strongest_value(m):
        import numpy as np
        above = np.triu(np.ones(m.shape, dtype=bool), k=1)
        return float(m.where(above).stack().dropna().abs().max())

    calc = {
        "total orders": int(r["overview"].loc[r["overview"]["table"] == "orders", "rows"].iloc[0]),
        "delivered orders": int(deliv["orders"]),
        "delivered share %": float(deliv["pct_of_orders"]),
        "busiest month": str(peak["month"]),
        "orders in busiest month": int(peak["orders"]),
        "orders in 2018-09": int(monthly.loc[monthly["month"] == "2018-09", "orders"].iloc[0]),
        "top category by distinct orders": str(known.iloc[0]["category"]),
        "top category distinct orders": int(known.iloc[0]["distinct_orders"]),
        "top state": str(top_state["customer_state"]),
        "top state unique customers": int(top_state["unique_customers"]),
        "customer_unique_id in several states": int(r["overlap"]["customers_in_more_than_one_state"]),
        "top payment type": str(pay.iloc[0]["payment_type"]),
        "credit_card share %": float(pay.iloc[0]["pct_of_payment_rows"]),
        "median item price": round(float(pf.loc["price", "50%"]), 2),
        "median freight": round(float(pf.loc["freight_value", "50%"]), 2),
        "item-level strongest Spearman": round(strongest_value(r["item_spearman"]), 4),
        "order-level strongest Spearman": round(strongest_value(r["order_spearman"]), 4),
    }
    problems = 0
    print("\nCross-check against the verified findings:")
    for name, expected in VERIFIED.items():
        got = calc[name]
        same = (abs(got - expected) < 0.006) if isinstance(expected, float) else got == expected
        print(f"  {'OK      ' if same else 'MISMATCH'}  {name}: verified={expected}  calculated={got}")
        problems += 0 if same else 1
    return problems


# ----------------------------------------------------------------------
# 9. Main
# ----------------------------------------------------------------------
def main():
    try:
        results = load_results()
    except (FileNotFoundError, ValueError) as error:
        print(f"ERROR: {error}")
        print("Run src/eda_analysis.py from the project root first.")
        return 1

    problems = check_verified(results)
    build_story(results)

    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = ReportDoc(str(PDF_PATH))
    doc.multiBuild(story)       # two passes, so the contents page gets page numbers
    print(f"\nSaved: {PDF_PATH}")
    print(f"Tables: {counters['table']}, figures: {counters['figure']}")
    if counters["figure"] != 13:
        print("WARNING: expected 13 figures")
        return 1
    if problems:
        print(f"WARNING: {problems} calculated value(s) differ from the verified findings")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
