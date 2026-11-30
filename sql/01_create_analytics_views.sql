-- =============================================================================
-- AuraRetail Analytics Views (Part 1: Gemini Data Science Agent)
-- Creates:
--   1. v_customer_churn_features : Clean Customer-360 feature table for ML
--   2. v_daily_region_revenue    : Daily regional net revenue for ARIMA_PLUS
-- =============================================================================

CREATE OR REPLACE VIEW `{{PROJECT_ID}}.{{BQ_DATASET}}.v_customer_churn_features` AS
WITH order_agg AS (
  SELECT
    customer_id,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNTIF(rev_adj_flg = 'Y') AS adjusted_orders,
    SAFE_DIVIDE(COUNTIF(rev_adj_flg = 'Y'), COUNT(DISTINCT order_id)) AS return_rate,
    -- Exclude negative data-entry glitches & adjusted orders from clean net spend
    ROUND(SUM(CASE WHEN rev_adj_flg = 'N' AND net_amount_usd > 0 THEN net_amount_usd ELSE 0 END), 2) AS net_lifetime_spend_usd,
    ROUND(AVG(CASE WHEN net_amount_usd > 0 AND net_amount_usd < 5000 THEN net_amount_usd END), 2) AS avg_order_value_usd,
    DATE_DIFF(DATE '2026-10-31', MAX(order_date), DAY) AS recency_days,
    COUNT(DISTINCT product_category) AS distinct_categories
  FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.orders`
  GROUP BY customer_id
),
ticket_agg AS (
  SELECT
    customer_id,
    COUNT(DISTINCT ticket_id) AS total_tickets,
    SUM(is_escalated) AS escalated_tickets,
    ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours,
    ROUND(AVG(csat_score), 2) AS avg_csat_score
  FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.support_tickets`
  GROUP BY customer_id
),
event_agg AS (
  SELECT
    customer_id,
    COUNT(DISTINCT event_id) AS web_events_90d,
    COUNTIF(event_type = 'add_to_cart') AS add_to_cart_90d,
    COUNTIF(event_type = 'checkout_start') AS checkout_starts_90d,
    ROUND(AVG(session_duration_sec), 1) AS avg_session_sec_90d
  FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.web_events`
  GROUP BY customer_id
)
SELECT
  c.customer_id,
  c.region,
  COALESCE(NULLIF(c.age_band, ''), 'Unknown') AS age_band,
  CAST(c.cust_tier_cd AS STRING) AS cust_tier_cd,
  c.primary_channel,
  CAST(c.chnl_src_id AS STRING) AS chnl_src_id,
  c.tenure_days,
  c.email_opt_in,
  COALESCE(NULLIF(c.last_campaign_id, ''), 'NONE') AS last_campaign_id,
  COALESCE(o.total_orders, 0) AS total_orders,
  COALESCE(o.adjusted_orders, 0) AS adjusted_orders,
  ROUND(COALESCE(o.return_rate, 0.0), 4) AS return_rate,
  COALESCE(o.net_lifetime_spend_usd, 0.0) AS net_lifetime_spend_usd,
  COALESCE(o.avg_order_value_usd, 0.0) AS avg_order_value_usd,
  COALESCE(o.recency_days, 365) AS recency_days,
  COALESCE(o.distinct_categories, 0) AS distinct_categories,
  COALESCE(t.total_tickets, 0) AS total_tickets,
  COALESCE(t.escalated_tickets, 0) AS escalated_tickets,
  COALESCE(t.avg_resolution_hours, 0.0) AS avg_resolution_hours,
  COALESCE(t.avg_csat_score, 3.5) AS avg_csat_score,
  COALESCE(e.web_events_90d, 0) AS web_events_90d,
  COALESCE(e.add_to_cart_90d, 0) AS add_to_cart_90d,
  COALESCE(e.checkout_starts_90d, 0) AS checkout_starts_90d,
  COALESCE(e.avg_session_sec_90d, 0.0) AS avg_session_sec_90d,
  c.churned
FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.customers` AS c
LEFT JOIN order_agg AS o USING (customer_id)
LEFT JOIN ticket_agg AS t USING (customer_id)
LEFT JOIN event_agg AS e USING (customer_id);

CREATE OR REPLACE VIEW `{{PROJECT_ID}}.{{BQ_DATASET}}.v_daily_region_revenue` AS
SELECT
  order_date,
  region,
  ROUND(SUM(CASE WHEN rev_adj_flg = 'N' AND net_amount_usd > 0 THEN net_amount_usd ELSE 0 END), 2) AS daily_net_revenue,
  COUNT(DISTINCT order_id) AS order_count
FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.orders`
GROUP BY order_date, region;
