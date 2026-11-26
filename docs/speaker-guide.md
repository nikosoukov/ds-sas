# Speaker guide · prescriptive steps and what each action means

SYNTHETIC DATA · for training only · no OSFI or OCA data.

Use this guide on stage. For every demo you get the cue, the exact actions, a one-line script, and **what the action means**, so you can answer "why did you do that?" without notes. The click path with fallbacks is in [`runbook.md`](runbook.md); IDs and URLs are in [`build-log.md`](build-log.md).

**Audience:** the Office of the Chief Actuary. Many are SAS programmers. Part II is the part to land well: it answers "can we trust Python to give the same numbers as SAS?" The honest answer on screen is **yes, and here is the proof**.

## Ground rules (read once)

1. **Never debug live.** If a cell stalls, scroll to its saved output and narrate it. Say: "This is the output from this morning's run."
2. **Name the platform decisions out loud.** Each demo has one: Spark for scale, a Python notebook for single-node work, Delta for storage, a pipeline for scheduling.
3. **Say "synthetic" and "illustrative" early.** The banner is in every notebook. The plan parameters are labelled `is_illustrative`, not official CPP, EI or OAS values.
4. **Show the SAS first, then the Python.** SAS is reference only and is never run.
5. **Land every demo on one number or one word** (listed at the end of each demo): that is what the audience remembers.

## Before you go on stage (15 minutes)

| Do | What it means |
|---|---|
| Resume the Fabric capacity and wait about a minute | A paused capacity makes every run fail with `CapacityNotActive` |
| Open the browser tabs in the order of `build-log.md` section 7 | You never search for an item on stage |
| Start a Spark session in `nb_sas_01_import` (and `nb_ds_01_spark_ml` for Part I) | A cold Spark session takes about 3 minutes; a warm one starts in seconds |
| Reopen every notebook once and check the outputs are visible | The outputs are your fallback |
| Open the Monitoring hub on the pre-run of `pl_oca_annual` | The full pipeline takes about 12 minutes because of two cold Spark starts, so it is shown, not run |

---

# Part II · SAS to Python (Demos 6 to 9)

**Spine of the story:** *land it as received, validate it with rules as data, port the statistics as tested functions, project, then prove equality.* Each demo adds one layer of trust.

## Demo 6 · Import flat files and SAS datasets (7 min) · after slide 22 · `nb_sas_01_import`

**Goal:** the audience sees that a fixed-width file and a SAS transport file load into Delta, and that the counts reconcile.

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Open the `lh_oca` tab, go to **Files / raw**. Open `esdc/earnings_2025.txt` and `cra/cra_2025.xpt` | "Files land as received." | The raw file is the evidence. We keep it untouched in OneLake and never edit it, so any number can be traced back to it |
| 2 | Open `nb_sas_01_import`. Show the markdown holding `sas/01_import.sas` | "This is the SAS INPUT statement. It is reference only." | The SAS program is the specification. The Python must do what it does |
| 3 | Run **Layout as data**. Point at the table (`sas_start`, `length`, `python_colspec`) | "SAS counts from 1, Python from 0. The layout is configuration." | The off-by-one between `@11` and `(10, 14)` is the classic migration bug. One config file feeds both worlds, so nobody retypes positions |
| 4 | Run **Land as received**. Point at `record lengths on disk: {53: 1000000}` | "Every one of 1,000,000 records is 53 characters." | A ragged line would shift every field after it. We check before we parse |
| 5 | Run the pandas **sample path** (10,000 rows), then the Spark **scale path** | "Look in pandas, run at scale in Spark." | Pandas is for looking. Spark reads the same positions with `substring` (1-based, like SAS) for the full file |
| 6 | Run **Write `oca.bronze_earnings`** and the partition cell. Point at `1,000,000 rows = file lines 1,000,000` and `record_year=2025` | "File lines equal table rows. Rerun it and nothing doubles." | Reconciling the count is the first control total. Writing with `replaceWhere` on `record_year` makes the notebook idempotent |
| 7 | Run the **CRA XPT** cells. Show the bytes line, then the latin-1 line | "Without an encoding, pandas gives bytes. With latin-1 we get text." | A SAS transport file stores text as bytes. The gotcha is shown once so nobody loses an afternoon to it |

