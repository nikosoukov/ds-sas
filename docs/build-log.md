# Build log · OSFI Session 3 demo environment

SYNTHETIC DATA · for training only · no OSFI or OCA data. Nothing in this log is a secret: IDs are item identifiers, not credentials.

Build dates: November 25 to 26, 2026. Built with the scripts in `deploy/` through the Fabric REST API, the OneLake DFS API and the Livy API, signed in with the Azure CLI session of the presenter.

## 1. Where it lives

Two tenants were used. The **target** is the MCAPS tenant (Option A, new workspace). Part I was first rehearsed in a **first tenant** while the MCAPS capacity was not available; those results are recorded separately and were not re-run in MCAPS.

| | MCAPS tenant (target) | First tenant (Part I rehearsal) |
|---|---|---|
| Tenant ID | `ac1c9a59-3e53-4771-a9c3-bfe388f15572` | `72f988bf-86f1-41af-91ab-2d7cd011db47` |
| Dev workspace `OSFI-DS-SAS-Dev` | [`5920e6b4-3699-4e9d-a190-16256cf4cd3f`](https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f) | `da393242-5607-47ca-8f50-b415cd7e1c3f` |
| Stand-in workspace `OSFI-Workshop-Dev` | `9ca88740-3e71-48f6-bfd8-0a43a5606c81` | `e9309922-8e21-4b7b-b9e3-0a43f5bf4c91` |
| Capacity | `fabricf4fdw01`, **F64, Canada Central** | `Trial-20261026T044650Z-…`, FTL64, West Central US |

### Deviations from the brief (section 0)

- **Not F4.** The brief asks for an F4 in Canada Central. Neither tenant has one. MCAPS uses an existing **F64 in Canada Central** (same region, larger size). The first tenant used a trial FTL64 in West Central US. Deck slide 16 still says "F4 capacity in Canada Central"; the architecture slide is unchanged.
- **Capacity state.** The F2 `fcupizagkpvpwpk` in MCAPS was paused, so `deploy` now picks an **Active** capacity only. The F64 was paused again after the build, at the presenter's request. It must be resumed before the session.
- **Stand-in for Tuesday's `lh_silver`.** `OSFI-Workshop-Dev/lh_silver` holds a synthetic `silver.customers` Delta table (350,000 customer IDs, `C` plus 8 digits). It is labelled as a stand-in. `lh_ds` reaches it through a **cross-workspace OneLake shortcut**: `Tables/silver/customers`.

## 2. Items created (MCAPS tenant, workspace `5920e6b4-…`)

Names are the deck names from brief section 3. Open any item at `https://app.fabric.microsoft.com/groups/<workspace>/<kind>/<id>`.

| Item | Type | ID |
|---|---|---|
| `lh_ds` | Lakehouse, schemas on | `730a15fa-b9d4-48b9-b345-d51a5042a0f7` |
| `lh_oca` | Lakehouse, schemas on | `41279361-2844-48af-a5fd-5e101730b790` |
| `lh_silver` (in `OSFI-Workshop-Dev`) | Lakehouse, schemas on | `79ca11d6-e6ca-4f47-a2d0-a0fa91d808d6` |
| `env_ds_osfi` | Environment (published) | `65e38b23-d435-479e-885f-69d5aa3a8d32` |
| `nb_ds_00_generate_data` | Notebook (Spark) | `f9267808-8ae4-4d61-9a7e-543f19bb87bd` |
| `nb_ds_01_spark_ml` | Notebook (Spark) | `c5d73ec1-cd6f-450c-8fa0-bf844daece26` |
| `nb_ds_02_data_wrangler` | Notebook (Spark) | `3685243b-c1b9-4a47-949e-875bb4c91339` |
| `nb_ds_03_mlflow_registry` | Notebook (Spark) | `738b89cf-aa22-4512-9745-561f209ad3c0` |
| `nb_ds_04_automl_synapseml` | Notebook (Spark) | `d02769d8-2a5f-4a98-8057-a75d2c3a00fe` |
| `nb_ds_05_batch_scoring` | Notebook (Spark) | `1f140223-9247-44c6-9ae6-9251efded5a3` |
| `nb_sas_00_generate_data` | Notebook (**Python**) | `114f737f-4a0f-457e-8d0e-72f6540764b1` |
| `nb_sas_01_import` | Notebook (Spark) | `2966658e-ad11-4876-8805-c13b0114418d` |
| `nb_sas_02_validate` | Notebook (Spark) | `77a25266-137d-47a1-8e27-e1cf5df1cac2` |
| `nb_sas_03_statistics` | Notebook (**Python**) | `44f5603f-0190-484c-a467-8d0f454cbf60` |
| `nb_sas_04_projection` | Notebook (**Python**) | `473409ad-a3c8-4aea-832e-b780e7c9ae31` |
| `nb_sas_05_reconcile` | Notebook (**Python**) | `158dca66-cffc-4fdf-bbef-4843fbbbf477` |
| `pl_ds_monthly_scoring` | Data pipeline | `59b79811-1031-4196-9185-17fdd3383bec` |
| `pl_oca_annual` | Data pipeline | `33ca0b3d-0283-46a0-952f-86d5a35d28b2` |
| `zz_exec_runner` | Helper notebook (build tool, delete before the session) | see Fabric |

