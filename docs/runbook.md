# Demo runbook · OSFI Session 3

**Session:** Microsoft Fabric for Data Scientists & SAS to Python · Thursday, October 22, 2026 · 9:30 to 11:30 a.m. ET (Teams, recorded) · **Presenter:** Nicolas Soukoff

This is the click-by-click script for the nine live demos. Each demo gives its deck slide, time budget, click path, what to say, the fallback and the acceptance check the audience can see. Every notebook is pre-run and keeps its outputs, so a stalled step is answered by narrating the saved output. Never debug live. All data is synthetic: `SYNTHETIC DATA · for training only · no OSFI or OCA data`.

Sources: `docs/demo-build-brief.md` sections 4, 5 and 8, the notebooks, and the two pipeline definitions. Paths below are repo paths.

**Also read:** [`speaker-guide.md`](speaker-guide.md) for the prescriptive script with the meaning of every action, and [`build-log.md`](build-log.md) for the real workspace, item IDs, URLs, run IDs and measured timings.

## Status of the live environment (MCAPS tenant)

- Workspace `OSFI-DS-SAS-Dev` on capacity `fabricf4fdw01` (F64, Canada Central; the brief asks for F4, none exists). Direct link: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f
- **Part II (Demos 6 to 9) is built and ran green**, including `pl_oca_annual` (run `51f7eae3-…`, 714 s).
- **Part I (Demos 1 to 5):** items exist, but the notebooks were run only in the first rehearsal tenant (Demos 1 to 4; Demo 4 fails its v2-beats-v1 check; Demo 5 not run).
- The capacity is **paused** after the build. Resume it before rehearsal.

## Measured timings (Part II, Fabric)

| Demo | Item | Measured | Budget | Note |
|---|---|---|---|---|
| 6 | `nb_sas_01_import` | 107 s (warm Spark session) | 7 min | A cold Spark session adds about 3 minutes: start it at 9:00 |
| 7 | `nb_sas_02_validate` | 72 s | 7 min | |
| 8 | `nb_sas_03_statistics` | 10 s | 7 min | Python engine, 2 vCores |
| 9 | `nb_sas_04_projection` | 10 s | 7 min | |
| 9 | `nb_sas_05_reconcile` | 9 s | 7 min | |
| 9 | `pl_oca_annual` | 714 s end to end | 7 min | **Show the pre-run in the Monitoring hub; do not run it live** (two cold Spark starts) |

## Timing

| Demo | Deck slide(s) | Notebook or item | Budget (min) |
|---|---|---|---|
| 1 | After slide 10 | `nb_ds_01_spark_ml` | 7 |
| 2 | After slide 11 | `nb_ds_02_data_wrangler` | 6 |
| 3 | After slides 12–13 | `nb_ds_03_mlflow_registry`, `exp_ds_credit_risk`, `ml_ds_credit_risk_pd` | 8 |
| 4 | After slide 14 | `nb_ds_04_automl_synapseml` | 6 |
| 5 | After slide 15 | `nb_ds_05_batch_scoring`, `pl_ds_monthly_scoring` | 6 |
| 6 | After slide 22 | `nb_sas_01_import` | 7 |
| 7 | After slides 23–24 | `nb_sas_02_validate` | 7 |
| 8 | After slides 25–27 | `nb_sas_03_statistics` | 7 |
| 9 | After slide 28 | `nb_sas_04_projection`, `nb_sas_05_reconcile`, `pl_oca_annual` | 7 |

Part I (9:30 to 10:30, Demos 1 to 5) budgets 33 minutes. Part II (10:30 to 11:30, Demos 6 to 9) budgets 28 minutes. The total is 61 minutes. The rest of each hour is deck slides and transitions.

## Before the session

### Items that must exist

1. Dev workspace `OSFI-DS-SAS-Dev` (Option A) with a cross-workspace shortcut to the stand-in `lh_silver` in `OSFI-Workshop-Dev`. **`python -m deploy.deploy` creates all of this** (see README, "Deploy to a new workspace"). The workspace is not Git-connected yet: do it in Workspace settings, Git integration (see `build-log.md` section 6).
2. Environment `env_ds_osfi`, published and attached to the Spark notebooks. Library versions are recorded in the README.
3. Lakehouse `lh_ds` (schemas on), with the shortcut `Tables/silver/customers`.
4. Lakehouse `lh_oca` (schemas on), with `config/` in `Files/config/` and the helper code in `Files/code/` (uploaded by `deploy`).
5. The Python notebooks (`nb_sas_00`, `nb_sas_03` to `nb_sas_05`) read the helpers from `Files/code` and `pyreadstat` from `Files/pylibs`; no manual resource upload.
6. Pipelines `pl_ds_monthly_scoring` and `pl_oca_annual`, created by `deploy` from the definitions in `pipelines/`. The alert branch is a Fail activity until a Teams or Outlook connection is created in the UI.

