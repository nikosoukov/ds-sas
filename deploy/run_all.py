"""Run notebooks / pipelines in Fabric through the Jobs API and record every run.

Usage:
  python -m deploy.run_all part1            # nb_ds_00 .. nb_ds_05
  python -m deploy.run_all part2            # nb_sas_00 .. nb_sas_05
  python -m deploy.run_all nb_ds_01_spark_ml [more names]
  python -m deploy.run_all pl:pl_ds_monthly_scoring:score_date=2025-11-30 pl:pl_oca_annual:record_year=2025,scenario=B
Every run is appended to docs/evidence/runs.jsonl (status, run id, duration, failure reason).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from deploy.deploy import ROOT, load_state
from deploy.fabric_client import Fabric

EVIDENCE = ROOT / "docs" / "evidence" / "runs.jsonl"
PART1 = ["nb_ds_00_generate_data", "nb_ds_01_spark_ml", "nb_ds_02_data_wrangler", "nb_ds_03_mlflow_registry",
         "nb_ds_04_automl_synapseml", "nb_ds_05_batch_scoring"]
PART2 = ["nb_sas_00_generate_data", "nb_sas_01_import", "nb_sas_02_validate", "nb_sas_03_statistics",
         "nb_sas_04_projection", "nb_sas_05_reconcile"]


def _ts(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s.rstrip("Z")[:26]) if s else None


def record(entry: dict) -> None:
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    with EVIDENCE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def run(fc: Fabric, st: dict, spec: str, label: str = "") -> dict:
    ws = st["dev_ws"]
    if spec.startswith("pl:"):
        _, name, *rest = spec.split(":")
        params = {}
        for kv in (rest[0].split(",") if rest and rest[0] else []):
            k, v = kv.split("=", 1)
            params[k] = int(v) if v.isdigit() and k in ("record_year", "model_version") else v
        item, jtype = st["pl"][name], "Pipeline"
        exec_data = {"parameters": params} if params else None
    else:
        name, params = spec, {}
        item, jtype = st["nb"][name], "RunNotebook"
        exec_data = None
    print(f"[{datetime.now():%H:%M:%S}] start {jtype} {name} {params or ''}", flush=True)
    j = fc.run_job(ws, item, jtype, exec_data)
    start, end = _ts(j.get("startTimeUtc")), _ts(j.get("endTimeUtc"))
    entry = {"item": name, "type": jtype, "label": label, "parameters": params, "status": j.get("status"), "jobInstanceId": j.get("id"),
             "start": j.get("startTimeUtc"), "end": j.get("endTimeUtc"),
             "durationSeconds": round((end - start).total_seconds(), 1) if start and end else None,
             "failureReason": j.get("failureReason")}
    record(entry)
    print(f"    -> {entry['status']} in {entry['durationSeconds']} s  {entry['failureReason'] or ''}", flush=True)
    return entry


def main(argv: list[str]) -> int:
    fc, st = Fabric(), load_state()
    specs: list[str] = []
    for a in argv:
        specs += PART1 if a == "part1" else PART2 if a == "part2" else [a]
    for s in specs:
        if run(fc, st, s)["status"] != "Completed":
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
