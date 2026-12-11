---
name: bq-semantic-guard
description: >-
  Audits BigQuery datasets and multi-engine data science pipelines (SQL, BigQuery
  DataFrames, PySpark, notebooks) for semantic gaps, undocumented coded columns
  (*_cd, *_flg, *_id), cross-view type drift, BigQuery reserved-keyword traps,
  and BigFrames/Spark Connect guardrails before executing agentic analytics or ML.
  Use whenever running Gemini Data Science Agent, Data Canvas, or BigQuery ML
  workflows on unfamiliar schemas, before trusting natural-language aggregations,
  or when linting BigQuery scripts and notebooks.
---

# BigQuery Semantic Guard (`bq-semantic-guard`)

Prevent silent semantic inversions, broken SQL aliases, and runaway client pulls
before an AI agent writes SQL, BigFrames, BigQuery ML, or Spark Connect code.

## Why This Exists

Even strong LLM-driven workflows fail silently when schemas lack semantic context:
1. **Semantic Inversion:** Without column descriptions, an agent may guess that
   `cust_tier_cd = 3` means "VIP/Gold" when `1` is Enterprise VIP and `3` is
   Standard—producing plausible-looking revenue numbers for the wrong cohort.
2. **Type Drift Across Layers:** Base tables may store `cust_tier_cd` as `INT64`
   while feature views cast it to `STRING`, causing inconsistent joins or feature
   encodings.
3. **Multi-Engine & SQL Footguns:** Unquoted reserved keywords (`AS rows`),
   missing `allow_large_results = False` in BigFrames 2.0, or legacy
   `SparkContext`/`.rdd` calls in Spark Connect break pipelines late in execution.

See [the semantic trap catalog](./references/semantic_trap_catalog.md) for
concrete examples captured from live BigQuery Studio & Colab Enterprise runs.

## Workflow

### Step 1 — Run the Static & Live Preflight Audit

Run [audit_semantic_gap.py](./scripts/audit_semantic_gap.py) before letting an
agent generate business-metric SQL or ML features:

- **Static-only audit (zero BigQuery spend):**
  ```bash
  python3 .agents/skills/bq-semantic-guard/scripts/audit_semantic_gap.py \
    --repo-root .
  ```

- **Full live BigQuery + static audit (auto-loading `PROJECT_ID` / `BQ_DATASET` from `.env` or environment):**
  ```bash
  python3 .agents/skills/bq-semantic-guard/scripts/audit_semantic_gap.py \
    --repo-root . \
    --live \
    --emit-ddl
  ```

### Step 2 — Enforce the Silent-Assumption Gate

If the audit reports any `HIGH` semantic gap on a coded column (`*_cd`, `*_flg`,
`*_ind`, `*_id`):
1. **Stop and clarify** exact enum values with the user or a curated Knowledge
   Catalog / Context Set before generating revenue, churn, or segmentation SQL.
2. **Never invent business meanings** from column names or integer magnitudes
   (e.g., never assume higher tier numbers mean higher tier status).
3. **Check unstructured policy dependencies** (e.g., refund or SLA exception
   rules) and explicitly flag when a rule lives outside BigQuery tables.

### Step 3 — Remediate Metadata & SQL Traps

1. Review the generated `ALTER TABLE ... ALTER COLUMN ... SET OPTIONS (description = ...)`
   statements (emitted only for `BASE TABLE` objects; update `VIEW` definitions
   separately via `CREATE OR REPLACE VIEW ... OPTIONS(description=...)`).
2. Fix any flagged BigQuery reserved-keyword aliases (e.g., rename `AS rows` to
   `AS row_count` or quote identifiers) and re-run the static audit.
3. For CI/CD or pre-commit enforcement, run with `--fail-on-high` and verify exit
   code `0` after remediation.
