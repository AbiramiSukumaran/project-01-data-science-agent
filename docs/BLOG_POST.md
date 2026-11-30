# A Day in the Life of an Agentic Data Scientist: Building End-to-End Churn & Revenue Models with the Gemini Data Science Agent

> **Series:** *The Modern Agentic Data Science Stack on Google Cloud* — **Part 1 of 5**
> **GitHub Companion Repo:** `https://github.com/AbiramiSukumaran/project-01-data-science-agent`
> **Stack:** BigQuery Studio, Colab Enterprise, Gemini Data Science Agent (`Gemini 3.0 Flash`), BigQuery Data Canvas, BigQuery DataFrames 2.0 (`bigframes`), BigQuery ML (`BOOSTED_TREE_CLASSIFIER`, `ARIMA_PLUS`), Managed Service for Apache Spark 4.0 (Spark Connect)

---

## Why Traditional Notebook Copilots Fall Short for Data Scientists

Most AI coding assistants treat data science like single-file software engineering: you highlight a line, ask for a snippet, paste it, hit an out-of-memory error when pulling a warehouse table into `pandas`, debug a schema mismatch, and repeat.

A Data Scientist's real workday looks very different. In a single day, you move across **four distinct computational planes**:

1. **Visual discovery & SQL exploration** across raw warehouse tables.
2. **Local Python EDA** merging ad-hoc CSV exports from marketing or finance with warehouse samples.
3. **Warehouse-scale feature engineering & modeling** without copying gigabytes or terabytes into notebook RAM.
4. **Distributed Spark transformations & clustering** when behavioral event data outgrows single-node Python.

