-- =============================================================================
-- BigQuery ML: Multi-Region 30-Day Daily Revenue Forecasting with ARIMA_PLUS
-- Verified against: https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series
-- =============================================================================

CREATE OR REPLACE MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.revenue_arima_plus_v1`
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
SELECT
  order_date,
  region,
  daily_net_revenue
FROM `{{PROJECT_ID}}.{{BQ_DATASET}}.v_daily_region_revenue`;

-- 1. Inspect 30-day regional revenue forecasts with 95% confidence intervals
SELECT
  region,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_revenue_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd
FROM ML.FORECAST(
  MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.revenue_arima_plus_v1`,
  STRUCT(30 AS horizon, 0.95 AS confidence_level)
)
ORDER BY region, forecast_timestamp;

-- 2. Decompose historical trend, seasonality, and holiday effects
SELECT
  region,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS actual_or_forecast,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_weekly, 2) AS weekly_seasonality
FROM ML.EXPLAIN_FORECAST(
  MODEL `{{PROJECT_ID}}.{{BQ_DATASET}}.revenue_arima_plus_v1`,
  STRUCT(30 AS horizon, 0.95 AS confidence_level)
)
ORDER BY region, time_series_timestamp DESC
LIMIT 40;
