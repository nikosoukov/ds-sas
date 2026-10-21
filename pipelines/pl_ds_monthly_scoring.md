# pl_ds_monthly_scoring · activity-by-activity definition

**Demo 5 · batch scoring, then check, then notify.** Build this in the Fabric UI in the Dev workspace (`OSFI-DS-SAS-Dev`, or Tuesday's Dev workspace under Option B). Synthetic data only.

Pipeline name: `pl_ds_monthly_scoring`. Parameters are set in the pipeline settings. Nothing in this file is a secret; connections (for Teams) are created in the UI.

## Pipeline parameters

| Name | Type | Default | Used by |
|---|---|---|---|
| `model_name` | String | `ml_ds_credit_risk_pd` | Score loan book |
| `model_version` | Int | `2` | Score loan book |
| `score_date` | String | *(empty)* | Score loan book. Empty means the last day of the previous month. |

## Activities, in order

### 1 · Notebook: "Score loan book"

- **General:** timeout 00:30:00. Retry 0 for the demo (the write is idempotent, so 1 is safe in production).
- **Settings → Notebook:** `nb_ds_05_batch_scoring`, from this workspace.
- **Base parameters** (auto-populated from the tagged parameter cell when you pick the notebook, then overridden):

| Base parameter | Type | Value |
|---|---|---|
| `model_name` | string | `@pipeline().parameters.model_name` |
| `model_version` | int | `@pipeline().parameters.model_version` |
| `score_date` | string | `@if(empty(pipeline().parameters.score_date), formatDateTime(subtractFromTime(startOfMonth(utcNow()), 1, 'Day'), 'yyyy-MM-dd'), pipeline().parameters.score_date)` |

The notebook exits with a JSON string (`drift_status`, `psi`, `rows`, `scoring_run_id`). Later activities read it from `activity('Score loan book').output.exitValue`.

### 2 · If Condition: "Drift failed?"

- **Depends on:** "Score loan book", on success.
- **Expression:** `@equals(json(activity('Score loan book').output.exitValue).drift_status, 'fail')`
- **True:** runs activity 3. **False:** the pipeline ends. `warn` and `baseline_missing` do not alert.

### 3 · Teams: "Post drift alert" (inside the If Condition, True branch)

- **Connection:** a Teams connection created in the UI for the demo owner.
- **Post in:** the demo channel, chosen from the dropdowns (for example a channel named `ds-ops-demo`).
- **Message:** `PSI drift FAILED for ml_ds_credit_risk_pd on score_date @{pipeline().parameters.score_date}. Details: @{activity('Score loan book').output.exitValue}`

### 4 · Teams: "Post failure alert" (on failure of activity 1)

- **Depends on:** "Score loan book", **Upon failure**.
- **Message:** `Scoring pipeline failed. Pipeline run @{pipeline().RunId}. Check the Monitoring hub.`

## Schedule (show it, do not wait for it)

- **Frequency:** monthly, on day 1 at 06:00 Eastern.
- **Scores:** with `score_date` empty, the expression in activity 1 scores the last day of the previous month.
- **Where:** Schedule button on the pipeline Home tab (see Run and Schedule in the pipeline docs).

## Demo sequence

1. **Before the session:** run the pipeline once with `score_date = 2025-11-30`. This creates the baseline that the drift check needs. Keep the completed run in the Monitoring hub.
2. **Live (Demo 5):** run it with `score_date = 2025-12-31`. The drift check compares the PD distribution with 2025-11-30. Both dates use the same features, so PSI is near 0 and the status is `ok`. Show the If Condition and alert branches in the canvas; do not trigger them.
3. **Rerun check:** run the same date again. The row count in `ds.loan_scores` for that date stays the same (see the notebook).

## Verify in Fabric

- Verify in Fabric: the Notebook activity auto-populates `model_name`, `model_version` and `score_date` from the tagged parameter cell in `nb_ds_05_batch_scoring`, and the typed `model_version` (int) is accepted.
- Verify in Fabric: `json(activity('Score loan book').output.exitValue).drift_status` resolves in the If Condition. A run with `drift_status = ok` takes the False branch.
- Verify in Fabric: the Teams activity connection is created in the workspace. Without it, activities 3 and 4 show as inactive. Do not paste webhook URLs or secrets into the pipeline definition.
- Verify in Fabric: the expression `pipeline().RunId` is available in the failure message.
- Verify in Fabric: how the monthly schedule passes `score_date` when it is empty. The expression in activity 1 covers an empty value.
