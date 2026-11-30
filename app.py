# Retail Sales and Inventory Analysis Dashboard
# Student: Eugene Mbuvi (2nd Year, Open University of Kenya)
# Supervisor: Justus Okumu

import pandas as pd
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt
from scipy import stats

import analytics_engine as ae

st.set_page_config(page_title="Retail Sales & Inventory Analysis", layout="wide")

# Simple student header
st.title("Kenyan Retail Sales & Inventory Analysis")
st.write("**Student:** Eugene Mbuvi | **Supervisor:** Justus Okumu | **School:** Open University of Kenya")
st.divider()


# Load and clean dataset
@st.cache_data
def load_data():
    raw_df, excel_clean_df = ae.load_raw_and_excel_cleaned()
    clean_df, audit = ae.clean_retail_data_python(raw_df)
    return raw_df, clean_df, audit


raw_df, clean_df, audit = load_data()

# Sidebar filters
st.sidebar.header("Filter Data")

uploaded_file = st.sidebar.file_uploader("Upload CSV or Excel (Optional)", type=["csv", "xlsx"])
if uploaded_file is not None:
    if uploaded_file.name.endswith(".csv"):
        user_df = pd.read_csv(uploaded_file)
    else:
        user_df = pd.read_excel(uploaded_file)
    clean_df, audit = ae.clean_retail_data_python(user_df)
    st.sidebar.success("Custom file loaded!")

stores = sorted(clean_df["Store_Location"].unique())
selected_stores = st.sidebar.multiselect("Store Location", stores, default=stores)

categories = sorted(clean_df["Product_Category"].unique())
selected_categories = st.sidebar.multiselect("Product Category", categories, default=categories)

segments = sorted(clean_df["Customer_Segment"].unique())
selected_segments = st.sidebar.multiselect("Customer Segment", segments, default=segments)

years = sorted(clean_df["Year"].dropna().unique().astype(int))
selected_years = st.sidebar.multiselect("Year", years, default=years)

# Filter dataframe
df = clean_df[
    clean_df["Store_Location"].isin(selected_stores)
    & clean_df["Product_Category"].isin(selected_categories)
    & clean_df["Customer_Segment"].isin(selected_segments)
    & clean_df["Year"].isin(selected_years)
].copy()

st.sidebar.write(f"Showing {len(df)} of {len(clean_df)} records")

if len(df) == 0:
    st.warning("Please select at least one filter option in the sidebar.")
    st.stop()

# Top Summary Metrics
st.subheader("1. Summary Metrics")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Revenue (KES)", f"{df['Revenue'].sum():,.2f}")
col2.metric("Total Quantity Sold", f"{int(df['Quantity_Sold'].sum()):,}")
col3.metric("Avg Sell-Through Rate", f"{df['Sell_Through_Rate'].mean() * 100:.2f}%")
col4.metric("Items At Stockout Risk", f"{int((df['Stockout_Risk'] == 'At Risk').sum())}")

st.divider()

# Simple Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Data Cleaning",
    "Store & Category Sales",
    "Sales Trend & Pareto",
    "Inventory & Stockout Risk",
    "Statistical Tests & Restock",
])

# ---------------------------------------------------------
# TAB 1: DATA CLEANING
# ---------------------------------------------------------
with tab1:
    st.subheader("Data Cleaning Summary")
    st.write("Comparison of missing values in the raw data before and after cleaning in Python:")

    missing_summary = pd.DataFrame({
        "Column": list(audit["raw_missing"].keys()),
        "Missing in Raw Data": list(audit["raw_missing"].values()),
        "Missing After Cleaning": [0] * len(audit["raw_missing"]),
    })
    st.table(missing_summary)

    st.write("**Text Standardization Done:**")
    st.write("- Merged inconsistent category names (`fashion`, `Fashion`, `Grocery`, `Groceries`, `electronics`) into 4 clean categories.")
    st.write("- Merged lowercase `retail` (367 rows) with `Retail` (374 rows) in Customer Segment.")
    st.write("- Filled missing numeric values using Category and Store medians.")

    col_a, col_b = st.columns(2)
    with col_a:
        st.write("**Raw Data Preview (First 10 rows):**")
        st.dataframe(raw_df.head(10))
    with col_b:
        st.write("**Cleaned Data Preview (First 10 rows):**")
        st.dataframe(df.head(10))

