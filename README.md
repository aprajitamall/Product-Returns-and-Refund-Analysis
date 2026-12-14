# Product Returns and Refund Analysis

## 1. Project Overview

Product Returns and Refund Analysis is a data analytics project focused on understanding product return patterns, refund processing, return reasons, and potential business insights using the Olist e-commerce dataset.

The project combines data cleaning, exploratory data analysis, SQL analysis, synthetic return/refund scenario modelling, and interactive dashboards.

## 2. Project Objectives

- Analyse e-commerce orders and product information.
- Study return patterns across products and categories.
- Examine return reasons and return outcomes.
- Analyse refund processing statuses and amounts.
- Compare Low, Base, and High return scenarios.
- Present findings through interactive dashboards.

## 3. Dataset

The project uses the Olist Brazilian E-Commerce Public Dataset, covering historical e-commerce activity from 2016 to 2018.

The original dataset contains order, customer, product, payment, seller, and delivery information.

**Important data limitation:** The original Olist dataset does not directly provide actual product return records, refund transactions, or verified return reasons. Therefore, synthetic return and refund records were generated for analytical scenario modelling.

Synthetic records must not be interpreted as actual historical customer returns or refunds.

## 4. Technology Stack

- Python
- Pandas and NumPy
- Matplotlib and Seaborn
- Plotly
- Streamlit
- SQL and SQLite
- Microsoft Excel
- Microsoft Power BI
- Git and GitHub

## 5. Project Structure

```text
Product-Returns-and-Refund-Analysis/
│
├── config/
├── data/
├── diagrams/
├── docs/
├── notebook/
├── reports/
│   ├── eda_outputs/
│   ├── p10/
│   ├── Product_Returns_Refund_Analysis.pbix
│   └── Product_Returns_Refund_Analysis.xlsx
│
├── sql/
├── src/
├── visualizations/
├── app.py
├── requirements.txt
├── .gitignore
└── README.md
```

## 6. Analysis and Methodology

The project follows these major stages:

1. Project definition and requirement analysis.
2. Dataset research and selection.
3. Data cleaning and preprocessing.
4. Database schema design.
5. SQL-based data analysis.
6. Exploratory Data Analysis (EDA).
7. Synthetic return and refund data generation.
8. Scenario-based analysis using Low, Base, and High assumptions.
9. Interactive dashboard development.
10. Final testing and documentation.

### Synthetic Scenario Assumptions

| Scenario | Assumed Return Rate |
|---|---:|
| Low | 3% |
| Base | 6% |
| High | 10% |

These percentages are modelling assumptions, not actual return rates reported by Olist.

## 7. Dashboards

### Power BI Dashboard

File: `reports/Product_Returns_Refund_Analysis.pbix`

The Power BI report includes:
- Executive Overview
- Scenario Comparison
- Return Analysis
- Refund Analysis
- Return and refund KPIs
- Scenario-based filtering

### Excel Dashboard

File: `reports/Product_Returns_Refund_Analysis.xlsx`

The Excel dashboard includes:
- Return Outcomes Distribution
- Returns by Reason
- Monthly Returns Trend
- Refund Transaction Status
- Return Records by Scenario
- KPI summaries

## 8. Streamlit Application

The project includes a Streamlit application in `app.py`.

To run the application:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 9. Documentation

The `docs/` directory contains project documentation, including:

- Project Definition
- Project Synopsis
- Software Requirements Specification
- Dataset Research
- Data Dictionary
- Data Cleaning Report
- Database Schema Design Report
- SQL Analysis Report
- Exploratory Data Analysis Report
- Synthetic Returns and Refunds Methodology

## 10. Important Limitations

- Return and refund records are synthetic, not actual Olist transaction records.
- Scenario rates are assumptions used for analysis.
- Cancelled orders are not treated as product returns.
- Actual business profit or loss cannot be calculated reliably because complete product cost data is unavailable.
- Refund attempts and processed refund transactions represent different stages of the refund workflow.

## 11. Expected Outcomes

The project demonstrates how data analytics can be used to:
- Identify return patterns.
- Understand return reasons and outcomes.
- Examine refund processing performance.
- Compare different return-rate scenarios.
- Communicate analytical insights through dashboards.

## 12. Repository

GitHub: https://github.com/aprajitamall/Product-Returns-and-Refund-Analysis

---

**Project:** Product Returns and Refund Analysis  
**Domain:** Data Analytics  
**Tools:** Python, SQL, Excel, Power BI, Streamlit
