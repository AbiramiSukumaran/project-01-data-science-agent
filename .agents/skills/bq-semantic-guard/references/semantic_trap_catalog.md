# Semantic & Multi-Engine Trap Catalog

Real failure modes captured during an end-to-end Gemini Data Science Agent run
on BigQuery Studio + Colab Enterprise (`auraretail_ds`):

## 1. Coded Column Semantic Inversion (`HIGH`)
- **Observed Symptom:** When asked for *"Enterprise VIP"* revenue or churn, an
  ungrounded agent inferred `cust_tier_cd = 3` ("Gold/Elite") because `3 > 1`.
  In the domain model, `cust_tier_cd = 1` is **Enterprise VIP** and `3` is
  **Standard**.
- **Root Cause:** `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` had `NULL`
  (`MISSING SEMANTIC DESCRIPTION`) on `cust_tier_cd`, `rev_adj_flg`,
  `chnl_src_id`, and `net_amount_usd`.
- **Prevention:** Flag every undocumented `*_cd` / `*_flg` / `*_ind` column and
  require explicit domain definitions via `SET OPTIONS (description = ...)` or a
  Knowledge Catalog Context Set.

## 2. Cross-Layer Type Drift (`MEDIUM`)
- **Observed Symptom:** `customers.cust_tier_cd` and `customers.chnl_src_id`
  were `INT64`, while `v_customer_churn_features` cast both to `STRING` so ML
  pipelines treat them as categoricals.
- **Prevention:** Detect columns whose `data_type` differs across tables and
  views in the same dataset so downstream joins don't fail with type mismatches.

## 3. Unquoted BigQuery Reserved-Keyword Aliases (`HIGH`)
- **Observed Symptom:** `SELECT 'customers' AS tbl, COUNT(*) AS rows ...` failed
  at runtime in BigQuery with `Syntax error: Unexpected keyword ROWS`.
- **Prevention:** Alias as `row_count` (or backtick-quote identifiers) and lint
  `.sql` / `.sh` / `.ipynb` files before execution.

## 4. Spark Connect Headless Session Fallback (`INFO` / `MEDIUM`)
- **Observed Symptom:** In embedded BigQuery Studio Colab Enterprise runtimes,
  `DataprocSparkSession` can hit headless Spark session authentication limits
  and fall back to local Scikit-Learn (`StandardScaler -> PCA -> KMeans`).
- **Prevention:** Ensure `roles/dataproc.editor` + `roles/iam.serviceAccountUser`
  are propagated, avoid legacy `SparkContext`/`.rdd` APIs, and verify whether a
  run executed on Spark Connect vs. local fallback before reporting distributed
  execution.

## 5. BigFrames 2.0 Response Size Guard (`MEDIUM`)
- **Observed Symptom:** BigQuery DataFrames 2.0 defaults
  `bpd.options.bigquery.allow_large_results = False`. Calling `.to_pandas()` on
  unaggregated DataFrames fails unless aggregated server-side first.
- **Prevention:** Keep `allow_large_results = False` in configs and aggregate
  before materializing results to notebook RAM.