Every notebook has its default lakehouse attached (`lh_ds` for `nb_ds_*`, `lh_oca` for `nb_sas_*`). Spark notebooks also have `env_ds_osfi`. The four Python notebooks use the Python runtime, not Spark.

Not created in MCAPS (Part I only): `exp_ds_credit_risk` and `ml_ds_credit_risk_pd` exist in the **first tenant**, created by the Part I runs there.

### Helper delivery

- Spark notebooks import `ds_helpers`, `oca_helpers` and `data_gen` from the **Environment wheel** (`ds_sas_helpers-0.1.0`, built with `python -m pip wheel . --no-deps`).
- Python notebooks cannot take notebook "builtin" resources through the REST API, so the same code is uploaded to `Files/code` (and `config/` to `Files/config`) in both lakehouses. The bootstrap cell adds `/lakehouse/default/Files/code` to `sys.path`.
- `pyreadstat` is missing from the Fabric Python runtime, so `deploy` vendors its Linux wheel to `Files/pylibs` (no `%pip` in any demo notebook).

### Library versions observed (README keeps the table)

- **Python runtime (notebooks nb_sas_00, 03, 04, 05):** Python 3.11.15, pandas 2.1.4, numpy 1.26.4, pyarrow 17.0.0, duckdb 1.2.2, deltalake 0.18.2, openpyxl 3.1.2, scikit-learn 1.5.0, matplotlib 3.8.2. pyreadstat is vendored (1.3.8).
- **Spark runtime 1.3 (`env_ds_osfi`):** Spark 3.5.5, PySpark 3.5.1, Python 3.11.8, pandas 2.1.4, numpy 1.26.4, pyarrow 14.0.2, scikit-learn 1.2.2, mlflow-skinny 2.12.2, SynapseML 1.1.3, FLAML 2.7.0, LightGBM 4.3.0, XGBoost 2.0.3, SHAP 0.42.1, matplotlib 3.8.0, scipy 1.11.4, plus `ds-sas-helpers 0.1.0`.
- The Environment pins the runtime (1.3) and the helpers wheel. The other libraries come from the runtime, so their versions follow it.

## 3. Runs

All Part II runs are in the MCAPS tenant. Durations are what Fabric reported.

### Part II · SAS to Python (Demos 6 to 9)

| Step | How it ran | Result | Duration |
|---|---|---|---|
| `nb_sas_00_generate_data` | Python runtime | 1,000,000 earnings lines at 53 chars; 200,000 CRA rows; 13 provinces; 40 plan rows, `is_illustrative` true | 34 s |
| `nb_sas_01_import` | Spark session | bronze 1,000,000 = file lines; partition `record_year=2025`; XPT 200,000 rows with string columns | 107 s |
| `nb_sas_02_validate` | Spark session | per-rule counts exact (3,000 / 4,000 / 2,000 / 2,000 / 2,000 / 2,000); bronze 1,000,000 = silver 985,000 + 15,000 rejects | 72 s |
| `nb_sas_03_statistics` | Python runtime | unit test passes; DuckDB equals pandas; 26 gold rows; workbook with 3 sheets, frozen header | 10 s |
| `nb_sas_04_projection` | Python runtime | 1,560 projection rows; interface file 1,561 lines of 40 chars; SHA-256 `8657643b…f797` | 10 s |
| `nb_sas_05_reconcile` | Python runtime | wrong rounding differs on 3 of 26 groups, fixed version PASSES; byte-equal; **RECONCILIATION PASS** | 9 s |
| **`pl_oca_annual`** (`record_year` 2025, `scenario` B) | Jobs API, pipeline | **Completed**, run `51f7eae3-b165-4c1e-ba89-a845a6287b5b` | 714 s |

