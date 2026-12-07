# Rehearsal checklist · OSFI Session 3

Use with `docs/runbook.md` and `docs/demo-build-brief.md` section 8. Tick each box when done. Synthetic data only.

## Status after the Fabric build (November 26, 2026)

Ticked below = verified by a real Fabric run, details in [`build-log.md`](build-log.md).

- [x] Part II notebooks `nb_sas_00` to `nb_sas_05` ran in Fabric and passed their acceptance checks.
- [x] `pl_oca_annual` ran green (run `51f7eae3-b165-4c1e-ba89-a845a6287b5b`).
- [x] Deck copy v3 saved outside the repo: slide 25 matches the repo's macro and function; slides 17 and 31 show "Tested" for the validated items (decision (d) below is resolved).
- [ ] Saved outputs in the Fabric notebooks themselves (run each once, or write the captured outputs in).
- [ ] `nb_ds_04` v2 does not beat v1 (0.8214 against 0.8306): fix, then run `nb_ds_04` and `nb_ds_05` and `pl_ds_monthly_scoring` (decision (c) is resolved for Part II only).
- [ ] Git connection, Teams or Outlook alert connection, real UI screenshots, delete `zz_exec_runner`.
- [ ] Resume the capacity `fabricf4fdw01` before rehearsal and pause it after.

## Wednesday (brief section 8)

- [ ] Generate the data: run `nb_ds_00_generate_data` and `nb_sas_00_generate_data`.
- [ ] Import the twelve notebooks, attach `env_ds_osfi`, `lh_ds` and `lh_oca`, and upload the Python notebook resources and `config/`.
- [ ] Run all twelve notebooks top to bottom, in the pre-run order in `docs/runbook.md`.
- [ ] Run both pipelines once: `pl_ds_monthly_scoring` with `score_date = 2025-11-30` (baseline), then `pl_oca_annual` with `scenario = B`.
- [ ] Capture screenshots of each key moment into `docs/screenshots/` (the folder holds only `.gitkeep`). Include the Copilot draft for Demo 8.
- [ ] Time each demo against the deck: 7 / 6 / 8 / 6 / 6 · 7 / 7 / 7 / 7 min. Cut a step rather than overrun.
- [x] In the deck copy, the validated "In demo" items on slides 17 and 31 now read "Tested". The deck is not in this repo.

## Thursday (brief section 8)

- [ ] 9:00: start a Spark session in `nb_ds_01_spark_ml` (warm start).
- [ ] Open the browser tabs in the order given in `docs/runbook.md`.
- [ ] Check in the Capacity Metrics app that the capacity is not throttled.
- [ ] Standing rule: if a live step stalls, scroll to the saved output of the pre-run cell and narrate it. Never debug live.
- [ ] After the session: deactivate any model endpoint, and pause or scale down the capacity if it is dedicated to the demo.

## Per notebook and pipeline

Every notebook runs top to bottom in under 3 minutes on F4 (brief sections 0.4 and 7). Pipelines run within their demo budget.

### nb_ds_00_generate_data (prep, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: asserts at least 500,000 rows written; prints the data version; writes a `ds.run_log` row.
- [ ] Verify-in-Fabric items resolved (section below).

### nb_ds_01_spark_ml (Demo 1, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: test AUC between 0.70 and 0.85 (asserted); the run carries the five standard tags (asserted).
- [ ] Verify-in-Fabric items resolved.

### nb_ds_02_data_wrangler (Demo 2, Spark with pandas sample)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: 0 duplicates, 4 `employment_type` values, 0 missing `annual_income` (all asserted); `lr_wrangled` beats `lr_baseline_raw` on test AUC (asserted).
- [ ] Verify-in-Fabric items resolved.

### nb_ds_03_mlflow_registry (Demo 3, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: version 1 registered with a signature and four version tags (asserted). The run has `data_version` and `git_commit`. The assertion only checks that `git_commit` is non-empty, so `n/a` passes. Confirm a real value is shown (see review item 3 below).
- [ ] Verify-in-Fabric items resolved.

### nb_ds_04_automl_synapseml (Demo 4, Spark)

- [ ] Pre-run with `run_automl = True` completed, and `automl_flaml_120s` exists.
- [ ] Live setting (`run_automl = False`) runs top to bottom in under 3 minutes on F4. Measure it; it is not measured yet.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: `lgbm_synapseml_full` beats v1 on test AUC (asserted); version 2 registered with the challenger tags.
- [ ] Verify-in-Fabric items resolved.

