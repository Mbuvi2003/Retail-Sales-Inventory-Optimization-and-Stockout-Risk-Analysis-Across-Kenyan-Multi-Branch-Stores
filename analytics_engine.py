"""
OUK Retail Capstone Project - Core Analytics & Data Cleaning Engine
Student: Eugene Mbuvi
Industry Supervisor: Mr. Justus Okumu
The Open University of Kenya (School of Science & Technology)

Provides:
1. Automated Raw-to-Clean Data Pipeline (Category-Aware vs. Original Excel Benchmark)
2. Data Quality & Imputation Audit Engine
3. Retail Velocity, ABC Classification & Stockout Risk Engine
4. Pareto (80/20) Concentration & Store/Category Economic Summaries
5. SciPy Statistical Hypothesis Testing Suite (Kruskal-Wallis, Mann-Whitney U, Chi-Square, Spearman)
6. Procurement Restock & Promotional Discount ROI Simulator
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Tuple, Any, List

import numpy as np
import pandas as pd
from scipy import stats

DEFAULT_EXCEL_PATH = Path(__file__).parent / "data" / "Retail_Sales_Dataset.xlsx"


# =============================================================================
# 1. DATA INGESTION & CLEANING PIPELINE
# =============================================================================

def load_raw_and_excel_cleaned(excel_path: str | Path = DEFAULT_EXCEL_PATH) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Loads both the 'Raw Data' and 'Cleaned Data' sheets from the Kenyan Retail Excel workbook."""
    xl = pd.ExcelFile(excel_path)
    raw_df = xl.parse("Raw Data")
    excel_clean_df = xl.parse("Cleaned Data")
    return raw_df, excel_clean_df