### Pre-run, in this order (keep every output)

1. `nb_ds_00_generate_data`: writes `ds.loan_book` and prints the data version.
2. `nb_ds_01_spark_ml`, `nb_ds_02_data_wrangler`, `nb_ds_03_mlflow_registry`, then `nb_ds_04_automl_synapseml` with its defaults (`run_automl = True`), then `nb_ds_05_batch_scoring` with its defaults (`score_date = 2025-12-31`). Each step needs the one before it: `nb_ds_04` needs `ds.loan_features`, `nb_ds_05` needs model version 2.
3. `pl_ds_monthly_scoring` with `score_date = 2025-11-30`. This is the baseline for the drift check. Keep the completed run in the Monitoring hub.
4. `nb_sas_00_generate_data`, once. It prints the expected rule counts (the answer key for `nb_sas_02`) and writes the files and reference tables to `lh_oca`.
5. `nb_sas_01_import`, `nb_sas_02_validate`, `nb_sas_03_statistics`, `nb_sas_04_projection`, `nb_sas_05_reconcile`, in that order.
6. `pl_oca_annual` with `record_year = 2025` and `scenario = B`. Keep the completed run in the Monitoring hub. Its `act_reconcile` output must show `RECONCILIATION PASS`.

### Outputs to keep and check

- The printed lines named in each demo's fallback.
- Runs in `exp_ds_credit_risk`: `lr_baseline_raw`, `lr_wrangled`, `automl_flaml_120s` (with nested trials), `lgbm_synapseml_full`.
- Model `ml_ds_credit_risk_pd`: version 1 (`candidate`) and version 2 (`challenger`).
- `ds.loan_scores` rows for 2025-11-30 and 2025-12-31.
- `lh_oca` Files: `outputs/stats_2025.xlsx` and `interface/projection_input_2025_B.txt`, with the SHA-256 printed by `nb_sas_04_projection`.
- Screenshots of each key moment in `docs/screenshots/`. The folder holds only `.gitkeep` today.
- Reopen each notebook after its pre-run and confirm the outputs are still visible.

### Browser tabs, in demo order