### nb_ds_05_batch_scoring (Demo 5, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: rows for the score date equal the loan count (asserted), so a second run shows the same count (`before` on the second run equals `after` on the first); every score row has model version, score date and run ID (asserted); the exit JSON is returned.
- [ ] Verify-in-Fabric items resolved.

### pl_ds_monthly_scoring (Demo 5 pipeline)

- [ ] Baseline run (`score_date = 2025-11-30`) and live run (`score_date = 2025-12-31`) both succeed, within the Demo 5 budget of 6 minutes.
- [ ] Outputs saved: the completed baseline run stays in the Monitoring hub.
- [ ] Acceptance: `drift_status = ok` takes the False branch; a rerun leaves the row count unchanged.
- [ ] Verify-in-Fabric items resolved.

### nb_sas_00_generate_data (prep, Python)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved, including the printed expected counts (the answer key for `nb_sas_02`).
- [ ] Acceptance: record length 53 on every earnings line (asserted); CRA rows 200,000 (asserted); `is_illustrative` true on every plan row (printed).
- [ ] No Verify-in-Fabric items (grep).

### nb_sas_01_import (Demo 6, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4 (see review item 5).
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: bronze rows equal file lines, 1,000,000, seeded duplicates included (asserted); partition 2025 present; XPT loads with string columns.
- [ ] No Verify-in-Fabric items (grep). Not executed yet.

### nb_sas_02_validate (Demo 7, Spark)

- [ ] Runs top to bottom in under 3 minutes on F4.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: each rule count equals its seeded anomaly count, exactly (asserted); control totals balance (asserted).
- [ ] No Verify-in-Fabric items (grep). Not executed yet.

### nb_sas_03_statistics (Demo 8, Python)

- [ ] Runs top to bottom in under 3 minutes on F4, on 2 vCores and 16 GB.
- [ ] Outputs saved and visible after reopening the notebook.
- [ ] Acceptance: unit test passes; the Excel file opens with three sheets; DuckDB and pandas results are equal (asserted).
- [ ] No Verify-in-Fabric items (grep).

### nb_sas_04_projection (Demo 9, Python)

- [ ] Runs top to bottom in under 3 minutes on F4, on 2 vCores and 16 GB.
- [ ] Outputs saved, including the SHA-256 of the interface file.
- [ ] Acceptance: every interface line is 40 characters (checked); the SHA-256 is printed.
- [ ] No Verify-in-Fabric items (grep).

### nb_sas_05_reconcile (Demo 9, Python)

- [ ] Runs top to bottom in under 3 minutes on F4, on 2 vCores and 16 GB.
- [ ] Outputs saved, including the broken-version differences and the fixed-version PASS.
- [ ] Acceptance: `RECONCILIATION PASS` after the fix (asserted); the interface file is byte-equal to the reference.
- [ ] No Verify-in-Fabric items (grep).

### pl_oca_annual (Demo 9 pipeline)

- [ ] Pre-run succeeds, within the Demo 9 budget of 7 minutes. A live run with `scenario = B` is optional, if time allows.
- [ ] Outputs saved: the completed run stays in the Monitoring hub, with `act_reconcile` showing `RECONCILIATION PASS` and the SHA-256.
- [ ] Acceptance: five notebook activities green; `act_alert` did not run.
- [ ] Verify-in-Fabric items resolved.

## Verify in Fabric (consolidated)

Every item from a grep for "Verify in Fabric" in `notebooks/` and `pipelines/`, grouped by file. The grep found 22 lines: 15 in the notebooks, 6 in `pl_ds_monthly_scoring.md` (five items and its heading), and 1 in `pl_oca_annual.md` (its heading only).

### nb_ds_00_generate_data.ipynb

- [ ] nb_ds_00_generate_data.ipynb: `customers_path` resolves to the `lh_silver` customers shortcut. The name `silver_customers` is an assumption; schema-enabled lakehouses may need `Tables/<schema>/<table>`. If unreachable, the notebook falls back to generator IDs and says so.
- [ ] nb_ds_00_generate_data.ipynb: `data_gen` is importable in the session. Put it in the environment or the notebook resources.
- [ ] nb_ds_00_generate_data.ipynb: `createDataFrame` from pandas maps the dates and the explicit schema under the Arrow path; total run under 3 minutes on F4.

### nb_ds_01_spark_ml.ipynb

