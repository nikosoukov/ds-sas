# pl_oca_annual · Part II annual pipeline (Demo 9)

Import, validate, statistics, projection, reconcile. Create the pipeline in the Dev workspace from this definition. Lakehouse `lh_oca` is the default lakehouse of every notebook. Environment `env_ds_osfi` is attached to the two Spark notebooks (`nb_sas_01_import`, `nb_sas_02_validate`).

**Demo use:** pre-run once before the session (Monitoring hub shows the completed run). Trigger one live run with `scenario = B` if time allows.

## Parameters

| Name | Type | Default | Allowed | Used by |
|---|---|---|---|---|
| `record_year` | Int | `2025` | 2025 | all five notebooks (`record_year`; `year` in nb_sas_03) |
| `scenario` | String | `B` | `A`, `B` | nb_sas_04, nb_sas_05 (the interface file exists for scenario B only) |

`run_id` is not a pipeline parameter. Every activity passes `@pipeline().RunId` as `run_id`, so rows in `oca.run_log` and `oca.dq_results` carry the pipeline run.

## Activities, in order

Create each one as a **Notebook** activity. Set the dependency on the previous activity to **On success**.

| # | Activity name | Notebook | Base parameters (name = value) | Depends on |
|---|---|---|---|---|
| 1 | `act_import` | `nb_sas_01_import` | `record_year` = `@pipeline().parameters.record_year`; `run_id` = `@pipeline().RunId` | start |
| 2 | `act_validate` | `nb_sas_02_validate` | `record_year` = `@pipeline().parameters.record_year`; `run_id` = `@pipeline().RunId` | `act_import` succeeded |
| 3 | `act_statistics` | `nb_sas_03_statistics` | `year` = `@pipeline().parameters.record_year`; `program` = `cpp`; `run_id` = `@pipeline().RunId` | `act_validate` succeeded |
| 4 | `act_projection` | `nb_sas_04_projection` | `record_year` = `@pipeline().parameters.record_year`; `scenario` = `@pipeline().parameters.scenario`; `horizon` = `10`; `run_id` = `@pipeline().RunId` | `act_statistics` succeeded |
| 5 | `act_reconcile` | `nb_sas_05_reconcile` | `record_year` = `@pipeline().parameters.record_year`; `scenario` = `@pipeline().parameters.scenario`; `run_id` = `@pipeline().RunId` | `act_projection` succeeded |

`nb_sas_00_generate_data` is not in the pipeline. It is the preparation step, run once by hand before the session.

## On failure

Add one **Teams** activity (**Post message**, or **Outlook** **Send an email (V2)** if Teams is not allowed in the tenant) named `act_alert`.

- Connect a **Failed** dependency from each of `act_import`, `act_validate`, `act_statistics`, `act_projection` and `act_reconcile` to `act_alert`.
- Message text: `pl_oca_annual failed in workspace OSFI-DS-SAS-Dev. Run @{pipeline().RunId}, record year @{pipeline().parameters.record_year}, scenario @{pipeline().parameters.scenario}. Open Monitoring hub for the failed activity and its error.`
- Send it to the demo owner only. The message contains no data, only run identifiers.

## Monitoring hub check (before the session)

1. Open **Monitoring hub**, then **Pipeline runs**. Find `pl_oca_annual`, status **Succeeded**.
2. Open the run. The five notebook activities show green, with durations; `act_alert` did not run.
3. Open the snapshot of `act_reconcile`. Show the line `RECONCILIATION PASS` and the matching SHA-256.
4. Keep this tab as the fallback if the live run stalls.

## Verify in Fabric

- Notebook activities for nb_sas_03, nb_sas_04 and nb_sas_05 are Python notebooks. Confirm the pipeline runs them on the Python engine in this tenant (2 vCores, 16 GB), not on a Spark session.
- Base parameter types: `record_year` as Int, `horizon` as Int, the rest as String. Fabric rejects a mismatch at run time.
- The Teams or Outlook connection is authorised for the presenter's account.
- Expressions `@pipeline().RunId` and `@pipeline().parameters.*` resolve in the activity settings view (not only in the JSON).