1. `nb_ds_01`
2. `nb_ds_02`
3. `nb_ds_03` (added: the brief's tab order in section 8 omits it, but Demo 3 uses it)
4. `exp_ds_credit_risk`
5. `ml_ds_credit_risk_pd`
6. `nb_ds_04`
7. `nb_ds_05`
8. `pl_ds_monthly_scoring`
9. `lh_oca` Files
10. `nb_sas_01`
11. `nb_sas_02`
12. `nb_sas_03`
13. `nb_sas_04`
14. `nb_sas_05`
15. `pl_oca_annual` (Monitoring hub)

Thursday 9:00: start a Spark session in `nb_ds_01` (warm start), open the tabs in this order, and check in the Capacity Metrics app that the capacity is not throttled.

## Demo 1 · Notebooks and Spark ML

**Slide:** after slide 10. **Budget:** 7 min. **Item:** `nb_ds_01_spark_ml` (run `lr_baseline_raw` in `exp_ds_credit_risk`).

1. Open `nb_ds_01_spark_ml`. Confirm `env_ds_osfi` is attached and `lh_ds` is the default lakehouse. Start the Spark session. *Say:* "Pinned environment, default lakehouse, Spark session."
2. Run the first code cell (imports and `SEED = 20261022`), then point at the banner under it. *Say:* "Code first, then the banner: synthetic data, for training only."
3. Show the parameter cell (`train_cutoff = "2024-01-01"`), tagged as parameters. *Say:* "The values a pipeline can pass sit in one tagged cell."
4. Run **Read the loan book**. Point at the 10-row table, the row count, the data version and the default-rate chart. *Say:* "The data version is the Delta version of `ds.loan_book`."
5. Run **Out-of-time split**. Point at the train and test counts and default rates. *Say:* "Train before 2024, test from 2024. Out of time, not random."
6. Run **Spark ML pipeline**, then **Fit, score the out-of-time test set, evaluate**. Point at the stages and the metrics line. *Say:* "Imputer, one-hot encoding that keeps unseen categories, scaling, weighted logistic regression."
7. Run **Log the run to `exp_ds_credit_risk`**, then **Acceptance checks**. Point at the run name `lr_baseline_raw`, the AUC and the tags. *Say:* "A named run with the five standard tags, and the model logged with a signature."
8. Switch to the `exp_ds_credit_risk` tab and open `lr_baseline_raw`. *Say:* "The run is in the experiment, not only in the notebook."

**Fallback:** If a cell stalls, stop it and open the saved output of **Acceptance checks** from the pre-run. Narrate `run lr_baseline_raw: test AUC ..., PR-AUC ..., KS ...`, then show the same run in the experiment tab.

**Acceptance (visible):** test AUC printed between 0.70 and 0.85. The run carries owner, purpose, data_version, git_commit and feature_set. The stage seconds in `ds.run_log` total under 3 minutes. (`git_commit` reads `n/a` until `GIT_COMMIT` is set. See the rehearsal checklist.)

## Demo 2 · Data Wrangler

**Slide:** after slide 11. **Budget:** 6 min. **Item:** `nb_ds_02_data_wrangler`.

1. Run **Sample for Data Wrangler (pandas)**. Under the cell, click **Open in Data Wrangler** on `df_sample`. *Say:* "A 50,000-row sample, opened for interactive cleaning."
2. In Data Wrangler, show the **Summary** panel: missing values and distributions. *Say:* "Look at the data before changing it."
3. Apply the steps from the markdown, in order: drop duplicate rows; strip whitespace and lowercase `employment_type`; fill `annual_income` with the median (read it in the Summary panel); one-hot encode `product_type`; replace `self-employed` with `self_employed`. Show the preview before each Apply. *Say:* "Each step is visible before it is applied."
4. Show the generated code panel. Click **Export to notebook** and point at the export in the empty cell below the sample. Point out that `df_sample` is unchanged. *Say:* "The export is code we can version, and the original DataFrame is untouched."
5. Run **Fallback and source of truth**. *Say:* "`clean_loan_book` holds the same steps. The check compares the two on the sample."
6. Run **Apply the same function to all rows (Spark)**. *Say:* "The same function for training and scoring. Features are stored as Delta, not CSV."
7. Run **Acceptance checks**, then **Re-run the Demo 1 pipeline on `ds.loan_features` as `lr_wrangled`** and its acceptance cell. *Say:* "Same pipeline as Demo 1. The feature set is now `wrangled_v1`."

**Fallback:** If Data Wrangler or the export stalls, skip steps 1 to 4 and run **Fallback and source of truth**. The notebook prints that `clean_loan_book` is in use. Narrate the pre-run lines `duplicates after cleaning: 0 · employment_type values: 4 · missing annual_income: 0` and `test AUC: lr_baseline_raw ... → lr_wrangled ...`.

**Acceptance (visible):** duplicates 0. `employment_type` has 4 values. No missing `annual_income`. `lr_wrangled` beats `lr_baseline_raw` on test AUC.

## Demo 3 · MLflow experiments and model registry

**Slides:** after slides 12 and 13. **Budget:** 8 min. **Items:** `nb_ds_03_mlflow_registry`, `exp_ds_credit_risk`, `ml_ds_credit_risk_pd`.

1. Open `nb_ds_03_mlflow_registry`. Run the cell under **Compare runs**. Point at the table: run name, AUC, PR-AUC, KS, feature set and data version. *Say:* "One experiment per question, with named runs."
2. Run **Pick the best run**. Point at the printed rule. *Say:* "Best by test AUC, with the rule printed. Nothing is picked by eye."
3. Run **Register version 1 from the run**. Point at the signature check. *Say:* "A registered model must have a signature, and the notebook checks it."
4. Run **Version tags: validation status, owner, intended use, training table**. *Say:* "Status candidate, owner, intended use, and the exact Delta version the model was trained on."
5. Run **Check the registry entry and print the lineage**. Point at the Lineage block. *Say:* "Notebook, run, data, table and model version in one printout."
6. Open `exp_ds_credit_risk`. In the item list, use **Compare runs** and show the metrics chart. Open `lr_wrangled` and show its parameters, metrics, tags and ROC and calibration artifacts. *Say:* "The same runs, in the experiment UI."
7. Open `ml_ds_credit_risk_pd`, version 1. Show the signature and the tags. *Say:* "The model item shows what was registered, and why."

**Fallback:** If the UI is slow, show the Demo 3 captures in `docs/screenshots/` and narrate the pre-run Lineage block.

**Acceptance (visible):** version 1 exists with a signature and four tags. The run it points to has `data_version` and `git_commit` tags.

## Demo 4 · AutoML and SynapseML

**Slide:** after slide 14. **Budget:** 6 min. **Item:** `nb_ds_04_automl_synapseml`.

1. Open `nb_ds_04_automl_synapseml`. In the parameter cell, set `run_automl = False`. *Say:* "Live, AutoML comes from the saved pre-run, so the notebook stays under three minutes."
2. Run **AutoML with FLAML (pre-run; capped budget)**. Point at the line `reusing pre-run automl_flaml_120s: test AUC ...`. *Say:* "A 120-second budget. Every trial is logged as a nested run." The notebook raises an error if the pre-run is missing.
3. Optional, only if time allows: set `run_automl = True` and `automl_time_budget = 30`, run the sample cell, then the AutoML cell. Point at `fit ... of 30 s budget`. Set `run_automl = False` and `automl_time_budget = 120` again. *Say:* "The time budget is honoured."
4. Run **SynapseML LightGBM on the full Spark DataFrame**, then **Feature importance**. Point at the ComputeModelStatistics table and the importance plot. *Say:* "Distributed LightGBM on Spark, inside the same feature pipeline."
5. Run **Log `lgbm_synapseml_full`**, then **Compare all runs**. *Say:* "Top-level runs only: baseline, wrangled, AutoML and SynapseML."
6. Run **Register the challenger as version 2**, then **v1 versus v2 side by side**. Point at the `challenger` tag and the two columns. *Say:* "A challenger is reviewed before any promotion."
7. Open `ml_ds_credit_risk_pd` and show v1 and v2 with their tags. Open `exp_ds_credit_risk` and show the nested trials under `automl_flaml_120s`. *Say:* "Trials, challenger and registry, in one place."

**Fallback:** AutoML is pre-run, so do not rerun it live if it stalls. Narrate the saved output of **AutoML with FLAML** (`automl_flaml_120s: fit ... of 120 s budget · best ... · test AUC ...`) and the saved **v1 versus v2 side by side** table.

**Acceptance (visible):** v2 beats v1 on test AUC (the side-by-side cell asserts it). The time budget is honoured. Live runtime is under 3 minutes with `run_automl = False` (not yet measured).

## Demo 5 · Batch scoring and the monthly pipeline

**Slide:** after slide 15. **Budget:** 6 min. **Items:** `nb_ds_05_batch_scoring`, `pl_ds_monthly_scoring`, `ml_ds_credit_risk_pd`.

1. Open the `ml_ds_credit_risk_pd` item and select **Apply this model in wizard**. Show the generated code, then cancel. *Say:* "The wizard writes code for us. We keep the curated notebook."
2. Open `nb_ds_05_batch_scoring`. Show the parameter cell: `model_version = 2` and `score_date = "2025-12-31"`. *Say:* "An explicit model version and an explicit score date."
3. Run **PREDICT with an explicit model version** and **Lineage columns and risk bands**. *Say:* "Every score row carries the model name, version, score date and run ID."
4. Run **Idempotent write: replaceWhere on `score_date`**. Point at the before and after counts. Run the notebook a second time. *Say:* "Replace the date, never append. Running twice does not double the rows."
5. Run **Summary**, then **Drift check**. Point at the PSI line. *Say:* "PSI against the previous score date: warn at 0.1, fail at 0.25."
6. Run **Close the scoring run, log the stage, exit with the status for the pipeline**. Point at the exit JSON. *Say:* "The exit value is what the pipeline reads."
7. In the SQL analytics endpoint, run the query from the notebook's UI-moments markdown against `ds.loan_scores`. *Say:* "The scores are queryable from SQL."
8. Open `pl_ds_monthly_scoring`. Show the canvas: score, the If Condition "Drift failed?", the Teams alert on the True branch, the failure alert, and the monthly schedule (Schedule button, Home tab). *Say:* "Score, check, notify. The alert branches are shown, not triggered."
9. Run the pipeline live with `score_date = 2025-12-31` (demo sequence step 2 in `pipelines/pl_ds_monthly_scoring.md`). If time is short, open the pre-run completed run in the Monitoring hub instead. *Say:* "A drift status of ok takes the False branch."

**Fallback:** If the live run or the second notebook run stalls, narrate the saved `PSI vs 2025-11-30: ... → ok` line and the pre-run completed run of `pl_ds_monthly_scoring` (baseline 2025-11-30).

**Acceptance (visible):** the row count is unchanged after the rerun. Every score row has a model version and a score date.

## Demo 6 · Import flat files and SAS datasets

**Slide:** after slide 22. **Budget:** 7 min. **Item:** `nb_sas_01_import` (Spark), `lh_oca` Files.

1. Switch to the `lh_oca` Files tab. Show `Files/raw/esdc/earnings_2025.txt` and `Files/raw/cra/cra_2025.xpt`. *Say:* "Files land as received, in Files/raw."
2. Open `nb_sas_01_import` and show the markdown with `sas/01_import.sas`. *Say:* "This is the SAS INPUT statement. It is reference only and is never run."
3. Run **Layout as data: SAS 1-based positions, Python 0-based colspecs**. Point at the table. *Say:* "The layout is configuration. SAS positions start at 1, Python slices start at 0."
4. Run **Land as received: check the file before reading it**. *Say:* "Every record is 53 characters, checked before we read it."
5. Run the pandas **sample path** (10,000 rows), then the Spark **scale path**. *Say:* "A quick look in pandas, then the same fields at the same SAS positions in Spark."
6. Run **Write `oca.bronze_earnings`**, then the partition check. Point at the row count, which equals the file lines, and the partition `record_year = 2025`. *Say:* "File lines equal table rows. The replaceWhere write gives the same result on a rerun."
7. Run the **CRA XPT** cells. Show the bytes line first, then the latin-1 line. *Say:* "Without an encoding, pandas gives bytes. With latin-1 we get strings."

**Fallback:** If the Spark read or write stalls, narrate the saved output `oca.bronze_earnings: 1,000,000 rows = file lines 1,000,000` and the partition listing from the pre-run.

**Acceptance (visible):** 1,000,000 rows in bronze, seeded duplicates included. Partition 2025 is present. The XPT loads with string columns.

## Demo 7 · Validate: DATA step and PROC SQL in Python

**Slides:** after slides 23 and 24. **Budget:** 7 min. **Item:** `nb_sas_02_validate` (Spark).

1. Show the markdown with `sas/02_validate.sas`. *Say:* "Each rule is a block in the SAS DATA step. The Python version tests every rule on every row."
2. Run **Gotcha: in SAS a missing value is smaller than any number**. Point at the three rows: pandas, SAS and `sas_lt`. *Say:* "SAS flags rows 1 and 2. Pandas flags row 1. Decide which behaviour the rule intends, then test it."
3. Run **Rules as data: `config/validation_rules.json`**. Point at the table. *Say:* "Rules are a table, one row per rule, with its name and kind."
4. Run **Gotcha, live: blanks under `IF empl_earn < 0`**. Point at the two counts. *Say:* "Blanks belong to `missing_empl_earn`, so they are counted once."
5. Run **Apply every rule to every row**, then **Per-rule counts**. Point at the PASS and FAIL table and the word exact. *Say:* "Every seeded anomaly type is caught at its exact count."
6. Run **Write: silver, rejects with the rule name, and dq_results**. *Say:* "Rejects carry the rule name and the run ID. Nothing is dropped silently."
7. Run **Control totals and PROC FREQ**. Point at the balanced flag and the rejects by rule. *Say:* "Bronze equals silver plus distinct rejects."

Expected counts, from `config/validation_rules.json`: `neg_empl_earn` 3,000; `missing_empl_earn` 4,000; `birth_year_range` 2,000; `invalid_province` 2,000; `contrib_above_max` 2,000; `dup_person_year` 2,000.

**Fallback:** If the Spark steps stall, narrate the saved output of **Per-rule counts** (`per-rule counts equal the seeded anomaly counts: exact`) and the control-totals line.

**Acceptance (visible):** each seeded anomaly type is caught at its expected count. The control-total assertion passes.

## Demo 8 · Statistics: PROCs and macros as functions

**Slides:** after slides 25 to 27. **Budget:** 7 min. **Item:** `nb_sas_03_statistics` (Python notebook).

1. Open `nb_sas_03_statistics`. Open the resource meter in the notebook toolbar and point at 2 vCores and 16 GB. *Say:* "A single-node Python engine is enough. No Spark session."
2. Show the markdown with `sas/03_stats_macro.sas`, the `%stats` macro from slide 25. *Say:* "The macro is the input. The function is the output."
3. Show the Copilot prompt in the markdown and the captured Copilot draft. Then run the reviewed **build_statistics** cell. Point at the docstring and the review bullets. *Say:* "Copilot drafts and we review. N counts non-missing values, rounding is half-up, an empty year raises, and the columns follow the gold contract."
4. Run **Unit test: six hand-made rows with one missing value**. *Say:* "One missing value gives n = 2, as PROC MEANS does."
5. Run **PROC MEANS, PROC FREQ and PROC TRANSPOSE in pandas**. Point at the groupby, the crosstab and the pivot. *Say:* "Groupby-agg for PROC MEANS, crosstab for PROC FREQ, pivot for PROC TRANSPOSE."
6. Run **The same statistic in DuckDB SQL**. Point at `identical = True`. *Say:* "The SQL moves almost unchanged, and the two engines agree."
7. Run **Outputs**, then open `Files/outputs/stats_2025.xlsx` in `lh_oca`. Point at the three sheets and the frozen header row. *Say:* "A gold table in Delta, and a workbook in OneLake Files."

**Fallback:** If the Copilot step is unavailable, show the captured draft from `docs/screenshots/`. If the DuckDB cell stalls, narrate the saved line `DuckDB SQL vs pandas: identical = True`.

**Acceptance (visible):** the unit test passes. The Excel file opens with three sheets. The DuckDB and pandas results are equal.

## Demo 9 · Project, export for Fortran, reconcile

**Slide:** after slide 28. **Budget:** 7 min. **Items:** `nb_sas_04_projection`, `nb_sas_05_reconcile`, `pl_oca_annual`.

1. Open `nb_sas_04_projection`. Show the parameters: `record_year = 2025`, `scenario = "B"`, `horizon = 10`. Run **Plan parameters** and point at the `is_illustrative` line. *Say:* "Illustrative plan values, not official CPP, EI or OAS."
2. Run **Groups from silver**, then **Vectorised projection**. *Say:* "One NumPy pass over groups and years, with no loop over rows. The SAS DO loop is the reference."
3. Run **Interface file: 40-character records, right-aligned numerics, trailer with count and total**. Point at the record lengths, the line count and the SHA-256. *Say:* "Fixed width, 40 characters per record, with a trailer count. The SHA-256 is what the other side checks."
4. Open `Files/interface/projection_input_2025_B.txt` in `lh_oca`. *Say:* "This is the file the downstream system reads."
5. Open `nb_sas_05_reconcile`. Run **Step 1: the broken version**. Point at the groups where the median is a half cent (for example x.xx5) and at the failed assertion. *Say:* "Python `round()` on a binary float can flip a half. SAS rounds halves away from zero."
6. Run **Step 2: the fixed version**. Point at PASSES and the printed tolerances, rtol 1e-9 and atol 0.005. *Say:* "Equality is stated with tolerances, and the tolerances are printed on screen."
7. Run **Step 3: the interface file, byte for byte**. Point at byte-equal, the matching SHA-256 values and no differing offset. *Say:* "Byte level for the interface file, with no tolerance."
8. Run **Step 4: the reconciliation record in `oca.dq_results`**. Point at `RECONCILIATION PASS`. *Say:* "The result is stored as a record, not only printed."
9. Open `pl_oca_annual` in the Monitoring hub (pre-run run). Point at the five green notebook activities, `act_alert` not run, and the `act_reconcile` output with `RECONCILIATION PASS` and the SHA-256. *Say:* "One parameterized pipeline, with an alert on failure." Do not trigger a live run: it takes about 12 minutes (measured), well over the 7-minute budget.

**Fallback:** If a live step or the pipeline stalls, stop and open the pre-run `pl_oca_annual` run in the Monitoring hub. Narrate the `act_reconcile` output (`RECONCILIATION PASS` and the SHA-256).

**Acceptance (visible):** reconciliation PASS after the fix. Hashes match. The pipeline run is green.

## After the session

1. Deactivate any model endpoint that was activated for the optional preview in Demo 5. Active endpoints consume capacity units.
2. If the F4 capacity is dedicated to the demo, pause it or scale it down.
3. Confirm that no Teams alert was posted. The alert branches were shown, not triggered.