- [ ] nb_ds_01_spark_ml.ipynb: `StringIndexer(handleInvalid="keep")` accepts null `rate_type`, and the baseline test AUC is inside 0.70 to 0.85.
- [ ] nb_ds_01_spark_ml.ipynb: `mlflow.spark.log_model(..., artifact_path=..., signature=...)` works on the Fabric MLflow version. If the workspace uses MLflow 3, the model is a LoggedModel; metrics, tags and artifacts still show on the run.

### nb_ds_02_data_wrangler.ipynb

- [ ] nb_ds_02_data_wrangler.ipynb: the Data Wrangler export (generated function, one-hot dtype, index) equals `clean_loan_book` on the sample. The check runs only when an export exists. If dtypes differ, adjust the export, not the helper.
- [ ] nb_ds_02_data_wrangler.ipynb: the pandas-on-Spark `median` on the full table is computed in the cluster; the income fill is close to the sample median (not asserted).
- [ ] nb_ds_02_data_wrangler.ipynb: `lr_wrangled` beats `lr_baseline_raw` on test AUC. If the acceptance cell fails, tune the generator, not the cleaning step.

### nb_ds_03_mlflow_registry.ipynb

- [ ] nb_ds_03_mlflow_registry.ipynb: the workspace uses the classic run-to-model flow or the MLflow 3 LoggedModel flow; `search_runs`, `search_model_versions` (name filter) and `set_model_version_tag` behave the same on the Fabric registry.

### nb_ds_04_automl_synapseml.ipynb

- [ ] nb_ds_04_automl_synapseml.ipynb: FLAML's nested trials appear under `automl_flaml_120s` in `exp_ds_credit_risk`. `use_spark` stays off unless it speeds up F4.
- [ ] nb_ds_04_automl_synapseml.ipynb: `LightGBMClassifier` with `dataTransferMode="bulk"`, `ComputeModelStatistics`, `getFeatureImportances()` and `mlflow.spark` logging of the LightGBM PipelineModel work on this runtime. Importance names fall back if the counts differ.
- [ ] nb_ds_04_automl_synapseml.ipynb: `lgbm_synapseml_full` beats v1 on test AUC. The side-by-side cell asserts it. Live runtime with `run_automl = False` is under 3 minutes.

### nb_ds_05_batch_scoring.ipynb

- [ ] nb_ds_05_batch_scoring.ipynb: the `MLFlowTransformer` output for the Spark PipelineModel is a double (the scores cell casts it). If PREDICT returns a struct for this flavor, cast the probability field instead.
- [ ] nb_ds_05_batch_scoring.ipynb: `replaceWhere` on the first write (the table is partitioned by `score_date`), and the row count stays the same on a second run.
- [ ] nb_ds_05_batch_scoring.ipynb: `notebookutils.notebook.exit(...)` returns the JSON string as the Notebook activity's `exitValue`, so `json(activity(...).output.exitValue).drift_status` resolves.

### pl_ds_monthly_scoring.md

- [ ] pl_ds_monthly_scoring.md: the Notebook activity auto-populates `model_name`, `model_version` and `score_date` from the tagged parameter cell in `nb_ds_05_batch_scoring`, and the typed Int `model_version` is accepted.
- [ ] pl_ds_monthly_scoring.md: `json(activity('Score loan book').output.exitValue).drift_status` resolves in the If Condition; `ok` takes the False branch.
- [ ] pl_ds_monthly_scoring.md: the Teams activity connection is created in the workspace (without it, activities 3 and 4 show as inactive). No webhook URLs or secrets in the pipeline definition.
- [ ] pl_ds_monthly_scoring.md: `pipeline().RunId` is available in the failure message.
- [ ] pl_ds_monthly_scoring.md: the monthly schedule passes `score_date` correctly when it is empty (the activity 1 expression covers that case).

### pl_oca_annual.md (items under its "Verify in Fabric" heading; the grep matched only the heading)

- [ ] pl_oca_annual.md: nb_sas_03_statistics, nb_sas_04_projection and nb_sas_05_reconcile run on the Python engine (2 vCores, 16 GB) in this tenant, not on a Spark session.
- [ ] pl_oca_annual.md: base parameter types are right (`record_year` and `horizon` as Int, the rest as String). Fabric rejects a mismatch at run time.
- [ ] pl_oca_annual.md: the Teams or Outlook connection is authorised for the presenter's account.
- [ ] pl_oca_annual.md: `@pipeline().RunId` and `@pipeline().parameters.*` resolve in the activity settings view, not only in the JSON.

### nb_sas_00 to nb_sas_05

- [ ] No "Verify in Fabric" items in these six notebooks (grep). Their open risks are listed in "Added by this review" below.

