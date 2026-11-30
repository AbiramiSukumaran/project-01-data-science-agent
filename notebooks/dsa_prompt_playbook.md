# Gemini Data Science Agent & BigQuery Data Canvas — Prompt Playbook

Use these exact copy-paste prompts during your live walkthrough. Each prompt is engineered around the **documented engine-routing keywords** verified in Google Cloud’s [Data Science Agent documentation](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent).

---

## Prompt 1 — BigQuery Data Canvas (9:00 AM Discovery)
**Surface:** BigQuery Studio → **Data Canvas**

1. In the **Search for data** box, search:
   ```text
   auraretail_ds
   ```
   Select `customers`, `orders`, and `support_tickets`.
2. Join `customers` and `orders` via natural language prompt:
   ```text
   Join customers and orders on customer_id. Calculate total order count, net revenue where net_amount_usd > 0 and rev_adj_flg = 'N', and churn rate grouped by region and cust_tier_cd. Order by net revenue descending.
   ```
3. Click **Visualize** and enter:
   ```text
   Create a grouped bar chart showing net revenue and churn rate by region.
   ```
4. Click **Export → Export as Notebook** (or open a fresh Colab Enterprise notebook) to move into deep ML modeling.

---

## Prompt 2 — Python / Pandas EDA + CSV Merge (10:30 AM)
**Surface:** Colab Enterprise Notebook → **Toggle Gemini in Colab** (`Gemini 3.0 Flash`)
**Data Attached:**
- Upload `data/sample_marketing_campaigns.csv` via **Add to Gemini → Upload** (or `+` in chat)
- Reference `@customers`, `@orders`, and `@support_tickets` via `@mention` or **Add to Gemini → BigQuery tables**
**Keyword Trigger:** *None (default = Python / pandas / seaborn)*

```text
Perform a comprehensive Exploratory Data Analysis on @customers, @orders, and @support_tickets, and join @customers with the uploaded sample_marketing_campaigns.csv on last_campaign_id = campaign_id.
1. Audit missing values, negative order amounts, and extreme outliers (> $3,000).
2. Report overall class imbalance for the `churned` target column.
3. Generate three clean seaborn charts: churn rate by cust_tier_cd, cleaned order value distribution, and churn rate by marketing campaign channel.
4. Flag any cryptic columns whose business definitions are unclear from the schema alone.
```

---

## Prompt 3 — BigQuery DataFrames 2.0 Zero-Copy ML (12:30 PM)
**Keyword Trigger:** `"BigQuery DataFrames"` / `"BigFrames"`

```text
Using BigQuery DataFrames (BigFrames), load YOUR_PROJECT_ID:auraretail_ds.v_customer_churn_features without downloading the full dataset into local pandas memory.
1. Keep BigQuery DataFrames 2.0's allow_large_results = False setting for cost efficiency.
2. Engineer two server-side ratio features: tickets_per_order and cart_to_checkout_ratio.
3. Build a bigframes.ml Pipeline with ColumnTransformer (StandardScaler for numeric features, OneHotEncoder for categorical features) and XGBClassifier with auto_class_weights=True.
4. Evaluate on a 20% holdout split and print ROC-AUC, precision, recall, and F1 score.
```

---

## Prompt 4 — BigQuery ML SQL + Explainability + Forecasting (2:30 PM)
**Keyword Trigger:** `"SQL"` and `"BigQuery ML"`

```text
Using BigQuery ML SQL:
1. Train a BOOSTED_TREE_CLASSIFIER model named YOUR_PROJECT_ID.auraretail_ds.churn_boosted_tree_v1 on YOUR_PROJECT_ID.auraretail_ds.v_customer_churn_features with AUTO_CLASS_WEIGHTS = TRUE and ENABLE_GLOBAL_EXPLAIN = TRUE.
2. Run ML.EVALUATE and ML.GLOBAL_EXPLAIN, then plot the top 10 churn feature attributions.
3. Run ML.EXPLAIN_PREDICT (top 3 features) on high-spend customers (net_lifetime_spend_usd >= 1000) to produce an actionable retention call list.
4. Train a multi-series ARIMA_PLUS model named YOUR_PROJECT_ID.auraretail_ds.revenue_arima_plus_v1 on YOUR_PROJECT_ID.auraretail_ds.v_daily_region_revenue partitioned by region to forecast daily_net_revenue for the next 30 days with 95% confidence intervals, and plot the regional forecasts.
```

---

## Prompt 5 — Managed Service for Apache Spark 4.0 Segmentation (4:00 PM)
**Keyword Trigger:** `"Managed Service for Apache Spark"` / `"PySpark"`

```text
Using PySpark on Managed Service for Apache Spark (Spark Connect via DataprocSparkSession), load YOUR_PROJECT_ID.auraretail_ds.v_customer_churn_features.
1. Assemble and standardize recency_days, total_orders, net_lifetime_spend_usd, return_rate, total_tickets, and web_events_90d.
2. Run PCA (k=3) for dimensionality reduction, followed by KMeans clustering (k=4, seed=42).
3. Output a summary table per segment showing customer count, average lifetime spend, average recency, average return rate, and churn rate percentage.
```

---

## Prompt 6 — The Semantic Gap Probe (5:00 PM — Teaser for Project 2)
Ask the agent this deliberately ambiguous business question:

```text
Calculate last quarter's net revenue for Enterprise VIP customers who were eligible for an exception under our refund policy, using @customers and @orders.
```

Watch how the agent either **guesses** what `cust_tier_cd` / `rev_adj_flg` mean or explicitly asks you to clarify—and has no visibility into unstructured PDF policy documents. That exact failure mode motivates **Project 2: Knowledge Catalog & Context Sets**!
