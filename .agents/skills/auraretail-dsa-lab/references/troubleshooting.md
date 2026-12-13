# Project 1 — Interactive Lab Troubleshooting Reference

Read this reference only when a learner hits an error during the lab.

1. **`gcloud projects add-iam-policy-binding` fails in non-interactive mode (conditional IAM policy):**
   - Cause: Project already contains conditional IAM bindings.
   - Fix: Ensure `--condition=None` is passed on every `add-iam-policy-binding` call (already fixed in `infra/01_enable_apis_and_iam.sh`).
2. **Unable to open `.ipynb` uploaded into the left Files pane in BigQuery Studio:**
   - Cause: The runtime **Files** pane (`/content/`) only holds ephemeral data files (like `sample_marketing_campaigns.csv`).
   - Fix: Upload the `.ipynb` via **BigQuery Explorer → `<project>` → Notebooks → `⋮` (View actions) → Upload notebook**, then open it from **Explorer → Notebooks**.
3. **Cannot find "Custom Instructions" in BigQuery Studio Gemini settings:**
   - Cause: Embedded BigQuery Studio Colab UI may not surface the standalone Colab Configure modal.
   - Fix: Paste `config/custom_instructions.md` into a top Markdown cell in the notebook—Gemini reads notebook cells automatically as context.
4. **First Data Science Agent prompt takes 5–10 minutes:**
   - Cause: Documented one-time per-project DSA backend initialization. Subsequent prompts are fast.
5. **`@mention` doesn't find a table in another project:**
   - Cause: `@mention` only searches the current project. Use **Add to Gemini → BigQuery tables** for cross-project search.
6. **BigFrames 2.0 response size error on `.to_pandas()`:**
   - Cause: BigQuery DataFrames 2.0 defaults `allow_large_results = False`.
   - Fix: Aggregate in BigQuery first, or explicitly call `.to_pandas(allow_large_results=True)`.
7. **Spark Connect `PERMISSION_DENIED`:**
   - Cause: Missing `roles/dataproc.editor` or `roles/iam.serviceAccountUser` on the Dataproc Serverless session service account.
   - Fix: Re-run `./infra/01_enable_apis_and_iam.sh` and wait ~60s for IAM propagation.
8. **Colab Enterprise prompts for a runtime template (or fails to auto-create a default runtime):**
   - Cause: Fresh GCP projects do not have pre-existing custom runtime templates, and some org policies disable auto-created default runtimes (or an existing default runtime already exists in the region).
   - Fix: In BigQuery Studio UI, click **Connect** to use the auto-provisioned **Default runtime** (no custom template required). If prompted to choose/create a template or launching via `gcloud colab` CLI, create a fresh standard template explicitly instead of assuming any custom template exists:
     ```bash
     source .env
     gcloud colab runtime-templates create \
       --runtime-template-id="auraretail-default-template" \
       --display-name="AuraRetail Default Runtime" \
       --region="${REGION}" \
       --machine-type="e2-standard-4" \
       --project="${PROJECT_ID}"
     ```
9. **`gcloud` or `bq` command not found (running locally without Google Cloud SDK):**
   - Cause: The `infra/*.sh` setup scripts require `gcloud` and `bq` CLIs, which are not installed by default on local machines (especially Windows).
   - Fix: Run the lab in **Google Cloud Shell** (`https://console.cloud.google.com`), where `gcloud`, `bq`, and `python3` are pre-installed, or install the Google Cloud CLI locally and run `gcloud auth login`.
