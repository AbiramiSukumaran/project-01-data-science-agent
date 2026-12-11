# `bq-semantic-guard` — BigQuery Semantic Gap & Multi-Engine Preflight Skill

An open, zero-dependency Agent Skill that audits BigQuery datasets (`INFORMATION_SCHEMA`) and multi-engine data science pipelines (SQL, BigQuery DataFrames 2.0, BigQuery ML, PySpark / Spark Connect, and Jupyter notebooks) **before** an AI agent executes queries or trains models.

---

## Why Use This Skill?

AI agents rarely fail loudly on missing metadata—they fail **silently**:

1. **Semantic Inversion:** Without column descriptions in `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`, an agent may guess that `cust_tier_cd = 3` means `"Enterprise VIP"` instead of `1`, returning plausible-looking metrics for the wrong cohort.
2. **Cross-Layer Type Drift:** Base tables often store coded columns as `INT64` while ML feature views cast them to `STRING`, causing subtle join mismatches.
3. **Multi-Engine & SQL Traps:** Unquoted BigQuery reserved keywords (e.g., `AS rows`), missing `allow_large_results = False` guards in BigFrames 2.0, or legacy `SparkContext`/`.rdd` calls in Spark Connect break workflows mid-run.

---

## Skill Structure

```text
.agents/skills/bq-semantic-guard/
├── SKILL.md                               # Agent workflow & Silent-Assumption Gate
├── README.md                              # Documentation & CLI usage
├── scripts/
│   └── audit_semantic_gap.py              # Zero-dependency static + live BigQuery auditor
├── references/
│   └── semantic_trap_catalog.md           # Documented failure patterns & remediations
└── tests/
    └── test_audit_semantic_gap.py         # Unit tests
```

---

## Quickstart

Requires **Python 3.10+** (standard library only) and the **`bq` CLI** for optional live BigQuery audits.

### 1. Static Preflight Audit (Zero Cloud Spend)
Scans `.sql`, `.sh`, `.py`, and `.ipynb` code cells for BigQuery reserved-keyword aliases, BigFrames cost-guard omissions, legacy Spark Connect APIs, and credential literals:

```bash
python3 .agents/skills/bq-semantic-guard/scripts/audit_semantic_gap.py \
  --repo-root . \
  --fail-on-high
```

### 2. Full Static + Live BigQuery Metadata Audit
Queries `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` joined with `INFORMATION_SCHEMA.TABLES`, auto-loading `PROJECT_ID` and `BQ_DATASET` from `.env` (or `--project` / `--dataset`), and emits valid `ALTER TABLE` metadata DDL only for `BASE TABLE` objects:

```bash
python3 .agents/skills/bq-semantic-guard/scripts/audit_semantic_gap.py \
  --repo-root . \
  --live \
  --emit-ddl
```

Pass `--json` for machine-readable CI/CD output.

---

## Live Verification Results (`auraretail_ds`)

Tested end-to-end against a live `auraretail_ds` BigQuery dataset (full comparison in [`reports/semantic_guard_before_after_report.md`](../../../reports/semantic_guard_before_after_report.md)):

- **Static Gate:** Caught `COUNT(*) AS rows` in `infra/02_load_bigquery_dataset.sh` (which failed BigQuery GoogleSQL with `Syntax error: Unexpected keyword ROWS`); after renaming to `AS row_count`, static checks pass with **0 findings** (`--fail-on-high` exit code `0`).
- **Live Metadata Audit:** Surfaced **66 findings** (`15 HIGH` coded columns such as `cust_tier_cd`, `rev_adj_flg`, `chnl_src_id`; `49 MEDIUM` missing descriptions; `2 MEDIUM` cross-layer type drifts `INT64` vs. `STRING`) and emitted **11 `BASE TABLE` `ALTER TABLE` DDL stubs**.
- **Business Metric Impact:** Enforcing the Silent-Assumption Gate corrected a **+$148,062.96 (+32.34%)** Q3 2026 Enterprise VIP net revenue overstatement (`$605,831.91` reported on wrong tier `cust_tier_cd = 3` vs. `$457,768.95` verified on `cust_tier_cd = 1`).

---

## Run Unit Tests

```bash
python3 -m unittest discover -s .agents/skills/bq-semantic-guard/tests -v
```