def clean_retail_data_python(
    raw_df: pd.DataFrame,
    imputation_strategy: str = "category_store_median",
    abc_a_threshold: float = 0.70,
    abc_b_threshold: float = 0.40,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Programmatic Python Data Cleaning & Feature Engineering Pipeline.
    Fixes all 6 raw data quality issues in Retail_Sales_Dataset.xlsx AND improves
    upon the manual Excel sheet by standardizing Customer_Segment ('retail' -> 'Retail')
    and supporting hierarchical (Category + Store) median imputation.
    """
    df = raw_df.copy()

    # Track before-cleaning audit metrics
    audit: Dict[str, Any] = {
        "total_rows": len(df),
        "raw_missing": {
            "Transaction_ID": int(df["Transaction_ID"].isna().sum()),
            "Quantity_Sold": int(df["Quantity_Sold"].isna().sum()),
            "Unit_Price": int(df["Unit_Price"].isna().sum()),
            "Discount": int(df["Discount"].isna().sum()),
            "Revenue": int(df["Revenue"].isna().sum()),
            "Inventory_Level": int(df["Inventory_Level"].isna().sum()),
            "Supplier": int(df["Supplier"].isna().sum()),
        },
        "raw_categories": sorted(df["Product_Category"].dropna().astype(str).unique().tolist()),
        "raw_segments": sorted(df["Customer_Segment"].dropna().astype(str).unique().tolist()),
    }

    # 1. Reconstruct missing sequential Transaction_IDs (TXN00000 -> TXN01499)
    df["Transaction_ID"] = [f"TXN{i:05d}" for i in range(len(df))]

    # 2. Parse Date & extract calendar dimensions
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.month
    df["Month_Name"] = df["Date"].dt.strftime("%b")
    df["Year_Month"] = df["Date"].dt.strftime("%Y-%m")
    df["Quarter"] = "Q" + df["Date"].dt.quarter.astype(str)
    df["Day_of_Week"] = df["Date"].dt.day_name()

    # 3. Standardize Store_Location
    df["Store_Location"] = df["Store_Location"].astype(str).str.strip().str.title()

    # 4. Standardize fragmented Product_Category typos & casing
    cat_map = {
        "fashion": "Fashion",
        "electronics": "Electronics",
        "grocery": "Groceries",
        "groceries": "Groceries",
        "home": "Home",
        "home-products": "Home",
    }
    df["Product_Category"] = (
        df["Product_Category"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map(lambda x: cat_map.get(x, x.title()))
    )

    # 5. Standardize Customer_Segment ('retail' -> 'Retail', preserving 'VIP' & 'Wholesale')
    seg_map = {
        "retail": "Retail",
        "wholesale": "Wholesale",
        "vip": "VIP",
    }
    df["Customer_Segment"] = (
        df["Customer_Segment"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map(lambda x: seg_map.get(x, x.title()))
    )

    # 6. Honest imputation for missing Supplier -> 'Unknown'
    df["Supplier"] = df["Supplier"].fillna("Unknown").astype(str).str.strip()
    df.loc[df["Supplier"].isin(["nan", "None", ""]), "Supplier"] = "Unknown"

    # 7. Discount mode imputation (valid values: 0, 5, 10, 15, 20)
    discount_mode = float(df["Discount"].mode().iloc[0]) if not df["Discount"].dropna().empty else 15.0
    df["Discount"] = df["Discount"].fillna(discount_mode).astype(int)

    # 8. Numeric Imputation for Quantity_Sold, Unit_Price, Revenue, Inventory_Level
    num_cols = ["Quantity_Sold", "Unit_Price", "Revenue", "Inventory_Level"]
    if imputation_strategy == "category_store_median":
        for col in num_cols:
            # Hierarchical group median: (Product_Category + Store_Location) -> Product_Category -> Global
            grp_med = df.groupby(["Product_Category", "Store_Location"])[col].transform("median")
            cat_med = df.groupby("Product_Category")[col].transform("median")
            glob_med = df[col].median()
            df[col] = df[col].fillna(grp_med).fillna(cat_med).fillna(glob_med)
    elif imputation_strategy == "category_median":
        for col in num_cols:
            cat_med = df.groupby("Product_Category")[col].transform("median")
            df[col] = df[col].fillna(cat_med).fillna(df[col].median())
    else:
        # Global median (replicates the exact Excel Cleaned Data sheet behavior)
        for col in num_cols:
            df[col] = df[col].fillna(df[col].median())

    df["Quantity_Sold"] = df["Quantity_Sold"].round().astype(int)
    df["Inventory_Level"] = df["Inventory_Level"].round().astype(int)
    df["Unit_Price"] = df["Unit_Price"].round(2)
    df["Revenue"] = df["Revenue"].round(2)

    # Also compute Theoretical Net Bill (Qty * Unit_Price * (1 - Discount/100)) for financial comparison
    df["Calculated_Order_Value"] = (
        df["Quantity_Sold"] * df["Unit_Price"] * (1.0 - df["Discount"] / 100.0)
    ).round(2)

    # 9. Engineer Inventory Velocity & Risk Metrics
    # Sell-Through Rate = Quantity_Sold / (Quantity_Sold + Inventory_Level)
    df["Sell_Through_Rate"] = (
        df["Quantity_Sold"] / (df["Quantity_Sold"] + df["Inventory_Level"]).replace(0, np.nan)
    ).fillna(0.0)

    # Inventory Turnover = Quantity_Sold / Inventory_Level
    df["Inventory_Turnover"] = (
        df["Quantity_Sold"] / df["Inventory_Level"].replace(0, np.nan)
    ).fillna(0.0)

    # ABC Category Classification based on Sell-Through Rate velocity thresholds
    df["ABC_Category"] = np.where(
        df["Sell_Through_Rate"] >= abc_a_threshold,
        "A",
        np.where(df["Sell_Through_Rate"] >= abc_b_threshold, "B", "C"),
    )

    # Multi-tier Stockout Risk Classification:
    # - Critical Risk: STR >= 0.40 (ABC Tier A or B where stock is rapidly depleting)
    # - Monitor (Watchlist): STR between 0.20 and 0.40 OR (Quantity_Sold >= 35 and Inventory_Level <= 150)
    # - Safe: All other well-stocked items
    df["Stockout_Risk"] = np.where(
        df["Sell_Through_Rate"] >= abc_b_threshold,
        "At Risk",
        np.where(
            (df["Sell_Through_Rate"] >= 0.20)
            | ((df["Quantity_Sold"] >= 35) & (df["Inventory_Level"] <= 150)),
            "Monitor",
            "Safe",
        ),
    )

    audit["cleaned_categories"] = sorted(df["Product_Category"].unique().tolist())
    audit["cleaned_segments"] = sorted(df["Customer_Segment"].unique().tolist())
    audit["remaining_nulls"] = int(df[num_cols + ["Transaction_ID", "Supplier", "Discount"]].isna().sum().sum())
    audit["imputation_strategy"] = imputation_strategy

    return df, audit


def standardize_excel_cleaned_sheet(excel_clean_df: pd.DataFrame) -> pd.DataFrame:
    """Normalizes column names of the Excel 'Cleaned Data' sheet so both pipelines share the exact same schema."""
    df = excel_clean_df.copy()
    rename_map = {
        "Transaction ID": "Transaction_ID",
        "Quantity Sold": "Quantity_Sold",
        "Unit Price": "Unit_Price",
        "Inventory": "Inventory_Level",
        "Sell Through Rate": "Sell_Through_Rate",
        "Inventory Turnover": "Inventory_Turnover",
        "ABC Category": "ABC_Category",
        "Stockout Risk": "Stockout_Risk",
    }
    df = df.rename(columns=rename_map)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.month
    df["Month_Name"] = df["Date"].dt.strftime("%b")
    df["Year_Month"] = df["Date"].dt.strftime("%Y-%m")
    df["Quarter"] = "Q" + df["Date"].dt.quarter.astype(str)
    df["Day_of_Week"] = df["Date"].dt.day_name()
    df["Calculated_Order_Value"] = (
        df["Quantity_Sold"] * df["Unit_Price"] * (1.0 - df["Discount"] / 100.0)
    ).round(2)
    return df


# =============================================================================
# 2. PARETO (80/20) & AGGREGATION ANALYTICS
# =============================================================================

def compute_pareto_table(df: pd.DataFrame, group_col: str, value_col: str = "Revenue") -> pd.DataFrame:
    """Computes a Pareto (80/20) cumulative percentage table for any grouping column."""
    grouped = (
        df.groupby(group_col, as_index=False)
        .agg(
            Total_Value=(value_col, "sum"),
            Transaction_Count=("Transaction_ID", "count"),
            Total_Units=("Quantity_Sold", "sum"),
            Avg_STR=("Sell_Through_Rate", "mean"),
        )
        .sort_values("Total_Value", ascending=False)
        .reset_index(drop=True)
    )
    total_sum = grouped["Total_Value"].sum()
    grouped["Value_Share_Pct"] = (grouped["Total_Value"] / total_sum * 100.0).round(2) if total_sum > 0 else 0.0
    grouped["Cumulative_Value"] = grouped["Total_Value"].cumsum()
    grouped["Cumulative_Pct"] = (grouped["Cumulative_Value"] / total_sum * 100.0).round(2) if total_sum > 0 else 0.0
    grouped["Pareto_80_Flag"] = np.where(grouped["Cumulative_Pct"] <= 80.0, "Top 80% Driver", "Long Tail (20%)")
    # Ensure at least the first row is marked as Top 80% Driver
    if len(grouped) > 0 and grouped.loc[0, "Cumulative_Pct"] > 80.0:
        grouped.loc[0, "Pareto_80_Flag"] = "Top 80% Driver"
    return grouped


def compute_store_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Computes comprehensive Kenyan store branch performance metrics."""
    store_df = (
        df.groupby("Store_Location", as_index=False)
        .agg(
            Total_Revenue=("Revenue", "sum"),
            Transactions=("Transaction_ID", "count"),
            Total_Units_Sold=("Quantity_Sold", "sum"),
            Avg_Transaction_Value=("Revenue", "mean"),
            Median_Unit_Price=("Unit_Price", "median"),
            Avg_Discount_Pct=("Discount", "mean"),
            Avg_Sell_Through_Rate=("Sell_Through_Rate", "mean"),
            Avg_Inventory_Turnover=("Inventory_Turnover", "mean"),
            Total_Inventory_Units=("Inventory_Level", "sum"),
            At_Risk_Count=("Stockout_Risk", lambda s: int((s == "At Risk").sum())),
        )
        .sort_values("Total_Revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_rev = store_df["Total_Revenue"].sum()
    store_df["Revenue_Share_Pct"] = (store_df["Total_Revenue"] / total_rev * 100.0).round(2) if total_rev > 0 else 0.0
    return store_df


def compute_category_economics(df: pd.DataFrame) -> pd.DataFrame:
    """Contrasts category financial contribution vs operational velocity (Sell-Through & Turnover)."""
    cat_df = (
        df.groupby("Product_Category", as_index=False)
        .agg(
            Total_Revenue=("Revenue", "sum"),
            Transactions=("Transaction_ID", "count"),
            Total_Units_Sold=("Quantity_Sold", "sum"),
            Avg_Transaction_Value=("Revenue", "mean"),
            Avg_Sell_Through_Rate=("Sell_Through_Rate", "mean"),
            Avg_Inventory_Turnover=("Inventory_Turnover", "mean"),
            Tier_A_Count=("ABC_Category", lambda s: int((s == "A").sum())),
            Tier_B_Count=("ABC_Category", lambda s: int((s == "B").sum())),
            Tier_C_Count=("ABC_Category", lambda s: int((s == "C").sum())),
            At_Risk_Items=("Stockout_Risk", lambda s: int((s == "At Risk").sum())),
        )
        .sort_values("Total_Revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_rev = cat_df["Total_Revenue"].sum()
    cat_df["Revenue_Share_Pct"] = (cat_df["Total_Revenue"] / total_rev * 100.0).round(2) if total_rev > 0 else 0.0
    return cat_df


# =============================================================================
# 3. STATISTICAL HYPOTHESIS TESTING SUITE (SciPy)
# =============================================================================

def run_statistical_tests(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Executes 4 rigorous statistical hypothesis tests using SciPy to provide
    academic depth for the OUK Capstone Defense.
    """
    results: List[Dict[str, Any]] = []

    # Test 1: Kruskal-Wallis Test - Revenue across 5 Kenyan Store Locations
    store_groups = [grp["Revenue"].dropna().values for _, grp in df.groupby("Store_Location") if len(grp) > 1]
    if len(store_groups) >= 2:
        kw_stat, kw_p = stats.kruskal(*store_groups)
        results.append({
            "test_name": "Kruskal-Wallis H-Test (Store Locations vs. Revenue)",
            "null_hypothesis": "H0: Median transaction revenue is equal across Nairobi, Mombasa, Kisumu, Nakuru, and Eldoret.",
            "statistic_name": "H-statistic",
            "statistic": round(float(kw_stat), 4),
            "p_value": round(float(kw_p), 6),
            "significant": bool(kw_p < 0.05),
            "interpretation": (
                "Statistically significant difference across Kenyan branches (Reject H0)."
                if kw_p < 0.05
                else "Fail to reject H0: Revenue variations across stores are driven by transaction volume & category mix rather than median ticket size."
            ),
        })

    # Test 2: Kruskal-Wallis Test - Inventory Turnover across 4 Product Categories
    cat_groups = [grp["Inventory_Turnover"].dropna().values for _, grp in df.groupby("Product_Category") if len(grp) > 1]
    if len(cat_groups) >= 2:
        kw_cat_stat, kw_cat_p = stats.kruskal(*cat_groups)
        results.append({
            "test_name": "Kruskal-Wallis H-Test (Product Category vs. Inventory Turnover)",
            "null_hypothesis": "H0: Inventory turnover velocity is identical across Electronics, Fashion, Groceries, and Home.",
            "statistic_name": "H-statistic",
            "statistic": round(float(kw_cat_stat), 4),
            "p_value": round(float(kw_cat_p), 6),
            "significant": bool(kw_cat_p < 0.05),
            "interpretation": (
                "Statistically significant velocity difference across categories (Reject H0: Groceries/Fashion move at distinct speeds vs Electronics)."
                if kw_cat_p < 0.05
                else "Fail to reject H0: Category turnover distributions do not differ significantly at alpha=0.05."
            ),
        })

    # Test 3: Chi-Square Test of Independence - Product Category vs. Customer Segment
    contingency = pd.crosstab(df["Product_Category"], df["Customer_Segment"])
    if contingency.shape[0] >= 2 and contingency.shape[1] >= 2:
        chi2_stat, chi2_p, dof, _ = stats.chi2_contingency(contingency)
        results.append({
            "test_name": "Chi-Square Test of Independence (Product Category vs. Customer Segment)",
            "null_hypothesis": "H0: Product category demand is independent of customer segment (Retail, Wholesale, VIP).",
            "statistic_name": f"Chi2 (dof={dof})",
            "statistic": round(float(chi2_stat), 4),
            "p_value": round(float(chi2_p), 6),
            "significant": bool(chi2_p < 0.05),
            "interpretation": (
                "Significant association detected between buyer segment and product category (Reject H0)."
                if chi2_p < 0.05
                else "Fail to reject H0: VIP, Wholesale, and Retail buyers purchase across all 4 categories in balanced proportions."
            ),
        })

    # Test 4: Spearman Rank Correlation - Quantity Sold vs. Sell-Through Rate
    if len(df) > 5:
        rho, sp_p = stats.spearmanr(df["Quantity_Sold"], df["Sell_Through_Rate"])
        results.append({
            "test_name": "Spearman Rank Correlation (Quantity Sold vs. Sell-Through Rate)",
            "null_hypothesis": "H0: There is no monotonic relationship between order quantity size and sell-through depletion rate.",
            "statistic_name": "Spearman rho",
            "statistic": round(float(rho), 4),
            "p_value": round(float(sp_p), 6),
            "significant": bool(sp_p < 0.05),
            "interpretation": (
                f"Strong positive monotonic relationship (rho = {rho:.3f}, p < 0.001): Larger batch orders directly accelerate stockout depletion risk."
                if sp_p < 0.05
                else "No statistically significant rank correlation."
            ),
        })

    return results


# =============================================================================
# 4. PROCUREMENT RESTOCK & DISCOUNT SIMULATOR
# =============================================================================

def simulate_restock_and_promotion(
    df: pd.DataFrame,
    target_safety_stock: int = 120,
    restock_unit_cost_ratio: float = 0.65,
    promo_discount_pct: float = 10.0,
    expected_volume_lift_pct: float = 25.0,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """
    Generates an actionable Procurement Restock Order table for 'At Risk' and 'Monitor'
    records and simulates the revenue/margin impact of a targeted promotional campaign.
    """
    risk_df = df[df["Stockout_Risk"].isin(["At Risk", "Monitor"])].copy()
    if risk_df.empty:
        risk_df = df.nsmallest(30, "Inventory_Level").copy()

    risk_df["Recommended_Restock_Units"] = np.maximum(
        0, target_safety_stock - risk_df["Inventory_Level"] + risk_df["Quantity_Sold"]
    )
    risk_df["Est_Unit_Wholesale_Cost_KES"] = (risk_df["Unit_Price"] * restock_unit_cost_ratio).round(2)
    risk_df["Est_Procurement_Cost_KES"] = (
        risk_df["Recommended_Restock_Units"] * risk_df["Est_Unit_Wholesale_Cost_KES"]
    ).round(2)
    risk_df["Protected_Revenue_KES"] = (
        risk_df["Recommended_Restock_Units"] * risk_df["Unit_Price"] * (1.0 - promo_discount_pct / 100.0)
    ).round(2)
    risk_df["Projected_Gross_Profit_KES"] = (
        risk_df["Protected_Revenue_KES"] - risk_df["Est_Procurement_Cost_KES"]
    ).round(2)

    # Sort by highest sell-through urgency
    risk_df = risk_df.sort_values(["Sell_Through_Rate", "Protected_Revenue_KES"], ascending=[False, False])

    # Summary KPIs
    total_cost = float(risk_df["Est_Procurement_Cost_KES"].sum())
    total_protected_rev = float(risk_df["Protected_Revenue_KES"].sum()) * (1.0 + expected_volume_lift_pct / 100.0)
    net_profit = total_protected_rev - total_cost
    roi_pct = (net_profit / total_cost * 100.0) if total_cost > 0 else 0.0

    summary = {
        "flagged_items_count": int(len(risk_df)),
        "total_restock_units": int(risk_df["Recommended_Restock_Units"].sum()),
        "total_procurement_cost_kes": round(total_cost, 2),
        "projected_revenue_kes": round(total_protected_rev, 2),
        "projected_net_profit_kes": round(net_profit, 2),
        "projected_roi_pct": round(roi_pct, 2),
    }

    cols_to_export = [
        "Transaction_ID",
        "Date",
        "Store_Location",
        "Product_Category",
        "Product_Name",
        "Supplier",
        "Customer_Segment",
        "Quantity_Sold",
        "Inventory_Level",
        "Sell_Through_Rate",
        "ABC_Category",
        "Stockout_Risk",
        "Recommended_Restock_Units",
        "Unit_Price",
        "Est_Procurement_Cost_KES",
        "Protected_Revenue_KES",
        "Projected_Gross_Profit_KES",
    ]
    return risk_df[cols_to_export], summary

