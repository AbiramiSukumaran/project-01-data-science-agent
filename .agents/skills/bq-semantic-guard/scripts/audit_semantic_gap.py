#!/usr/bin/env python3
"""BigQuery Semantic Gap & Multi-Engine Preflight Auditor.

Audits:
  1. Static workspace checks (zero cloud spend):
     - BigQuery GoogleSQL reserved-keyword alias traps (e.g., `AS rows`).
     - BigQuery DataFrames 2.0 `allow_large_results` & `.to_pandas()` cost guards.
     - Spark Connect legacy `SparkContext` / `.rdd` usage.
     - Hardcoded secret or personal credential patterns.
  2. Live BigQuery metadata audit (optional, via `bq query`):
     - Undocumented columns in `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`.
     - High-risk cryptic coded columns (`*_cd`, `*_flg`, `*_ind`, `*_id`, etc.).
     - Cross-table/view `data_type` drift for identically named columns.
     - Optional `ALTER TABLE ... ALTER COLUMN ... SET OPTIONS` DDL scaffolds.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Iterable

CODED_COLUMN_RE = re.compile(r".*(_cd|_flg|_flag|_ind|_id|_num|_amt|_pct)$", re.IGNORECASE)
RESERVED_ALIAS_RE = re.compile(
    r"(?i)\bAS\s+(rows|qualify|window|grouping|rollup|cube|unnest|tablesample)\b"
    r"(?=\s*(?:,|FROM|WHERE|GROUP|ORDER|LIMIT|UNION|;|\n|$))"
)
LEGACY_SPARK_RE = re.compile(r"\b(SparkContext|sc\.parallelize|\.rdd\b)")
SECRET_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z\-_]{35}"), "Google API key literal detected"),
    (re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"), "Private key block detected"),
    (re.compile(r"ghp_[A-Za-z0-9]{36}"), "GitHub PAT literal detected"),
    (re.compile(r"ya29\.[0-9A-Za-z\-_]+"), "OAuth access token literal detected"),
]
SKIP_DIRS = {".git", ".venv", "venv", "generated", "__pycache__", "node_modules"}
CODE_SUFFIXES = {".sql", ".sh", ".py", ".ipynb"}


@dataclass
class Finding:
    """Single audit finding across static or live BigQuery checks."""

    severity: str
    category: str
    target: str
    message: str
    remediation: str


def _iter_code_units(repo_root: Path) -> Iterable[tuple[str, str]]:
    """Yield (logical_target, source_text) pairs for SQL, shell, Python, and notebook cells."""
    for path in sorted(repo_root.rglob("*")):
        if path.is_dir() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in CODE_SUFFIXES:
            continue
        if path.name in {"validate_project.py", "audit_semantic_gap.py"} or "tests" in path.parts:
            continue

        rel = str(path.relative_to(repo_root))
        raw = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix.lower() == ".ipynb":
            try:
                nb = json.loads(raw)
            except json.JSONDecodeError:
                continue
            for idx, cell in enumerate(nb.get("cells", []), start=1):
                if cell.get("cell_type") == "code":
                    yield f"{rel}#cell_{idx}", "".join(cell.get("source", []))
        else:
            yield rel, raw


def audit_static_workspace(repo_root: Path) -> list[Finding]:
    """Scan local SQL, shell, Python, and notebook code cells for common multi-engine traps."""
    findings: list[Finding] = []
    for target, text in _iter_code_units(repo_root):
        for match in RESERVED_ALIAS_RE.finditer(text):
            findings.append(
                Finding(
                    severity="HIGH",
                    category="bq_reserved_alias",
                    target=target,
                    message=f"Unquoted BigQuery reserved keyword in column alias: `{match.group(0).strip()}`",
                    remediation="Rename the alias (e.g., `AS row_count`) or backtick-quote the identifier.",
                )
            )

        if "bigframes" in text and ".to_pandas()" in text and "allow_large_results" not in text:
            findings.append(
                Finding(
                    severity="MEDIUM",
                    category="bigframes_cost_guard",
                    target=target,
                    message="Calls `.to_pandas()` with `bigframes` without referencing `allow_large_results` guard.",
                    remediation="Aggregate server-side first and keep `bpd.options.bigquery.allow_large_results = False`.",
                )
            )

        if "DataprocSparkSession" in text and LEGACY_SPARK_RE.search(text):
            findings.append(
                Finding(
                    severity="HIGH",
                    category="spark_connect_compat",
                    target=target,
                    message="Uses legacy `SparkContext` or `.rdd` APIs alongside `DataprocSparkSession`.",
                    remediation="Use Spark Connect DataFrame / SQL Column APIs only.",
                )
            )

        for pattern, msg in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(
                    Finding(
                        severity="HIGH",
                        category="secret_leak",
                        target=target,
                        message=msg,
                        remediation="Remove literal credentials and load configuration from `.env`.",
                    )
                )
    return findings


def fetch_bq_metadata(project: str, dataset: str, bq_bin: str = "bq") -> list[dict[str, str]]:
    """Query BigQuery INFORMATION_SCHEMA for column descriptions and table types."""
    sql = (
        "SELECT c.table_name, t.table_type, c.column_name, c.data_type, "
        "COALESCE(NULLIF(TRIM(c.description), ''), '') AS description "
        f"FROM `{project}.{dataset}.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` AS c "
        f"LEFT JOIN `{project}.{dataset}.INFORMATION_SCHEMA.TABLES` AS t "
        "USING (table_name) "
        "ORDER BY c.table_name, c.column_name"
    )
    cmd = [
        bq_bin,
        f"--project_id={project}",
        "query",
        "--use_legacy_sql=false",
        "--format=json",
        "--max_rows=5000",
        "--label=datacloud:antigravity",
        sql,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    # `bq` may emit Python dependency warnings before the JSON array on stdout/stderr.
    stdout = res.stdout.strip()
    json_start = stdout.find("[")
    if json_start == -1:
        raise RuntimeError(f"Unexpected bq output (expected JSON array): {stdout[:300]}")
    return json.loads(stdout[json_start:])


def analyze_bq_metadata(
    rows: list[dict[str, str]],
    project: str,
    dataset: str,
    emit_ddl: bool = False,
) -> tuple[list[Finding], list[str]]:
    """Analyze column metadata rows for semantic gaps, type drift, and DDL remediation."""
    findings: list[Finding] = []
    ddl_statements: list[str] = []
    types_by_col: dict[str, set[str]] = defaultdict(set)
    tables_by_col: dict[str, list[str]] = defaultdict(list)

    for row in rows:
        table = row["table_name"]
        table_type = row.get("table_type", "BASE TABLE")
        col = row["column_name"]
        dtype = row["data_type"]
        desc = row.get("description", "")

        types_by_col[col].add(dtype)
        tables_by_col[col].append(f"{table}:{dtype}")

        if not desc:
            is_coded = bool(CODED_COLUMN_RE.match(col))
            severity = "HIGH" if is_coded else "MEDIUM"
            category = "coded_column_semantic_gap" if is_coded else "missing_column_description"
            message = (
                f"Coded column `{table}.{col}` ({dtype}) has no semantic description; "
                "agentic queries risk silent enum inversion."
                if is_coded
                else f"Column `{table}.{col}` ({dtype}) is missing a description."
            )
            if table_type == "BASE TABLE":
                remediation = (
                    f"ALTER TABLE `{project}.{dataset}.{table}` ALTER COLUMN `{col}` "
                    f"SET OPTIONS (description = 'TODO: Document business definition for {col}');"
                )
                if emit_ddl and is_coded:
                    ddl_statements.append(remediation)
            else:
                remediation = (
                    f"Document `{col}` in `CREATE OR REPLACE VIEW {project}.{dataset}.{table}` "
                    "or attach a Knowledge Catalog Context Set."
                )

            findings.append(
                Finding(
                    severity=severity,
                    category=category,
                    target=f"{project}.{dataset}.{table}.{col}",
                    message=message,
                    remediation=remediation,
                )
            )

    for col, dtypes in sorted(types_by_col.items()):
        if len(dtypes) > 1:
            findings.append(
                Finding(
                    severity="MEDIUM",
                    category="cross_layer_type_drift",
                    target=f"{project}.{dataset}.*.{col}",
                    message=f"Type drift for `{col}` across objects: {', '.join(tables_by_col[col])}.",
                    remediation="Ensure downstream joins cast consistently or document view-layer type conversions.",
                )
            )

    return findings, ddl_statements


def format_markdown(findings: list[Finding], ddl_statements: list[str]) -> str:
    """Format audit findings and optional DDL statements as concise Markdown."""
    counts = defaultdict(int)
    for f in findings:
        counts[f.severity] += 1

    lines = [
        "# BigQuery Semantic Guard Report",
        "",
        f"- **Total findings:** {len(findings)} "
        f"(HIGH: {counts['HIGH']}, MEDIUM: {counts['MEDIUM']}, INFO: {counts['INFO']})",
        "",
    ]
    if not findings:
        lines.append("All static and metadata checks passed with zero findings.")
        return "\n".join(lines)

    lines.extend(["| Severity | Category | Target | Finding |", "|---|---|---|---|"])
    for f in findings:
        lines.append(f"| `{f.severity}` | `{f.category}` | `{f.target}` | {f.message} |")

    if ddl_statements:
        lines.extend(["", "## Suggested Base-Table Metadata DDL", "", "```sql", *ddl_statements, "```"])
    return "\n".join(lines)


def load_dotenv(env_path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs from a `.env` file (with or without `export`)."""
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        values[key] = val
    return values


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit BigQuery schemas and multi-engine pipelines.")
    parser.add_argument("--repo-root", type=Path, help="Local repository root for static checks.")
    parser.add_argument("--project", help="GCP Project ID (overrides PROJECT_ID in .env/env).")
    parser.add_argument("--dataset", help="BigQuery dataset ID (overrides BQ_DATASET in .env/env).")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run live BigQuery audit using PROJECT_ID and BQ_DATASET from env or .env.",
    )
    parser.add_argument("--bq-bin", default="bq", help="Path to `bq` CLI binary.")
    parser.add_argument("--emit-ddl", action="store_true", help="Include ALTER TABLE metadata DDL stubs.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument("--fail-on-high", action="store_true", help="Exit 2 if any HIGH finding exists.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    base_dir = args.repo_root.resolve() if args.repo_root else Path.cwd()
    dotenv = load_dotenv(base_dir / ".env") if args.live else {}

    project = args.project or (os.getenv("PROJECT_ID") or dotenv.get("PROJECT_ID") if args.live else None)
    dataset = args.dataset or (os.getenv("BQ_DATASET") or dotenv.get("BQ_DATASET") if args.live else None)

    if args.live and not (project and dataset):
        raise SystemExit("--live requires PROJECT_ID and BQ_DATASET in --project/--dataset, env, or .env.")
    if not args.repo_root and not (project and dataset):
        raise SystemExit("Provide --repo-root, --live, or both --project and --dataset.")

    findings: list[Finding] = []
    ddl_statements: list[str] = []

    if args.repo_root:
        findings.extend(audit_static_workspace(args.repo_root.resolve()))

    if project and dataset:
        rows = fetch_bq_metadata(project, dataset, bq_bin=args.bq_bin)
        bq_findings, ddl_statements = analyze_bq_metadata(
            rows, project, dataset, emit_ddl=args.emit_ddl
        )
        findings.extend(bq_findings)

    if args.json:
        print(json.dumps({"findings": [asdict(f) for f in findings], "ddl": ddl_statements}, indent=2))
    else:
        print(format_markdown(findings, ddl_statements))

    if args.fail_on_high and any(f.severity == "HIGH" for f in findings):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