### From brief section 4 (not in the notebooks)

- [ ] Demo 3: the workspace is on the MLflow 3 tracking experience (LoggedModel) or the classic flow; the brief's deck works with both.
- [ ] Demo 4: FLAML `use_spark=True` and `n_concurrent_trials` on F4. Leave them off if they slow the run.
- [ ] Demo 4: `mlflow.spark` logging of the SynapseML model works, and PREDICT in `nb_ds_05_batch_scoring` accepts it.

### Added by this review (not labelled in the notebooks)

- [ ] nb_sas_03_statistics.ipynb and nb_sas_04_projection.ipynb: `write_deltalake(..., mode='overwrite', predicate=...)` creates the gold table on the first run, when the table does not exist yet.
- [ ] nb_sas_05_reconcile.ipynb: the `write_deltalake` predicate overwrite into `oca.dq_results`, which Spark created, keeps the column types (`record_year`, `count`, `file_hash_match`).
- [ ] nb_sas_01_import.ipynb: the `Window.orderBy` line-number step runs within budget on F4 (it uses a single task).
- [ ] nb_ds_00_generate_data.ipynb: the customer-ID sample is the same on every run (`distinct().limit()` has no ordering).

## Decisions to confirm before the session

Each point is stated as a fact. The status line shows what was checked against the notebooks, the pipeline files and the repo.

- [ ] **(a) Demo 4 registers the SynapseML model as version 2, not the better of AutoML and SynapseML.** The model registered is `lgbm_synapseml_full` (`mlflow.spark` flavor), tagged `validation_status = challenger`. The FLAML best model is kept as the comparison run `automl_flaml_120s` and is not registered. *Status: confirmed.* The markdown above the register cell in `nb_ds_04_automl_synapseml` gives the reason: `nb_ds_05_batch_scoring` scores with `MLFlowTransformer` on the Spark flavor. That is the notebook's stated reason and it is untested here. The brief's Demo 4 step 5 (register the better of the two) and step 6 (log the FLAML model as sklearn/LightGBM for endpoints) differ from the notebook; step 6 is not in `nb_ds_04`.
- [ ] **(b) `nb_ds_04` runs about 4 minutes with `run_automl = True` and under 3 minutes with `False`.** *Status: corrected.* The notebook states "AutoML about 2 minutes, then LightGBM" (markdown above the AutoML cell) and expects under 3 minutes with `run_automl = False` (last markdown cell). No notebook states the 4-minute total. The AutoML budget is 120 seconds (`automl_time_budget = 120`), and the 4 minutes is an estimate that adds LightGBM and setup. The notebooks have no saved outputs, so both figures must be measured on F4. The parameter default is `run_automl = True`, so a live run with defaults is over the 3-minute rule.
- [x] **(c) `nb_sas_01_import` and `nb_sas_02_validate` were executed in Fabric.** *Status: resolved on November 26, 2026.* `nb_sas_01` took 107 s and `nb_sas_02` 72 s; both passed their acceptance checks and ran again inside `pl_oca_annual`. The stored notebooks still have no saved outputs. The Part I notebooks `nb_ds_00` to `nb_ds_04` ran only in the first rehearsal tenant; `nb_ds_05` and `pl_ds_monthly_scoring` have not run.
- [x] **(d) The slide 25 `%stats` macro now matches the repo.** *Status: resolved.* The deck had `silver.&prog._earn`, `var total_earn` and `mean_earn`/`sum_earn`. Slide 25 in the v3 copy now shows `silver.silver_earnings`, `var total_earn contrib_ee` and the columns `mean_total_earn`, `median_contrib_ee`, `sum_contrib_ee`, as in `sas/03_stats_macro.sas` and `nb_sas_03_statistics`. The deck stays outside the repo.
- [ ] **(e) The loan-book generator is tuned for AUC, so the brief's coefficients 0.5 and 0.4 are not used.** *Status: corrected.* Only the loan-book generator is AUC-tuned: `data_gen/gen_loan_book.py` sets `NOISE_SD = 2.0`, `UTIL_FLAG_COEF = 2.0` and `LTV_FLAG_COEF = 1.2` (lines 50 to 52), with a comment at lines 47 to 49 that says they were tuned against the brief's acceptance checks. The brief's 0.5 (utilization above 0.9) and 0.4 (LTV above 0.85) are therefore not used. The earnings generator (`data_gen/gen_oca_files.py`) has no AUC target; it is not part of this decision.
