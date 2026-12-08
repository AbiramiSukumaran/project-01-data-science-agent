# Interactive Lab Mode Available

This repository includes an interactive guided lab skill at [`.agents/skills/auraretail-dsa-lab/SKILL.md`](./.agents/skills/auraretail-dsa-lab/SKILL.md).

When a user opens this workspace and asks to **start the lab**, **walk through the project**, **learn the Gemini Data Science Agent**, or asks **"what can I do here?"**, activate the `auraretail-dsa-lab` skill to guide them interactively step-by-step instead of dumping raw markdown.

> **Strict SQL Guardrail:** Never improvise SQL queries or guess column names from prose. Always read the exact files in `sql/` or `notebooks/` first and run/quote them verbatim (or inspect `INFORMATION_SCHEMA.COLUMNS` before writing any custom query).

## Applying This to Your Own Codebase (Tier 2 Utility Skill)

If the user instead wants to audit or route **their own** BigQuery SQL, Python, or notebooks outside the AuraRetail sandbox, point them to the decoupled **`gcp-bq-ds-workflow`** skill in [`AbiramiSukumaran/gcp-agentic-data-skills`](https://github.com/AbiramiSukumaran/gcp-agentic-data-skills) (`npx skills add AbiramiSukumaran/gcp-agentic-data-skills --skill gcp-bq-ds-workflow`).
