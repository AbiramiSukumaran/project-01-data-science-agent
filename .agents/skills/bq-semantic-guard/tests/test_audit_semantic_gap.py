#!/usr/bin/env python3
"""Unit tests for the bq-semantic-guard audit script."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from audit_semantic_gap import analyze_bq_metadata, audit_static_workspace, load_dotenv  # noqa: E402


class AuditSemanticGapTests(unittest.TestCase):
    def test_load_dotenv_supports_plain_and_exported_vars(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                '# comment\nPROJECT_ID="demo-project"\nexport BQ_DATASET=\'demo_ds\'\n',
                encoding="utf-8",
            )
            parsed = load_dotenv(env_file)
            self.assertEqual(parsed["PROJECT_ID"], "demo-project")
            self.assertEqual(parsed["BQ_DATASET"], "demo_ds")

    def test_detects_coded_columns_type_drift_and_skips_view_alter(self) -> None:
        rows = [
            {
                "table_name": "customers",
                "table_type": "BASE TABLE",
                "column_name": "cust_tier_cd",
                "data_type": "INT64",
                "description": "",
            },
            {
                "table_name": "v_customer_churn_features",
                "table_type": "VIEW",
                "column_name": "cust_tier_cd",
                "data_type": "STRING",
                "description": "",
            },
            {
                "table_name": "customers",
                "table_type": "BASE TABLE",
                "column_name": "region",
                "data_type": "STRING",
                "description": "Customer sales region",
            },
        ]
        findings, ddl = analyze_bq_metadata(rows, "demo-proj", "demo_ds", emit_ddl=True)
        categories = [f.category for f in findings]
        self.assertEqual(categories.count("coded_column_semantic_gap"), 2)
        self.assertIn("cross_layer_type_drift", categories)
        self.assertEqual(len(ddl), 1)
        self.assertIn("ALTER TABLE `demo-proj.demo_ds.customers`", ddl[0])

    def test_detects_reserved_alias_and_legacy_spark(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "bad.sql").write_text("SELECT COUNT(*) AS rows FROM t;", encoding="utf-8")
            (root / "spark.py").write_text(
                "from google.cloud.dataproc_spark_connect import DataprocSparkSession\n"
                "df.rdd.map(lambda x: x)\n",
                encoding="utf-8",
            )
            findings = audit_static_workspace(root)
            cats = {f.category for f in findings}
            self.assertIn("bq_reserved_alias", cats)
            self.assertIn("spark_connect_compat", cats)


if __name__ == "__main__":
    unittest.main()