**Land it on:** "1,000,000 lines in the file, 1,000,000 rows in the table."

**If asked:** *Why Delta and not keep the text file?* Delta gives schema, partitions, versions and fast reads; the raw file stays in Files as the record of what arrived.

## Demo 7 · Validate: DATA step and PROC SQL in Python (7 min) · after slides 23 to 24 · `nb_sas_02_validate`

**Goal:** the audience sees SAS missing-value behaviour reproduced on purpose, rules held as a table, and every rejected row traceable.

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Show the markdown with `sas/02_validate.sas` | "Each rule is a block in the DATA step." | Same specification-first pattern as Demo 6 |
| 2 | Run **Gotcha: in SAS a missing value is smaller than any number**. Point at the three rows | "SAS flags the missing value. Pandas does not. Decide which one the rule intends, then test it." | In SAS, `IF x < 0` is true for a missing `x`. In pandas, `NaN < 0` is false. Silently porting the code changes which rows are rejected |
| 3 | Run **Rules as data**. Point at the six rules in the table | "Rules are rows in a table, not lines of code." | An actuary can read, review and change a rule without touching Python. The table is the audit trail |
| 4 | Run **Gotcha, live: blanks under `IF empl_earn < 0`**. Point at 7,000 versus 3,000 | "In SAS this rule would flag 7,000 rows. Ours flags 3,000. The blanks are counted once, by their own rule." | The two numbers show a deliberate choice, not an accident. 4,000 blank values belong to `missing_empl_earn` |
| 5 | Run **Apply every rule** and **Per-rule counts**. Point at the PASS table and the word **exact** | "Every seeded anomaly is caught at its exact count: 3,000, 4,000, 2,000, 2,000, 2,000, 2,000." | We planted the anomalies, so we know the right answer. An exact match is stronger than "looks about right" |
| 6 | Run **Write silver, rejects and dq_results** | "Rejects keep the rule name and the run ID. Nothing is dropped silently." | Quarantine, not deletion. Each rejected row says which rule caught it and in which run |
| 7 | Run **Control totals and PROC FREQ**. Point at `balanced: True` | "Bronze equals silver plus distinct rejects: 1,000,000 = 985,000 + 15,000." | The control-total equation proves no row was lost or invented between stages |

**Land it on:** "1,000,000 = 985,000 + 15,000."

**If asked:** *What if a row breaks two rules?* It appears twice in the rejects (once per rule) and once in the distinct count, which is why the equation uses distinct rejected rows.

## Demo 8 · Statistics: PROCs and macros as functions (7 min) · after slides 25 to 27 · `nb_sas_03_statistics` (Python notebook)

**Goal:** a SAS macro becomes a tested function, in a small single-node engine.

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Open `nb_sas_03_statistics`. Open the resource meter and point at 2 vCores and 16 GB | "This is a Python notebook, no Spark session." | One million rows of statistics do not need a cluster. A small engine is cheaper and starts faster. Use Spark when the data needs it |
| 2 | Show the markdown with the `%stats` macro (slide 25) | "The macro is the input, the function is the output." | A macro is a parameterised program. Its Python equivalent is a function with parameters, a docstring and a test |
| 3 | Show the Copilot prompt and the captured draft, then the reviewed `build_statistics`. Read the review bullets | "Copilot drafts, we review. N counts non-missing values, rounding is half away from zero, an empty year raises." | AI speeds up the first draft. The review catches the SAS-specific meaning (`PROC MEANS N`, `ROUND`). The code is accepted only after it is tested |
| 4 | Run **Unit test: six hand-made rows with one missing value** | "One missing value gives n = 2, exactly as PROC MEANS does." | A test on six rows you can check by hand is worth more than a run on a million you cannot |
| 5 | Run **PROC MEANS, PROC FREQ and PROC TRANSPOSE in pandas** | "groupby for MEANS, crosstab for FREQ, pivot for TRANSPOSE." | The three PROCs you use daily map one-to-one onto pandas calls |
| 6 | Run **The same statistic in DuckDB SQL**. Point at `identical = True` | "The SQL moves almost unchanged, and both engines agree." | PROC SQL users keep their SQL. A second, independent engine agreeing is evidence, not hope |
| 7 | Run **Outputs**. Open `Files/outputs/stats_2025.xlsx` in `lh_oca`. Show three sheets and the frozen header | "A Delta table for the pipeline, an Excel file for the analyst." | Same result, two consumers: other jobs read Delta, people read Excel |