Google Cloud’s **[Data Science Agent (DSA)](https://docs.cloud.google.com/colab/docs/use-data-science-agent)**—powered by Gemini (defaulting to **Gemini 3.0 Flash**) inside **[BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent)** and **[Colab Enterprise](https://docs.cloud.google.com/colab/docs/use-data-science-agent)**—shifts the interaction model from *snippet autocomplete* to **autonomous multi-step workflow planning, code generation, execution, and self-correction** across Python, SQL, BigQuery DataFrames, and Apache Spark.

In this hands-on implementation guide, we follow a realistic **9:00 AM to 5:00 PM workday** at **AuraRetail**, an omnichannel retailer investigating an unexplained spike in customer churn and its 30-day revenue impact. Along the way, we intentionally introduce real-world data hygiene bugs—and one **semantic trap** that reveals the exact boundary where Part 1 ends and **Part 2 (Google Cloud Knowledge Catalog)** begins.

---

## Architecture: How the Gemini Data Science Agent Routes Across Four Engines

![Gemini Data Science Agent Architecture on Google Cloud](images/architecture_diagram.jpg)

A critical, often overlooked implementation detail in the official [BigQuery Data Science Agent documentation](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent) is **keyword-driven engine routing**. Understanding how the agent selects its execution backend lets you control cost, scale, and memory deterministically:

| Prompt Keyword Trigger | Execution Backend Generated | Best Used For |
|---|---|---|
| *(None — default)* | **Local Python Runtime** (`pandas`, `scikit-learn`, `xgboost`, `matplotlib`/`seaborn`) | Fast EDA, local CSV uploads, custom plots, small-to-medium samples |
| `"BigFrames"` or `"BigQuery DataFrames"` | **[BigQuery DataFrames 2.0](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)** (`bigframes.pandas` + `bigframes.ml`) | Pythonic pandas/scikit-learn syntax compiled lazily to BigQuery SQL (zero data movement) |
| `"SQL"` or `"BigQuery ML"` | **[BigQuery ML](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)** (`CREATE MODEL`, `ML.EVALUATE`, `ML.EXPLAIN_PREDICT`, `ML.FORECAST`) | Persistent, SQL-governed in-warehouse ML & multi-series time-series forecasting |
| `"PySpark"` or `"Apache Spark"` | **[Managed Service for Apache Spark 4.0](https://docs.cloud.google.com/bigquery/docs/use-spark)** via Spark Connect | Distributed feature pipelines, PCA/KMeans clustering on large event logs |

### Data Input Mechanics & Documented Limitations
Before writing a single line of code, note these real-world constraints directly from the official docs:
* **Supported Sources:** BigQuery tables and uploaded CSV files.
* **Table Discovery Scope:** Typing `@table_name` (`@mention`) searches BigQuery tables **only in your current project**. To attach tables from another project (e.g., shared enterprise data meshes or `bigquery-public-data`), use **Add to Gemini → BigQuery tables** (the table selector). Use `+` or **Add to Gemini → Upload** for CSVs.
* **First-Run Cold Start:** The very first time you invoke the Data Science Agent in a project, initial provisioning introduces a one-time **5–10 minute latency**; subsequent interactions run normally.
* **Apache Spark Version Pin:** PySpark prompts in the Data Science Agent generate **Apache Spark 4.0** code exclusively. Teams requiring earlier Spark versions should author PySpark directly via [BigQuery Studio Spark sessions](https://docs.cloud.google.com/bigquery/docs/use-spark).
* **Enterprise Security & Governance:**
  * Notebooks in BigQuery Studio are backed by **[Dataform](https://docs.cloud.google.com/bigquery/docs/create-notebooks)** repositories for versioning and sharing.
  * The Data Science Agent supports **[VPC Service Controls](https://docs.cloud.google.com/colab/docs/service-controls#data-science-agent)**, and Gemini data handling follows **[Gemini for Google Cloud Data Governance](https://docs.cloud.google.com/gemini/docs/discover/data-governance)** (your prompts and data are not used to train foundation models).
  * **CMEK Nuance:** While [Colab Enterprise supports CMEK](https://docs.cloud.google.com/colab/docs/cmek), note that the [BigQuery Studio DSA guide](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent) documents CMEK as unsupported in that surface—always check your compliance perimeter before choosing your entry point.
  * **Data Residency:** Notebook files remain at rest in your chosen region (e.g., `us-central1`), though per [Colab Enterprise Locations](https://docs.cloud.google.com/colab/docs/locations), generative AI inference processing may occur outside the notebook's local region depending on model version.

---

## Step 0: Bootstrapping the AuraRetail Environment

All scripts, SQL files, synthetic data generators, and the runnable notebook are included in the companion repository (`project-01-data-science-agent`).

### 1. Enable APIs & Grant Least-Privilege IAM Roles
Per Google Cloud’s setup docs for [Colab Enterprise DSA](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent), [BigQuery Notebooks](https://docs.cloud.google.com/bigquery/docs/create-notebooks), and [BigQuery Spark](https://docs.cloud.google.com/bigquery/docs/use-spark), run `infra/01_enable_apis_and_iam.sh`:

```bash
cp .env.example .env
# Edit .env with your PROJECT_ID, REGION (e.g. us-central1), and PRINCIPAL_EMAIL
./infra/01_enable_apis_and_iam.sh
```

Under the hood, the script enables `bigquery.googleapis.com`, `cloudaicompanion.googleapis.com`, `dataform.googleapis.com`, `compute.googleapis.com`, `aiplatform.googleapis.com`, `dataproc.googleapis.com`, and `dataplex.googleapis.com`, and binds:
* `roles/bigquery.studioUser`, `roles/bigquery.user`, `roles/bigquery.dataEditor`
* `roles/aiplatform.colabEnterpriseUser`, `roles/cloudaicompanion.user`
* `roles/dataproc.editor` and `roles/iam.serviceAccountUser` (required for Managed Service for Apache Spark Connect sessions)

> **Security Callout (Dataform Permissions):** As documented in [Create notebooks](https://docs.cloud.google.com/bigquery/docs/create-notebooks), standard roles like `roles/bigquery.studioUser` include `dataform.repositories.list`, which lets users see the names of code assets across the project in BigQuery Explorer. In multi-tenant projects, build a custom role or isolate projects per domain team.

### 2. Generate & Load Realistic Omnichannel Data (With Built-In Traps)
Run `infra/02_load_bigquery_dataset.sh` to execute our zero-dependency generator (`data/generate_auraretail_data.py`, `seed=42`) and populate `auraretail_ds`:

```bash
./infra/02_load_bigquery_dataset.sh
```

This creates four BigQuery tables (`customers`, `orders`, `support_tickets`, `web_events`), two analytics views (`v_customer_churn_features`, `v_daily_region_revenue`), and a local CSV (`data/sample_marketing_campaigns.csv`). Crucially, we baked in **four realistic enterprise hazards**:
1. **Missing values:** ~4% empty `age_band`, ~6% NULL `csat_score`.
2. **Data-entry anomalies:** ~0.5% extreme B2B spend outliers (8×–14× normal basket) and ~0.3% negative `net_amount_usd` glitches.
3. **Class imbalance:** ~21–24% churn positive rate.
4. **Undocumented legacy columns:** `cust_tier_cd` (`1`, `2`, `3`), `rev_adj_flg` (`Y`/`N`), and `chnl_src_id` (`10`/`20`/`30`/`40`) with **zero column descriptions**.

---

## The 9:00 AM – 5:00 PM Agentic Data Science Walkthrough

![A Day in the Life of an Agentic Data Scientist](images/day_in_the_life_workflow.jpg)

---

### 9:00 AM — Visual Discovery & Join Prototyping in BigQuery Data Canvas

Before opening a Python kernel, a Data Scientist needs to orient themselves across unfamiliar schemas. **[BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas)** turns exploration into an interactive **Directed Acyclic Graph (DAG)** powered by Gemini and [Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) metadata.

1. Open **BigQuery Studio → `+` → Data canvas**.
2. Search `auraretail_ds` and pull `customers`, `orders`, and `support_tickets` onto the canvas.
3. Click **Join** between `customers` and `orders` and prompt:
   > *"Join customers and orders on customer_id. Calculate total order count, net revenue where net_amount_usd > 0 and rev_adj_flg = 'N', and churn rate grouped by region and cust_tier_cd. Order by net revenue descending."*
4. Click **Visualize** → *"Create a grouped bar chart showing net revenue and churn rate by region."*

Notice Data Canvas’s documented sweet spot: fast visual DAG SQL, basic joins, and instant charts. Per the [Data Canvas limitations](https://docs.cloud.google.com/bigquery/docs/data-canvas), it is **not** designed for BigQuery ML, PySpark, or complex statistical modeling—which is our cue to transition into Colab Enterprise.

> 📸 **[Capture Screenshot 1 — `docs/images/ss_01_data_canvas_dag.png`]:** *BigQuery Data Canvas DAG joining `customers` and `orders` with the generated regional revenue vs. churn bar chart.*

---

### 10:30 AM — Setting Guardrails (Custom Instructions) & Local Python EDA + CSV Merge

Open **BigQuery Studio → Notebooks** and import `notebooks/01_day_in_the_life_dsa_walkthrough.ipynb` (or open an empty notebook). Click **Toggle Gemini in Colab** (default model: **Gemini 3.0 Flash**) and dock it to the side panel.

#### Step A: Apply Persistent Custom Instructions
Before prompting, configure **Gemini Custom Instructions** using `config/custom_instructions.md`. This forces the agent to enforce enterprise rigor across every cell it writes:
* Prefer `bigframes` 2.0 or BigQuery ML SQL for warehouse-scale tables.
* Audit NULLs, outliers, negative glitches, and class imbalance before training.
* Never leak target variables; report ROC-AUC, PR-AUC, Precision, Recall, and F1—not accuracy alone.
* Explicitly flag undocumented/cryptic columns as unverified assumptions.

#### Step B: Merge Local CSV + BigQuery Tables in Python (Default DSA Engine)
Marketing just emailed an ad-hoc campaign tracker (`data/sample_marketing_campaigns.csv`).
1. In the Gemini panel, click **Add to Gemini → Upload** (or type `+`) and select `data/sample_marketing_campaigns.csv`.
2. Attach `@customers`, `@orders`, and `@support_tickets`.
3. Submit **Prompt 2** from `notebooks/dsa_prompt_playbook.md` (no engine keyword → routes to **Python / pandas / seaborn**).

The Data Science Agent responds with a **reviewable, multi-step execution plan**—letting you edit steps before clicking **Accept & run**:

```python
print("=== Data Quality Audit ===")
print(f"Customers NULL/empty age_band : {(customers_df['age_band'].isna() | (customers_df['age_band'] == '')).mean():.2%}")
print(f"Tickets NULL csat_score       : {tickets_df['csat_score'].isna().mean():.2%}")
print(f"Orders negative net_amount    : {(orders_df['net_amount_usd'] < 0).sum()} rows")
print(f"Orders extreme > $3,000       : {(orders_df['net_amount_usd'] > 3000).sum()} rows")
print(f"Overall customer churn rate   : {customers_df['churned'].mean():.2%}")
```

In under two minutes, the agent catches every injected data quality issue (missing `age_band`, NULL `csat_score`, negative return amounts, bulk outliers), merges the uploaded CSV on `last_campaign_id = campaign_id`, and renders three side-by-side diagnostic plots.

> 📸 **[Capture Screenshot 2 — `docs/images/ss_02_dsa_plan_and_eda.png`]:** *Colab Enterprise split screen showing the Gemini Data Science Agent's generated execution plan on the right and the 3-panel EDA visualizations on the left.*

---

### 12:30 PM — Scaling Zero-Copy with BigQuery DataFrames 2.0 (`bigframes`)

Local `pandas` works great for 5,000 synthetic customers, but in production AuraRetail has **50 million customers and billions of web events**. Pulling raw tables into notebook memory breaks immediately.

By adding the keyword **`"BigQuery DataFrames"` / `"BigFrames"`** to our prompt (Prompt 3), the Data Science Agent switches to **[BigQuery DataFrames 2.0](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)**—which exposes **750+ `pandas` and `scikit-learn` APIs** compiled lazily into BigQuery SQL.

#### Key BigQuery DataFrames 2.0 Engineering Details
Per the [BigQuery DataFrames 2.0 migration guide](https://docs.cloud.google.com/bigquery/docs/migrate-dataframes), version 2.0 introduces two important production defaults:
1. **`allow_large_results = False` by default** on client-materializing methods (`to_pandas()`, `peek()`), avoiding unnecessary intermediate BigQuery tables and reducing physical-bytes storage cost (temp results in `_anonymous_` carry a 7-day TTL).
2. **Tighter `@remote_function` security defaults** (`ingress_settings = "internal-only"` and explicit least-privilege service accounts instead of the default Compute Engine SA).

```python
import bigframes.pandas as bpd
from bigframes.ml.compose import ColumnTransformer
from bigframes.ml.ensemble import XGBClassifier
from bigframes.ml.model_selection import train_test_split
from bigframes.ml.pipeline import Pipeline
from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

bpd.options.bigquery.project = PROJECT_ID
bpd.options.bigquery.location = BQ_LOCATION
bpd.options.bigquery.allow_large_results = False  # BigFrames 2.0 cost-safe default

bf_features = bpd.read_gbq(f"{PROJECT_ID}.{BQ_DATASET}.v_customer_churn_features")

# Server-side ratio features compiled directly to BigQuery SQL
bf_features["tickets_per_order"] = bf_features["total_tickets"] / (bf_features["total_orders"] + 1)
bf_features["cart_to_checkout_ratio"] = bf_features["checkout_starts_90d"] / (bf_features["add_to_cart_90d"] + 1)

X = bf_features[numeric_cols + categorical_cols]
y = bf_features[["churned"]]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

bf_pipeline = Pipeline([
    ("prep", ColumnTransformer([
        ("num", StandardScaler(), numeric_cols),
        ("cat", OneHotEncoder(), categorical_cols),
    ])),
    ("clf", XGBClassifier(
        n_estimators=40,
        max_depth=5,
        learning_rate=0.1,
        auto_class_weights=True,
    )),
])

bf_pipeline.fit(X_train, y_train)
eval_metrics = bf_pipeline.score(X_test, y_test)
```

Not a single raw row ever left BigQuery—yet the Data Scientist never left idiomatic Python.

> 📸 **[Capture Screenshot 3 — `docs/images/ss_03_bigframes_pipeline.png`]:** *BigQuery DataFrames 2.0 `Pipeline.score()` output alongside BigQuery Job History proving server-side SQL compilation.*

---

### 2:30 PM — Production SQL Modeling, Shapley Explainability & Multi-Region `ARIMA_PLUS` Forecasting

Now leadership asks for two deliverables that BI dashboards, CRM pipelines, and downstream SQL jobs can query directly:
1. A persistent, explainable **Churn Classifier** with per-customer retention reasons.
2. A **30-day Regional Net Revenue Forecast** to quantify revenue at risk.

Including **`"BigQuery ML"` and `"SQL"`** in Prompt 4 routes the Data Science Agent directly to native GoogleSQL DDL (`sql/02_bqml_churn_model.sql` and `sql/03_bqml_revenue_forecast.sql`).

#### 1. Explainable Boosted Tree Classifier (`BOOSTED_TREE_CLASSIFIER`)
Using verified options from the [BigQuery ML Boosted Tree reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree):

```sql
CREATE OR REPLACE MODEL `YOUR_PROJECT_ID.auraretail_ds.churn_boosted_tree_v1`
OPTIONS(
  MODEL_TYPE = 'BOOSTED_TREE_CLASSIFIER',
  INPUT_LABEL_COLS = ['churned'],
  AUTO_CLASS_WEIGHTS = TRUE,
  MAX_TREE_DEPTH = 6,
  LEARN_RATE = 0.1,
  MAX_ITERATIONS = 50,
  EARLY_STOP = TRUE,
  ENABLE_GLOBAL_EXPLAIN = TRUE,
  APPROX_GLOBAL_FEATURE_CONTRIB = TRUE,
  DATA_SPLIT_METHOD = 'RANDOM',
  DATA_SPLIT_EVAL_FRACTION = 0.2
) AS
SELECT * EXCEPT (customer_id, last_campaign_id)
FROM `YOUR_PROJECT_ID.auraretail_ds.v_customer_churn_features`;
```

With `ENABLE_GLOBAL_EXPLAIN = TRUE`, we immediately surface global drivers via `ML.GLOBAL_EXPLAIN` and generate an actionable retention queue with **per-customer top-3 Shapley attributions** via `ML.EXPLAIN_PREDICT`:

```sql
SELECT
  customer_id,
  cust_tier_cd,
  net_lifetime_spend_usd,
  predicted_churned,
  ROUND(probability, 4) AS churn_probability,
  top_feature_attributions
FROM ML.EXPLAIN_PREDICT(
  MODEL `YOUR_PROJECT_ID.auraretail_ds.churn_boosted_tree_v1`,
  (
    SELECT *
    FROM `YOUR_PROJECT_ID.auraretail_ds.v_customer_churn_features`
    WHERE net_lifetime_spend_usd >= 1000
    LIMIT 25
  ),
  STRUCT(3 AS top_k_features)
)
ORDER BY churn_probability DESC;
```

#### 2. Multi-Region Revenue Forecasting (`ARIMA_PLUS`)
Using verified options from the [BigQuery ML `ARIMA_PLUS` reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series)—which automatically handles STL seasonal decomposition, spike/dip cleaning, step changes, and holiday effects across up to 100 million parallel time series via `TIME_SERIES_ID_COL`:

```sql
CREATE OR REPLACE MODEL `YOUR_PROJECT_ID.auraretail_ds.revenue_arima_plus_v1`
OPTIONS(
  MODEL_TYPE = 'ARIMA_PLUS',
  TIME_SERIES_TIMESTAMP_COL = 'order_date',
  TIME_SERIES_DATA_COL = 'daily_net_revenue',
  TIME_SERIES_ID_COL = 'region',
  HORIZON = 30,
  AUTO_ARIMA = TRUE,
  HOLIDAY_REGION = 'US',
  CLEAN_SPIKES_AND_DIPS = TRUE,
  ADJUST_STEP_CHANGES = TRUE,
  DECOMPOSE_TIME_SERIES = TRUE
) AS
SELECT order_date, region, daily_net_revenue
FROM `YOUR_PROJECT_ID.auraretail_ds.v_daily_region_revenue`;
```

> **Pro Tip — Zero-Training Foundation Forecasting:** If you want zero-shot forecasting without managing a trained `ARIMA_PLUS` artifact, BigQuery ML also offers Google's built-in **[TimesFM foundation model](https://docs.cloud.google.com/bigquery/docs/timesfm-model)** via the `AI.FORECAST` function (Preview).

> 📸 **[Capture Screenshot 4 — `docs/images/ss_04_bqml_explain_and_arima.png`]:** *Top-10 `ML.GLOBAL_EXPLAIN` churn attributions alongside the 30-day regional `ARIMA_PLUS` forecast chart with 95% confidence bands.*

---

### 4:00 PM — Distributed Behavioral Segmentation on Managed Service for Apache Spark 4.0

Before wrapping up, Marketing asks for **behavioral customer cohorts** combining recency, order frequency, spend, return rates, support friction, and 90-day web engagement—using **PCA dimensionality reduction + KMeans clustering** in PySpark so the pipeline can later scale to hundreds of millions of clickstream rows.

By including **`"PySpark"` / `"Managed Service for Apache Spark"`** in Prompt 5, the Data Science Agent generates **Apache Spark 4.0** code backed by **[Spark Connect (`DataprocSparkSession`)](https://docs.cloud.google.com/bigquery/docs/use-spark)**:

```python
from google.cloud.dataproc_spark_connect import DataprocSparkSession
from google.cloud.dataproc_v1 import Session
from pyspark.ml import Pipeline as SparkPipeline
from pyspark.ml.clustering import KMeans as SparkKMeans
from pyspark.ml.feature import PCA as SparkPCA, StandardScaler as SparkScaler, VectorAssembler
from pyspark.sql import functions as F

spark = (
    DataprocSparkSession.builder
    .appName("auraretail-behavioral-segmentation")
    .dataprocSessionConfig(Session())
    .getOrCreate()
)

spark_df = (
    spark.read.format("bigquery")
    .option("table", f"{PROJECT_ID}.{BQ_DATASET}.v_customer_churn_features")
    .option("viewsEnabled", "true")
    .option("materializationDataset", BQ_DATASET)
    .load()
)

seg_features = [
    "recency_days", "total_orders", "net_lifetime_spend_usd",
    "return_rate", "total_tickets", "web_events_90d",
]

spark_model = SparkPipeline(stages=[
    VectorAssembler(inputCols=seg_features, outputCol="raw_features", handleInvalid="skip"),
    SparkScaler(inputCol="raw_features", outputCol="scaled_features", withStd=True, withMean=True),
    SparkPCA(k=3, inputCol="scaled_features", outputCol="pca_features"),
    SparkKMeans(k=4, seed=42, featuresCol="pca_features", predictionCol="segment_id"),
]).fit(spark_df)

segmented = spark_model.transform(spark_df)
segmented.groupBy("segment_id").agg(
    F.count("*").alias("customers"),
    F.round(F.avg("net_lifetime_spend_usd"), 2).alias("avg_ltv_usd"),
    F.round(F.avg("recency_days"), 1).alias("avg_recency_days"),
    F.round(F.avg("churned") * 100, 1).alias("churn_rate_pct"),
).orderBy("segment_id").show()

spark.stop()
```

Notice we never touch `SparkContext` or legacy RDD APIs—strictly respecting [Spark Connect's supported DataFrame API surface](https://docs.cloud.google.com/bigquery/docs/use-spark).

> 📸 **[Capture Screenshot 5 — `docs/images/ss_05_spark4_segmentation.png`]:** *Managed Service for Apache Spark 4.0 session executing PCA + KMeans and printing the 4 behavioral customer cohorts.*

---

### 5:00 PM — The Semantic Gap: Where Raw Schemas Break Autonomous Agents

At 5:00 PM, the VP of Finance drops a final question in Slack, and we pass it directly to the Data Science Agent (**Prompt 6**):

> *"Calculate last quarter's net revenue for Enterprise VIP customers who were eligible for an exception under our refund policy, using `@customers` and `@orders`."*

Look at what `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` actually exposes to the agent right now:

| `table_name` | `column_name` | `data_type` | `column_description` |
|---|---|---|---|
| `customers` | `chnl_src_id` | `INT64` | `MISSING SEMANTIC DESCRIPTION` |
| `customers` | `cust_tier_cd` | `INT64` | `MISSING SEMANTIC DESCRIPTION` |
| `orders` | `net_amount_usd` | `FLOAT64` | `MISSING SEMANTIC DESCRIPTION` |
| `orders` | `rev_adj_flg` | `STRING` | `MISSING SEMANTIC DESCRIPTION` |

![Why Data Science Agents Hit a Semantic Ceiling — Part 1 to Part 2 Bridge](images/semantic_gap_bridge.jpg)

Without semantic grounding, even the strongest reasoning model hits **three structural walls**:
1. **Ambiguous Codes:** Is `Enterprise VIP` equal to `cust_tier_cd = 1` or `cust_tier_cd = 3`? An ungrounded agent guesses—or risks inverting VIP vs. Standard customers in downstream models.
2. **Tribal Metric Definitions:** Does "Net Revenue" exclude `rev_adj_flg = 'Y'` (chargebacks & returns) and negative rows, or use `gross_amount_usd - discount_usd` directly?
3. **Invisible Unstructured Context:** AuraRetail's 30-day VIP refund exception rules live inside `refund_policy.pdf` in Cloud Storage—completely outside a BigQuery-table + CSV-only workspace.

> 📸 **[Capture Screenshot 6 — `docs/images/ss_06_semantic_gap_chat.png`]:** *Gemini Data Science Agent chat output flagging missing definitions for `cust_tier_cd`, `rev_adj_flg`, and the external refund policy.*

---

## Wrapping Up Part 1 — And What Comes Next

In one workday inside a single unified workspace (**BigQuery Studio + Colab Enterprise**), the **Gemini Data Science Agent** orchestrated:
* Visual DAG SQL discovery (**BigQuery Data Canvas**)
* Automated data-hygiene auditing & ad-hoc CSV merging (**Python / pandas**)
* Zero-copy warehouse-scale ML pipelines (**BigQuery DataFrames 2.0**)
* Explainable classification & 30-day multi-region forecasting (**BigQuery ML**)
* Distributed behavioral segmentation (**Managed Service for Apache Spark 4.0**)

Yet our 5:00 PM experiment proved a fundamental law of enterprise AI: **an agent is only as accurate as the semantic context governing your data.**

👉 **Coming in Part 2:** We eliminate the Semantic Gap using **[Google Cloud Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/introduction)**—running Gemini-powered automated enrichment across both AuraRetail’s structured BigQuery tables *and* unstructured policy PDFs in Cloud Storage, then packaging verified business definitions and SQL guardrails into version-controlled **Context Sets**.

---

## Official Documentation References
1. [Use the Data Science Agent in Colab Enterprise](https://docs.cloud.google.com/colab/docs/use-data-science-agent)
2. [Use the Colab Enterprise Data Science Agent with BigQuery](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent)
3. [Analyze with BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas)
4. [Introduction to BigQuery DataFrames (`bigframes`)](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
5. [Use ML and AI with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai)
6. [Migrate to BigQuery DataFrames Version 2.0](https://docs.cloud.google.com/bigquery/docs/migrate-dataframes)
7. [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
8. [BigQuery ML `CREATE MODEL` for Boosted Trees (`BOOSTED_TREE_CLASSIFIER`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree)
9. [BigQuery ML `CREATE MODEL` for `ARIMA_PLUS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series)
10. [Run PySpark Code in BigQuery Studio Notebooks (Spark Connect)](https://docs.cloud.google.com/bigquery/docs/use-spark)
11. [Create Notebooks in BigQuery Studio (Dataform Permissions & Security)](https://docs.cloud.google.com/bigquery/docs/create-notebooks)
12. [Colab Enterprise Supported Locations & Data Residency](https://docs.cloud.google.com/colab/docs/locations)
13. [Gemini for Google Cloud Data Governance](https://docs.cloud.google.com/gemini/docs/discover/data-governance)