`pl_oca_annual` activities: `act_import` 291 s, `act_validate` 297 s, `act_statistics` 37 s, `act_projection` 36 s, `act_reconcile` 36 s, all Succeeded; `act_alert` did not run.

**Timing finding.** The two Spark activities each pay a cold session start (about 3 minutes each at the time of the run), so the whole pipeline took about 12 minutes against the 7-minute Demo 9 budget. **Do not run it live. Show the pre-run in the Monitoring hub.** The notebooks themselves run well under 3 minutes once a session is warm.

Failed attempts, kept for the record: `pl_oca_annual` run `4e1c57f5-…` and `nb_sas_01_import` run `9df328f2-…` failed with `CapacityNotActive` because the F64 had been paused by the tenant. The capacity was resumed and the pipeline was re-run.

### Part I · Data Science (first tenant, trial capacity)

Run through a Livy Spark session on `lh_ds` with `env_ds_osfi` attached, so outputs could be captured. Not re-run in MCAPS.

| Notebook | Result | Duration |
|---|---|---|
| `nb_ds_00_generate_data` | `ds.loan_book` 500,000 rows; 350,000 customer IDs sampled from the shortcut; data version 0 | 65 s |
| `nb_ds_01_spark_ml` | `lr_baseline_raw` test AUC **0.8279**, PR-AUC 0.1746, KS 0.5010; 5 standard tags | 113 s |
| `nb_ds_02_data_wrangler` | 0 duplicates; 4 `employment_type` values; 0 missing income; `lr_wrangled` AUC **0.8306** beats the baseline | 103 s |
| `nb_ds_03_mlflow_registry` | `ml_ds_credit_risk_pd` **v1** registered from `lr_wrangled`, signature present, 4 tags | 43 s |
| `nb_ds_04_automl_synapseml` | **Failed acceptance**: `lgbm_synapseml_full` AUC 0.8214 does not beat v1 (0.8306); FLAML 0.8237 | 394 s |
| `nb_ds_05_batch_scoring`, `pl_ds_monthly_scoring` | **Not run** | not run |

## 4. Acceptance results (brief sections 4 and 5)

| Check | Result |
|---|---|
| Demo 1: AUC 0.70 to 0.85, 5 tags | Pass (0.8279; first tenant) |
| Demo 2: 0 duplicates, 4 employment values, no missing income, `lr_wrangled` beats baseline | Pass (first tenant) |
| Demo 3: v1 with signature and 4 tags | Pass (first tenant) |
| Demo 4: v2 beats v1 | **Fail**: 0.8214 against 0.8306 |
| Demo 4 under 3 minutes live | Not measured; a full run took 394 s |
| Demo 5: idempotent scoring, drift check | Not run |
| Demo 6: 1,000,000 bronze rows, partition 2025, XPT strings | **Pass** |
| Demo 7: exact anomaly counts, control totals | **Pass** |
| Demo 8: unit test, 3-sheet Excel, DuckDB equals pandas | **Pass** |
| Demo 9: reconciliation PASS, matching SHA-256, green pipeline | **Pass** |

The slide 31 items marked Tested are backed by these runs. The raw outputs are in [`docs/evidence/part2-run-outputs.md`](evidence/part2-run-outputs.md) and [`docs/evidence/part1-run-outputs.md`](evidence/part1-run-outputs.md). Run records are in `docs/evidence/runs.jsonl`.

## 5. Problems found while running in Fabric, and the fix

| Symptom | Cause | Fix |
|---|---|---|
| Python notebook: `No module named pyreadstat` | Not in the Fabric Python runtime | Vendored Linux wheel in `Files/pylibs`, added to `sys.path` |
| Delta write from a Python notebook: `Unable to rename file` | Writes through the `/lakehouse/default` mount fail with delta-rs | New `oca_helpers.lakeio`: abfss URI plus the notebook's own token; local paths unchanged for pytest |
| `nb_ds_00`: `No module named data_gen` | `data_gen` was not in the wheel | Added to the packaging (`pyproject.toml`) |
| Notebook read the shortcut at `Tables/silver_customers` | Schema-enabled lakehouse path is `Tables/silver/customers` | Default path updated |
| Environment publish: `SparkSettingsComputeExceedsPoolLimit` | Hard-coded 8-core nodes, up to 32 cores, on a 16-core pool | Default 4-core nodes, 2 executors; `OSFI_SPARK_NODE=medium` for larger capacities |
| Deploy picked a paused capacity (`CapacityNotActive`, `EndpointNotFound`) | Preferred F2 was paused | Active capacities only; workspaces moved to the active F64 |
| `nb_sas_01`/`02` failed in the harness: no `/lakehouse/default` | Livy sessions have no default mount; a real notebook run does | Harness mounts the default lakehouse and sets `OSFI_LAKE_ROOT` |