**Land it on:** "26 rows, two engines, identical."

**If asked:** *Do we trust Copilot's code?* No: we trust the test. The review and the unit test are the controls.

## Demo 9 · Project, export for Fortran, reconcile (7 min) · after slide 28 · `nb_sas_04_projection`, `nb_sas_05_reconcile`, `pl_oca_annual`

**Goal:** equality is proven, not assumed: to the cent for statistics, to the byte for the interface file.

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Open `nb_sas_04_projection`. Show the parameter cell (`record_year`, `scenario = "B"`, `horizon = 10`). Run **Plan parameters** and point at `is_illustrative` | "Illustrative values, not official CPP, EI or OAS." | Everything a pipeline may change sits in one cell. The flag keeps synthetic parameters from being mistaken for official ones |
| 2 | Run **Groups from silver** and **Vectorised projection** | "One NumPy pass over groups and years. No loop over rows." | The SAS `ARRAY` and `DO` loop become array arithmetic. 156 groups by 10 years is 1,560 rows computed together |
| 3 | Run **Interface file**. Point at the 40-character record length, the 1,561 lines and the SHA-256 | "Fixed width, 40 characters per record, a trailer with the count and total. The hash is what the other side checks." | A Fortran reader fails on one wrong column. Every line is length-checked before the file is written |
| 4 | Open `Files/interface/projection_input_2025_B.txt` in `lh_oca` | "This is the file the downstream program reads." | Shows the real artefact, not a description |
| 5 | Open `nb_sas_05_reconcile`. Run **Step 1: the broken version**. Point at the rows where the median ends in a half cent and at the failing assertion | "Python `round()` is not SAS `ROUND`. Three groups of 26 are off by one cent." | Halves such as 2422.485 are stored as 2422.4849999. Python rounds the stored value; SAS rounds halves away from zero. The test shows which rows differ and why |
| 6 | Run **Step 2: the fixed version**. Point at PASSES and the printed tolerances | "With the SAS rounding helper, all 26 groups match. The tolerances are on screen: 1e-9 relative, half a cent absolute." | Stating tolerances makes "equal" a defined test, not an opinion |
| 7 | Run **Step 3: byte for byte**. Point at `byte-equal: True` and the two identical SHA-256 values | "No tolerance here. Same bytes, same hash." | For an interface file, close is not good enough. A hash match is the strongest proof of equality |
| 8 | Run **Step 4: the reconciliation record**. Point at `RECONCILIATION PASS` | "The result is stored as a row, not just printed." | A result in `oca.dq_results` can be audited, queried and monitored |
| 9 | Open the Monitoring hub on the pre-run of `pl_oca_annual`. Point at the five green activities, no alert, and the reconcile output | "The whole annual flow is one parameterised pipeline: import, validate, statistics, projection, reconcile. An alert fires on failure." | Orchestration makes the yearly run repeatable. Parameters `record_year` and `scenario` change the run without changing code |

**Land it on:** "PASS. Same hash." Then say the pipeline takes about 12 minutes cold (two Spark session starts), which is why you show the pre-run.

