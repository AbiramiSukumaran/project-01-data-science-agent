#!/usr/bin/env bash
# Removes the AuraRetail BigQuery dataset (tables, views, and BQML models).
# NOTE: Colab Enterprise runtimes auto-idle/delete per runtime template policy,
# and BigQuery DataFrames temporary `_anonymous_` tables expire after 7 days.
set -euo pipefail

if [[ -f ".env" ]]; then
  # shellcheck disable=SC1091
  source ".env"
fi

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID in .env or environment}"
BQ_DATASET="${BQ_DATASET:-auraretail_ds}"

read -r -p "Delete BigQuery dataset ${PROJECT_ID}:${BQ_DATASET} and ALL tables/models inside it? [y/N] " CONFIRM
if [[ "${CONFIRM}" =~ ^[Yy]$ ]]; then
  bq --project_id="${PROJECT_ID}" rm -r -f -d "${PROJECT_ID}:${BQ_DATASET}"
  echo "==> Deleted ${PROJECT_ID}:${BQ_DATASET}."
else
  echo "==> Cleanup canceled."
fi