## 6. Still to do (needs the presenter or a decision)

1. **Resume the capacity** `fabricf4fdw01` (paused) before rehearsal, and pause it afterwards.
2. **Saved outputs.** The notebooks stored in Fabric have no saved outputs yet. Open each, run it once (the demo fallback), or ask for the captured outputs to be written into them.
3. **Delete `zz_exec_runner`** from the workspace.
4. **Teams or Outlook alert.** Both pipelines have the alert branch as a **Fail** activity, because the Teams/Outlook activity needs a connection created in the UI (no secret is stored). Replace it after creating the connection in the workspace.
5. **Git.** `OSFI-DS-SAS-Dev` is not connected to GitHub. In the workspace: **Workspace settings, Git integration, GitHub**, repo `nikosoukov/ds-sas`, branch `main`, folder `/fabric-ds-sas-workspace`, then commit from Source control.
6. **Part I in MCAPS.** Fix the Demo 4 challenger (v2 must beat v1), then run `nb_ds_00` to `nb_ds_05` and `pl_ds_monthly_scoring`.
7. **Real UI screenshots.** Evidence files were generated from API results and executed notebooks; capture UI screenshots into `docs/screenshots/` during rehearsal.

## 7. Browser tabs for Part II, in demo order

Workspace: `5920e6b4-3699-4e9d-a190-16256cf4cd3f`. Notebook URLs use `synapsenotebooks`.

1. `lh_oca` Files: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/lakehouses/41279361-2844-48af-a5fd-5e101730b790
2. `nb_sas_01`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/synapsenotebooks/2966658e-ad11-4876-8805-c13b0114418d
3. `nb_sas_02`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/synapsenotebooks/77a25266-137d-47a1-8e27-e1cf5df1cac2
4. `nb_sas_03`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/synapsenotebooks/44f5603f-0190-484c-a467-8d0f454cbf60
5. `nb_sas_04`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/synapsenotebooks/473409ad-a3c8-4aea-832e-b780e7c9ae31
6. `nb_sas_05`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/synapsenotebooks/158dca66-cffc-4fdf-bbef-4843fbbbf477
7. `pl_oca_annual`: https://app.fabric.microsoft.com/groups/5920e6b4-3699-4e9d-a190-16256cf4cd3f/pipelines/33ca0b3d-0283-46a0-952f-86d5a35d28b2
8. Monitoring hub (the pre-run `51f7eae3-…`): https://app.fabric.microsoft.com/monitoringhub

Part I tabs (`nb_ds_01`, `nb_ds_02`, `exp_ds_credit_risk`, `ml_ds_credit_risk_pd`, `nb_ds_04`, `nb_ds_05`, `pl_ds_monthly_scoring`) follow the order in `docs/runbook.md`; the experiment and model only exist after Part I is run in this tenant.

## 8. Deck changes (not in this repo)

The customer deck is label-protected and is not committed. A copy was edited and saved outside the repo as `Documents\OSFI\Fabric Data Science and SAS to Python for OSFI - v3.pptx`; the original is untouched.

- **Slide 25:** the macro and function now match `sas/03_stats_macro.sas` and `nb_sas_03_statistics` (`silver.silver_earnings`, `var total_earn contrib_ee`, `mean_total_earn`, `median_contrib_ee`, `sum_contrib_ee`). Font 10 pt so it fits; layout unchanged.
- **Slides 17 and 31:** "In demo" became "Tested" only where a real Fabric run validated the item. Slide 31: 9 items. Slide 17: 5 items (first-tenant Part I runs). A legend line explains the check mark.
- **Slide 16:** unchanged. It still says F4 in Canada Central; the demo used the F64 in Canada Central (MCAPS) after a trial FTL64 in West Central US (first tenant).