**If asked:** *What proves it matches real SAS?* Today the reference is a stand-in built by an independent implementation (DuckDB for statistics, a separate `Decimal` writer for the file). In a real migration the reference is the output of the SAS program on the SAS server, and the same notebook compares against it.

## Closing Part II (1 minute)

Say: "Layouts, rules and parameters are data. Macros are tested functions. Equality is proven by tolerances and by hashes. Everything ran here, on synthetic data; each notebook takes under two minutes once a session is warm."

---

# Part I · Data Science (Demos 1 to 5)

**Spine of the story:** *reproducible training, a governed registry, then scoring you can rerun safely.*

## Demo 1 · Notebooks and Spark ML (7 min) · after slide 10 · `nb_ds_01_spark_ml`

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Open the notebook. Show `env_ds_osfi` and `lh_ds` attached. Start the session | "Pinned environment, default lakehouse." | The environment fixes library versions, so the run reproduces next month |
| 2 | Run the first cell, then show the banner | "Code first, then the banner." | A markdown first cell can hide the session start. The banner states the data is synthetic |
| 3 | Show the tagged parameter cell | "Pipeline parameters live here." | A tagged cell is what a pipeline overrides |
| 4 | Run **Read the loan book**. Point at the row count, data version and chart | "The data version is the Delta version." | Recording the table version makes the training data reproducible |
| 5 | Run **Out-of-time split** | "Train before 2024, test from 2024." | Time-based splits mimic production, where the model scores the future. Random splits flatter the model |
| 6 | Run **Spark ML pipeline** and **Fit and evaluate** | "Imputer, encoding that keeps unseen categories, scaling, weighted logistic regression." | Weighting handles the 3 percent default rate. The pipeline is one object, so training and scoring share steps |
| 7 | Run **Log the run**. Point at `lr_baseline_raw`, the AUC (about 0.83) and the five tags | "A named run with five standard tags, and a signature." | Tags make runs searchable and auditable. The signature defines the model's inputs |
| 8 | Open `exp_ds_credit_risk` and `lr_baseline_raw` | "The run is in the experiment, not only the notebook." | The experiment is the shared record |

**Land it on:** "AUC about 0.83, five tags."

## Demo 2 · Data Wrangler (6 min) · after slide 11 · `nb_ds_02_data_wrangler`

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Run **Sample for Data Wrangler**. Click **Open in Data Wrangler** | "A 50,000-row sample." | Wrangle on a sample. Never click through 500,000 rows |
| 2 | Show the Summary panel | "Look before you change." | Missing values and odd categories are visible immediately |
| 3 | Apply the five steps from the markdown, previewing each | "Each step is visible before it applies." | The preview prevents a silent mistake |
| 4 | Show the generated code and **Export to notebook** | "The export is code we can version." | Point-and-click becomes reviewable code. The original DataFrame is untouched |
| 5 | Run **Fallback and source of truth** | "`clean_loan_book` holds the same steps." | The function is the source of truth and a safety net if the UI stalls |
| 6 | Run **Apply to all rows (Spark)** | "Same function for training and scoring. Features are Delta, not CSV." | The same cleaning at scoring time avoids training-serving skew |
| 7 | Run the `lr_wrangled` cells | "Same pipeline as Demo 1, new feature set." | AUC moves from 0.828 to 0.831: cleaning helps a little, and the run proves it |

**Land it on:** "0 duplicates, 4 employment values, a better AUC."

## Demo 3 · MLflow experiments and registry (8 min) · after slides 12 to 13 · `nb_ds_03_mlflow_registry`

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Run **Compare runs** | "One experiment per question." | Every candidate sits in one table |
| 2 | Run **Pick the best run** | "Best by test AUC, rule printed." | A deterministic rule beats picking by eye |
| 3 | Run **Register version 1** | "A registered model must have a signature." | The registry is a controlled catalogue |
| 4 | Run **Version tags** | "Candidate, owner, intended use, training table." | Governance: who owns it, what it may be used for, what data it learned from |
| 5 | Run **Lineage** | "Notebook, run, data, table, model version." | One printout traces a score back to its data |
| 6 | In `exp_ds_credit_risk` use **Compare runs**, then open `lr_wrangled` | "The same runs, in the UI." | Parameters, metrics, tags and plots for review |
| 7 | Open `ml_ds_credit_risk_pd` v1 | "What was registered, and why." | The model item is the audit view |