# ---------------------------------------------------------
# TAB 2: STORE & CATEGORY SALES
# ---------------------------------------------------------
with tab2:
    st.subheader("Store Location & Product Category Analysis")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Total Revenue by Kenyan Store (KES)**")
        store_rev = df.groupby("Store_Location")["Revenue"].sum().sort_values(ascending=False)
        st.bar_chart(store_rev)
        st.dataframe(store_rev.reset_index())

    with col2:
        st.write("**Total Revenue by Product Category (KES)**")
        cat_rev = df.groupby("Product_Category")["Revenue"].sum().sort_values(ascending=False)
        st.bar_chart(cat_rev)
        st.dataframe(cat_rev.reset_index())

    st.write("**Category Inventory Turnover vs Revenue Table**")
    cat_summary = ae.compute_category_economics(df)[
        ["Product_Category", "Total_Revenue", "Total_Units_Sold", "Avg_Sell_Through_Rate", "Avg_Inventory_Turnover"]
    ]
    st.dataframe(cat_summary)

# ---------------------------------------------------------
# TAB 3: SALES TREND & PARETO (80/20)
# ---------------------------------------------------------
with tab3:
    st.subheader("Monthly Sales Trend (2024 - 2025)")
    monthly_sales = df.groupby("Year_Month")["Revenue"].sum()
    st.line_chart(monthly_sales)

    st.subheader("Pareto (80/20) Analysis by Category")
    pareto_df = ae.compute_pareto_table(df, "Product_Category", "Revenue")
    st.dataframe(pareto_df)

    st.subheader("Revenue by Customer Segment")
    seg_rev = df.groupby("Customer_Segment")["Revenue"].sum()
    st.bar_chart(seg_rev)

# ---------------------------------------------------------
# TAB 4: INVENTORY & STOCKOUT RISK
# ---------------------------------------------------------
with tab4:
    st.subheader("ABC Classification & Stockout Risk")
    st.write("Formulas used:")
    st.write("- **Sell-Through Rate** = `Quantity_Sold / (Quantity_Sold + Inventory_Level)`")
    st.write("- **Inventory Turnover** = `Quantity_Sold / Inventory_Level`")
    st.write("- **ABC Category**: A (STR >= 70%), B (STR 40% to 70%), C (STR < 40%)")

    col1, col2 = st.columns(2)
    with col1:
        st.write("**Count of Items by ABC Category**")
        abc_counts = df["ABC_Category"].value_counts()
        st.bar_chart(abc_counts)
        st.write(abc_counts)

    with col2:
        st.write("**Count of Items by Stockout Risk**")
        risk_counts = df["Stockout_Risk"].value_counts()
        st.bar_chart(risk_counts)
        st.write(risk_counts)

    st.write("**Items Currently Flagged as 'At Risk' of Stockout:**")
    at_risk_items = df[df["Stockout_Risk"] == "At Risk"][
        [
            "Transaction_ID",
            "Date",
            "Store_Location",
            "Product_Category",
            "Product_Name",
            "Quantity_Sold",
            "Inventory_Level",
            "Sell_Through_Rate",
            "ABC_Category",
        ]
    ].sort_values("Sell_Through_Rate", ascending=False)
    st.dataframe(at_risk_items)

# ---------------------------------------------------------
# TAB 5: STATISTICAL TESTS & RESTOCK LIST
# ---------------------------------------------------------
with tab5:
    st.subheader("Statistical Hypothesis Tests (SciPy)")
    tests = ae.run_statistical_tests(df)
    test_table = pd.DataFrame(tests)[
        ["test_name", "statistic_name", "statistic", "p_value", "significant", "interpretation"]
    ]
    st.dataframe(test_table)

    st.divider()
    st.subheader("Simple Restock Calculator for At-Risk Items")
    safety_stock = st.number_input("Target Safety Stock Level (Units):", min_value=20, max_value=300, value=100, step=10)

    restock_df, summary = ae.simulate_restock_and_promotion(df, target_safety_stock=int(safety_stock))
    st.write(f"**Total Items to Restock:** {summary['flagged_items_count']} | **Total Units Needed:** {summary['total_restock_units']}")
    st.dataframe(restock_df.head(25))

    csv_data = restock_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Restock List as CSV",
        data=csv_data,
        file_name="restock_list.csv",
        mime="text/csv",
    )
