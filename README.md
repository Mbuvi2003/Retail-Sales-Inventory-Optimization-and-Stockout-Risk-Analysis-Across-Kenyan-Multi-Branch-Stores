# Retail Sales, Inventory Optimization, and Stockout Risk Analysis Across Kenyan Multi-Branch Stores

An end-to-end data analytics pipeline and interactive **Streamlit** decision-support dashboard built to help multi-branch retail supermarkets in Kenya clean fragmented Point-of-Sale (POS) records, evaluate branch and category economics, and prevent stockouts across fast-moving inventory.

> **Academic Context:** Second Year Capstone Project — School of Science and Technology, **The Open University of Kenya (OUK)**  
> **Author:** Eugene Mbuvi | **Industry Supervisor:** Mr. Justus Okumu | **Capstone Coordinator:** Dr. Ronald Ojino

---

## Project Overview

Multi-branch retail supermarkets in Kenya frequently rely on manual Excel logs or basic POS exports that suffer from missing values, inconsistent text formatting, and reactive replenishment practices. This creates a costly operational imbalance: high-ticket items such as **Electronics** tie up working capital due to slow turnover, while fast-moving essentials such as **Groceries** and **Fashion** run out of stock unexpectedly.

Unlike standard CRUD inventory systems that only log transactions, this solution provides a reproducible analytical workflow and self-service web dashboard that:
* **Automates Data Cleaning & Auditing:** Replaces error-prone manual spreadsheet edits with category- and branch-aware median imputation and text standardization.
* **Measures Inventory Velocity:** Computes **Sell-Through Rate (STR)** and **Inventory Turnover** to distinguish fast-moving stock from slow-moving capital traps.
* **Prioritizes Replenishment:** Segments products using **ABC Classification** and flags **`At Risk`**, **`Monitor`**, and **`Safe`** stock levels before shelves empty.
* **Validates Insights Statistically:** Uses **SciPy** hypothesis testing (Kruskal-Wallis, Chi-Square, and Spearman rank correlation) to confirm whether revenue and stockout patterns across branches and categories are statistically significant.

---

## Dataset & Data Cleaning Pipeline

The analysis covers **1,500 retail transactions** recorded between **January 2024 and December 2025** (`2024-01-01` to `2025-12-31`) across **five Kenyan store branches** (**Nairobi, Mombasa, Kisumu, Nakuru, and Eldoret**), **four product categories** (**Groceries, Fashion, Electronics, and Home Products**), **three customer segments** (**Retail, Wholesale, and VIP**), and **three suppliers** (**ABC Ltd, Prime Supply, and XYZ Traders**).

### Raw Data Audit vs. Programmatic Python Cleaning (`analytics_engine.py`)
Manual Excel cleaning previously applied a single global median across all products and left **367 lowercase `"retail"` rows** separated from `"Retail"`. The Python pipeline resolves these issues systematically:

| Column | Raw Data Issues Identified | Programmatic Cleaning Strategy |
| :--- | :--- | :--- |
| `Transaction_ID` | **511** missing receipt IDs | Sequentially imputed (`TXN00000` to `TXN01499`) |
| `Date` | Stored as unparsed text strings | Converted to `datetime` to extract Year and Month trends |
| `Product_Category` | Mixed casing/spelling (e.g., `"fashion"`, `"Grocery"`, `"Groceries"`) | Standardized into 4 clean categories (`Electronics`, `Fashion`, `Groceries`, `Home`) |
| `Customer_Segment` | **367** rows recorded as lowercase `"retail"` | Standardized into `Retail`, `Wholesale`, and `VIP` |
| `Supplier` | **615** blank supplier records | Imputed as `"Unknown"` to preserve transaction volume |
| `Quantity_Sold` | **758** missing values | Imputed using `(Product_Category, Store_Location)` group medians |
| `Unit_Price` | **1,023** missing values (KES) | Imputed using `(Product_Category, Store_Location)` group medians |
| `Discount` | **450** missing values (`0%`–`20%`) | Imputed using the dataset mode (`15%`) |
| `Revenue` | **760** missing values (KES) | Imputed using `(Product_Category, Store_Location)` group medians |
| `Inventory_Level` | **771** missing stock counts | Imputed using `(Product_Category, Store_Location)` group medians |

---

## Core Analytical Methodology

### 1. Inventory Velocity & Risk Metrics
* **Sell-Through Rate (STR):**
  ```text
  Sell_Through_Rate = Quantity_Sold / (Quantity_Sold + Inventory_Level)
  ```
* **Inventory Turnover:**
  ```text
  Inventory_Turnover = Quantity_Sold / Inventory_Level
  ```
* **ABC Inventory Classification:**
  * **Class A (`STR >= 70%`):** High-velocity items requiring tight reorder monitoring.
  * **Class B (`40% <= STR < 70%`):** Moderate-velocity items with balanced replenishment cycles.
  * **Class C (`STR < 40%`):** Slow-moving items where excess purchasing increases holding costs.
* **Stockout Risk Tiers:** Flags each item as **`At Risk`**, **`Monitor`**, or **`Safe`** by comparing demand velocity against remaining on-hand inventory.

### 2. Statistical Hypothesis Testing (`SciPy`)
* **Kruskal-Wallis Test:** Evaluates non-parametric differences in sales revenue across the five Kenyan store locations and four product categories.
* **Chi-Square Test of Independence:** Tests associations between categorical factors such as store branch, customer segment, and stockout risk classifications.
* **Spearman Rank Correlation:** Quantifies monotonic relationships among unit pricing, discount rates, sell-through velocity, and revenue.

---

## Key Dashboard Features (`app.py`)

The Streamlit application delivers **12 interactive capabilities** for store managers, procurement officers, and business owners:

1. **CSV / Excel File Loader:** Loads the default 1,500-row Kenyan retail dataset or lets users upload new POS spreadsheets.
2. **Automated Python Data Cleaning Engine:** Runs group-aware median imputation and text normalization on load.
3. **Missing Data Audit