**Land it on:** "Version 1 is a candidate, not approved."

## Demo 4 · AutoML and SynapseML (6 min) · after slide 14 · `nb_ds_04_automl_synapseml`

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | Set `run_automl = False` | "AutoML comes from the pre-run." | Keeps the live notebook under three minutes |
| 2 | Run the AutoML cell | "A 120-second budget, every trial logged." | AutoML is a baseline with a capped budget, reviewed like any model |
| 3 | Run **SynapseML LightGBM** and **Feature importance** | "Distributed LightGBM on Spark." | Same model family, distributed over the cluster for larger data |
| 4 | Run **Compare all runs** | "Baseline, wrangled, AutoML, SynapseML." | A fair comparison on one test set |
| 5 | Run **Register version 2** and the side-by-side | "A challenger, tagged, reviewed before promotion." | Challenger beats champion on evidence, then humans decide |
| 6 | Show v1 and v2 in the model item | "Two versions, two tags." | Rollback stays possible |

**Status to know before you present:** in the rehearsal the challenger scored 0.8214 against v1's 0.8306, so the side-by-side check fails. Fix this before demoing Demo 4, or present it as "the challenger did not beat the champion, so it is not promoted", which is itself the governance point.

## Demo 5 · Batch scoring and the monthly pipeline (6 min) · after slide 15 · `nb_ds_05_batch_scoring`, `pl_ds_monthly_scoring`

| # | Do | Say | What it means |
|---|---|---|---|
| 1 | In the model item choose **Apply this model in wizard**, show the code, cancel | "The wizard writes code. We keep the curated notebook." | A reviewed notebook is what you run in production |
| 2 | Show the parameters (`model_version = 2`, `score_date`) | "Explicit version, explicit date." | Never score with "latest": the result must be reproducible |
| 3 | Run **PREDICT** and **Lineage columns** | "Every row carries model, version, date and run ID." | Any score can be traced to the model that produced it |
| 4 | Run **replaceWhere**, then run it twice | "Replace the date, never append." | Idempotence: a rerun does not double the rows |
| 5 | Run **Summary** and **Drift check** | "PSI against last month: warn 0.1, fail 0.25." | Drift tells you the population changed before the model quietly degrades |
| 6 | Run the exit cell | "The exit value is what the pipeline reads." | The notebook talks to the pipeline through a small JSON |
| 7 | Query `ds.loan_scores` in the SQL analytics endpoint | "Scores are queryable from SQL." | Analysts and Power BI read the same table |
| 8 | Open `pl_ds_monthly_scoring`. Show the If Condition, alert branches and schedule | "Score, check, notify. Shown, not triggered." | Operations: scheduled, monitored, alerting |

**Status to know before you present:** Demo 5 has not been run in Fabric yet (see `build-log.md`).

---

# Questions you can expect

| Question | Short answer |
|---|---|
| "Will Python give exactly the SAS numbers?" | Where SAS and Python differ (rounding, missing values, sorting, dates) we use one tested helper, then prove equality with tolerances and hashes. Demo 9 shows both |
| "What does this cost to run?" | Python notebooks use 2 vCores for single-node work. Spark is used only where scale needs it. Pause the capacity when idle |
| "Where does the data live?" | In OneLake, in your tenant. Synthetic data only in this demo |
| "How do we keep it under change control?" | Notebooks and pipelines are Git items. Rules and layouts are config. Every run logs stage, rows, seconds and run ID |
| "Can Copilot write our conversion?" | It drafts. Review and tests decide. Demo 8 shows the review step |
| "Can we reuse our SAS macros?" | Convert each macro into a function with a docstring and a test. The shared helpers are one library for the whole team |
