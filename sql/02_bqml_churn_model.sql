-- =============================================================================
-- BigQuery ML: Customer Churn Prediction with Boosted Trees (XGBoost)
-- Triggered via Gemini Data Science Agent using keyword: "SQL" / "BigQuery ML"
-- Verified against: https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree
-- =============================================================================

CREATE OR REPLACE MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.churn_boosted_tree_v1`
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
SELECT
  region,
  age_band,
  cust_tier_cd,
  primary_channel,
  chnl_src_id,
  tenure_days,
  email_opt_in,
  total_orders,
  adjusted_orders,
  return_rate,
  net_lifetime_spend_usd,
  avg_order_value_usd,
  recency_days,
  distinct_categories,
  total_tickets,
  escalated_tickets,
  avg_resolution_hours,
  avg_csat_score,
  web_events_90d,
  add_to_cart_90d,
  checkout_starts_90d,
  avg_session_sec_90d,
  churned
FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.v_customer_churn_features`;

-- 1. Evaluate model performance (ROC-AUC, Precision, Recall, F1, Log Loss)
SELECT *
FROM ML.EVALUATE(MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.churn_boosted_tree_v1`);

-- 2. Global feature attributions across the model
SELECT *
FROM ML.GLOBAL_EXPLAIN(MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.churn_boosted_tree_v1`)
ORDER BY attribution DESC
LIMIT 15;

-- 3. Local per-customer explainability (top 3 churn drivers for high-value at-risk customers)
SELECT
  customer_id,
  cust_tier_cd,
  net_lifetime_spend_usd,
  predicted_churned,
  CASE
    WHEN predicted_churned = 1 THEN probability
    ELSE 1.0 - probability
  END AS churn_probability,
  top_feature_attributions
FROM ML.EXPLAIN_PREDICT(
  MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.churn_boosted_tree_v1`,
  (
    SELECT *
    FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.v_customer_churn_features`
    WHERE net_lifetime_spend_usd >= 1000
    LIMIT 25
  ),
  STRUCT(3 AS top_k_features)
)
ORDER BY churn_probability DESC;
