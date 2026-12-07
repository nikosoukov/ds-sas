"""Idempotent deployment of the OSFI Session 3 demo environment (Option A).

Usage:  python -m deploy.deploy [step ...]      (no step = everything)
Steps:  workspaces silver shortcut code env notebooks pipelines
Re-running is safe: items are found by name and updated in place.
Authentication: the current `az login` session. No secret is read or stored.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from deploy.fabric_client import Fabric, FabricError, b64

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / "deploy" / ".state.json"

DEV_WS = "OSFI-DS-SAS-Dev"
SILVER_WS = "OSFI-Workshop-Dev"
SILVER_LH = "lh_silver"
PREFERRED_CAPACITY = "b043c1c7-2980-4c4a-8c2d-2eacba9924a2"  # trial FTL64, West Central US (no F4 in tenant)

log = print


def load_state() -> dict:
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}


def save_state(st: dict) -> None:
    STATE_FILE.write_text(json.dumps(st, indent=2))


def pick_capacity(fc: Fabric) -> dict:
    caps = [c for c in fc.list("/capacities") if c["state"] == "Active"]
    override = os.environ.get("OSFI_CAPACITY_ID")
    for c in caps:
        if c["id"] in (override, PREFERRED_CAPACITY):
            return c
    for sku in ("F4", "F8", "F2", "F16", "F32", "F64", "FTL64", "FT1"):
        for c in caps:
            if c["sku"] == sku:
                return c
    raise FabricError("no active capacity available")


def step_workspaces(fc: Fabric, st: dict) -> None:
    cap = pick_capacity(fc)
    st["capacity"] = {"id": cap["id"], "name": cap["displayName"], "sku": cap["sku"], "region": cap["region"]}
    log(f"capacity: {cap['displayName']} {cap['sku']} {cap['region']}")
    dev = fc.ensure_workspace(DEV_WS, cap["id"], "OSFI Session 3 demo: Fabric for Data Scientists and SAS to Python. Synthetic data only.")
    sil = fc.ensure_workspace(SILVER_WS, cap["id"], "STAND-IN for Tuesday's Dev workspace: holds lh_silver with synthetic silver.customers. Synthetic data only.")
    st["dev_ws"], st["silver_ws"] = dev["id"], sil["id"]
    lh = {"enableSchemas": True}
    for name, ws_id, key in (("lh_ds", dev["id"], "lh_ds"), ("lh_oca", dev["id"], "lh_oca"), (SILVER_LH, sil["id"], "lh_silver")):
        it = fc.ensure_item(ws_id, name, "Lakehouse", extra={"creationPayload": lh})
        st[key] = it["id"]
    save_state(st)


def step_silver(fc: Fabric, st: dict) -> None:
    """Stand-in for Tuesday's lh_silver: ~350k synthetic customer IDs as a Delta table silver.customers."""
    import numpy as np
    import pandas as pd
    from deltalake import DeltaTable, write_deltalake

    from deploy.fabric_client import token

    opts = {"bearer_token": token("https://storage.azure.com"), "use_fabric_endpoint": "true"}
    uri = f"abfss://{st['silver_ws']}@onelake.dfs.fabric.microsoft.com/{st['lh_silver']}/Tables/silver/customers"
    try:
        if DeltaTable(uri, storage_options=opts).to_pyarrow_dataset().count_rows() == 350_000:
            log("silver.customers already present (350,000 rows)")
            return
    except Exception:
        pass
    rng = np.random.default_rng(20261022)
    n = 350_000
    since = pd.Timestamp("2005-01-01") + pd.to_timedelta(rng.integers(0, 365 * 20, n), unit="D")
    df = pd.DataFrame({
        "customer_id": [f"C{i:08d}" for i in range(n)],
        "customer_since": since.date,
        "segment": rng.choice(["retail", "affluent", "small_business", "student"], n, p=[0.62, 0.18, 0.12, 0.08]),
    })
    write_deltalake(uri, df, mode="overwrite", storage_options=opts)
    log(f"wrote silver.customers ({n:,} rows) to {SILVER_WS}/{SILVER_LH}")


def step_shortcut(fc: Fabric, st: dict) -> None:
    """Cross-workspace OneLake shortcut lh_ds/Tables/silver/customers -> OSFI-Workshop-Dev/lh_silver."""
    base = f"/workspaces/{st['dev_ws']}/items/{st['lh_ds']}/shortcuts"
    existing = fc.get(base).get("value", [])
    if any(s["name"] == "customers" and s["path"].rstrip("/").endswith("Tables/silver") for s in existing):
        log("shortcut already present")
        return
    body = {"path": "Tables/silver", "name": "customers",
            "target": {"oneLake": {"workspaceId": st["silver_ws"], "itemId": st["lh_silver"], "path": "Tables/silver/customers"}}}
    fc.request("POST", base + "?shortcutConflictPolicy=Abort", body, ok=(200, 201))
    log("created shortcut lh_ds/Tables/silver/customers -> lh_silver (cross-workspace)")


def _wheel_path() -> Path:
    import subprocess

    dist = ROOT / "dist"
    for old in dist.glob("ds_sas_helpers-*.whl") if dist.exists() else []:
        old.unlink()
    subprocess.run([sys.executable, "-m", "pip", "wheel", ".", "--no-deps", "-w", "dist", "-q"], cwd=ROOT, check=True)
    return next(dist.glob("ds_sas_helpers-*.whl"))


ENV_NAME = "env_ds_osfi"
RUNTIME = "1.3"
# Small nodes so the environment fits the smallest Spark pools (a 16-core / 112 GB pool rejects 8-core nodes with
# SparkSettingsComputeExceedsPoolLimit). Driver + 2 executors = 12 cores / 84 GB. Raise via OSFI_SPARK_NODE=medium on a bigger capacity.
_NODE = {"small": (4, 28, 2), "medium": (8, 56, 3)}[os.environ.get("OSFI_SPARK_NODE", "small")]
SPARK_COMPUTE = f"""enable_native_execution_engine: false
driver_cores: {_NODE[0]}
driver_memory: {_NODE[1]}g
executor_cores: {_NODE[0]}
executor_memory: {_NODE[1]}g
dynamic_executor_allocation:
  enabled: true
  min_executors: 1
  max_executors: {_NODE[2]}
runtime_version: {RUNTIME}
"""


def step_env(fc: Fabric, st: dict) -> None:
    """Environment env_ds_osfi: pinned public libraries (deploy/environment.yml) + the ds_sas_helpers wheel; published."""
    ws = st["dev_ws"]
    whl = _wheel_path()
    yml_path = ROOT / "deploy" / "environment.yml"
    parts = []
    if yml_path.exists():
        parts.append({"path": "Libraries/PublicLibraries/environment.yml", "payload": b64(yml_path.read_text(encoding="utf-8")), "payloadType": "InlineBase64"})
    definition = {"parts": parts + [
        {"path": f"Libraries/CustomLibraries/{whl.name}", "payload": b64(whl.read_bytes()), "payloadType": "InlineBase64"},
        {"path": "Setting/Sparkcompute.yml", "payload": b64(SPARK_COMPUTE), "payloadType": "InlineBase64"},
    ]}
    env = fc.find_item(ws, ENV_NAME, "Environment")
    if env is None:
        env = fc.create_item(ws, ENV_NAME, "Environment")
        log(f"created Environment {env['id']}")
    st["env"] = env["id"]
    fc.update_definition(ws, env["id"], definition)
    log(f"staged {whl.name}; publishing (several minutes)")
    try:
        fc.request("POST", f"/workspaces/{ws}/environments/{env['id']}/staging/publish", wait_lro=True)
    except FabricError as exc:
        if "already in progress" not in str(exc):
            raise
        log("a publish is already running; waiting for it")
    import time

    for _ in range(120):
        state = fc.get(f"/workspaces/{ws}/environments/{env['id']}")["properties"]["publishDetails"]["state"]
        log(f"publish state: {state}")
        if state in ("Success", "Failed", "Cancelled"):
            break
        time.sleep(30)
    if state != "Success":
        raise FabricError(f"environment publish ended in state {state}")


def _code_files() -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for pkg_root in (ROOT / "src" / "ds_helpers", ROOT / "src" / "oca_helpers", ROOT / "data_gen"):
        for f in sorted(pkg_root.rglob("*.py")):
            out.append((f"Files/code/{pkg_root.name}/{f.relative_to(pkg_root).as_posix()}", f))
    for f in sorted((ROOT / "config").glob("*.json")):
        out.append((f"Files/config/{f.name}", f))
    return out


def step_code(fc: Fabric, st: dict) -> None:
    """Helper code + config into Files/code and Files/config of lh_ds and lh_oca (Python notebooks cannot take builtin resources via REST).
    Also vendors pyreadstat (missing from the Fabric Python runtime) as linux wheels extracted to Files/pylibs."""
    files = [(rel, f.read_bytes()) for rel, f in _code_files()] + _vendor_files()
    for key in ("lh_ds", "lh_oca"):
        fc.onelake_upload_many(st["dev_ws"], st[key], files)
        log(f"uploaded {len(files)} files to {key}")


def _vendor_files() -> list[tuple[str, bytes]]:
    import subprocess
    import zipfile

    vend = ROOT / "deploy" / ".vendor"
    vend.mkdir(exist_ok=True)
    if not list(vend.glob("pyreadstat*.whl")):
        subprocess.run([sys.executable, "-m", "pip", "download", "pyreadstat", "--platform", "manylinux2014_x86_64", "--platform",
                        "manylinux_2_28_x86_64", "--python-version", "3.11", "--only-binary=:all:", "--no-deps", "-d", str(vend), "-q"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "download", "narwhals", "--python-version", "3.11", "--only-binary=:all:",
                        "--no-deps", "-d", str(vend), "-q"], check=True)
    out = []
    for whl in vend.glob("*.whl"):
        with zipfile.ZipFile(whl) as z:
            for n in z.namelist():
                if not n.endswith("/") and "__pycache__" not in n and ".dist-info/" not in n:
                    out.append((f"Files/pylibs/{n}", z.read(n)))
    return out


PYTHON_NOTEBOOKS = {"nb_sas_00_generate_data", "nb_sas_03_statistics", "nb_sas_04_projection", "nb_sas_05_reconcile", "zz_exec_runner"}


def notebook_payload(path: Path, st: dict) -> bytes:
    return notebook_bytes(json.loads(path.read_text(encoding="utf-8")), path.stem, st)


def notebook_bytes(nb: dict, name: str, st: dict) -> bytes:
    lh_name = "lh_ds" if name.startswith("nb_ds_") else "lh_oca"
    dev = st["dev_ws"]
    deps: dict = {"lakehouse": {"default_lakehouse": st[lh_name], "default_lakehouse_name": lh_name,
                                "default_lakehouse_workspace_id": dev, "known_lakehouses": [{"id": st[lh_name]}]}}
    if name in PYTHON_NOTEBOOKS:
        meta = {
            "kernel_info": {"name": "jupyter", "jupyter_kernel_name": "python3.11"},
            "kernelspec": {"name": "jupyter", "language": "Python", "display_name": "Jupyter"},
            "language_info": {"name": "python"},
            "microsoft": {"language": "python", "language_group": "jupyter_python"},
        }
    else:
        meta = {
            "kernel_info": {"name": "synapse_pyspark"},
            "kernelspec": {"name": "synapse_pyspark", "language": "Python", "display_name": "Synapse PySpark"},
            "language_info": {"name": "python"},
            "microsoft": {"language": "python", "language_group": "synapse_pyspark"},
        }
        deps["environment"] = {"environmentId": st["env"], "workspaceId": dev}
    meta["dependencies"] = deps
    nb["metadata"] = meta
    return json.dumps(nb, indent=1).encode("utf-8")


def step_notebooks(fc: Fabric, st: dict) -> None:
    """Import the 12 notebooks with default lakehouse and (Spark only) env_ds_osfi attached."""
    ws = st["dev_ws"]
    st.setdefault("nb", {})
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        definition = {"format": "ipynb", "parts": [
            {"path": "notebook-content.ipynb", "payload": b64(notebook_payload(path, st)), "payloadType": "InlineBase64"}]}
        it = fc.ensure_item(ws, path.stem, "Notebook", definition)
        st["nb"][path.stem] = it["id"]
        save_state(st)


def _nb_activity(name: str, nb_id: str, ws: str, params: dict, depends: list | None = None, timeout: str = "0.00:45:00") -> dict:
    return {
        "name": name, "type": "TridentNotebook",
        "dependsOn": depends or [],
        "policy": {"timeout": timeout, "retry": 0, "retryIntervalInSeconds": 30, "secureInput": False, "secureOutput": False},
        "typeProperties": {"notebookId": nb_id, "workspaceId": ws, "parameters": {
            k: {"value": {"value": v, "type": "Expression"} if isinstance(v, str) and v.startswith("@") else v, "type": t}
            for k, (v, t) in params.items()}},
    }


def pipeline_scoring(st: dict) -> dict:
    ws, nb = st["dev_ws"], st["nb"]["nb_ds_05_batch_scoring"]
    score_expr = ("@if(empty(pipeline().parameters.score_date), formatDateTime(subtractFromTime(startOfMonth(utcNow()), 1, 'Day'), 'yyyy-MM-dd'), "
                  "pipeline().parameters.score_date)")
    score = _nb_activity("Score loan book", nb, ws, {
        "model_name": ("@pipeline().parameters.model_name", "string"),
        "model_version": ("@pipeline().parameters.model_version", "int"),
        "score_date": (score_expr, "string")})
    alert_msg = "PSI drift FAILED for ml_ds_credit_risk_pd. Pipeline run @{pipeline().RunId}. Details: @{activity('Score loan book').output.result.exitValue}"
    drift = {
        "name": "Drift failed?", "type": "IfCondition",
        "dependsOn": [{"activity": "Score loan book", "dependencyConditions": ["Succeeded"]}],
        "typeProperties": {
            "expression": {"value": "@equals(json(activity('Score loan book').output.result.exitValue).drift_status, 'fail')", "type": "Expression"},
            "ifTrueActivities": [_alert_activity("Post drift alert", alert_msg)],
            "ifFalseActivities": [],
        },
    }
    failure = _alert_activity("Post failure alert", "Scoring pipeline failed. Run @{pipeline().RunId}. Check the Monitoring hub.",
                              depends=[{"activity": "Score loan book", "dependencyConditions": ["Failed"]}])
    return {"properties": {
        "description": "Demo 5 · score the loan book with an explicit model version, check drift, alert on failure. Synthetic data only.",
        "activities": [score, drift, failure],
        "parameters": {"model_name": {"type": "string", "defaultValue": "ml_ds_credit_risk_pd"},
                       "model_version": {"type": "int", "defaultValue": 2},
                       "score_date": {"type": "string", "defaultValue": ""}},
    }}


def _alert_activity(name: str, message: str, depends: list | None = None) -> dict:
    """Teams needs a UI-created connection (no secret can be created here). The Fail activity makes the branch visible and
    still raises a failed run in the Monitoring hub; swap it for a Teams/Outlook activity after creating the connection."""
    return {"name": name, "type": "Fail", "dependsOn": depends or [],
            "typeProperties": {"message": {"value": message, "type": "Expression"}, "errorCode": "ALERT"}}


def pipeline_annual(st: dict) -> dict:
    ws, nb = st["dev_ws"], st["nb"]
    run_id = ("@pipeline().RunId", "string")
    rec = ("@pipeline().parameters.record_year", "int")
    scen = ("@pipeline().parameters.scenario", "string")
    acts = [
        ("act_import", "nb_sas_01_import", {"record_year": rec, "run_id": run_id}),
        ("act_validate", "nb_sas_02_validate", {"record_year": rec, "run_id": run_id}),
        ("act_statistics", "nb_sas_03_statistics", {"year": rec, "program": ("cpp", "string"), "run_id": run_id}),
        ("act_projection", "nb_sas_04_projection", {"record_year": rec, "scenario": scen, "horizon": (10, "int"), "run_id": run_id}),
        ("act_reconcile", "nb_sas_05_reconcile", {"record_year": rec, "scenario": scen, "run_id": run_id}),
    ]
    out, prev = [], None
    for name, nbname, params in acts:
        dep = [{"activity": prev, "dependencyConditions": ["Succeeded"]}] if prev else []
        out.append(_nb_activity(name, nb[nbname], ws, params, dep))
        prev = name
    out.append(_alert_activity(
        "act_alert",
        "pl_oca_annual failed in workspace OSFI-DS-SAS-Dev. Run @{pipeline().RunId}, record year @{pipeline().parameters.record_year}, "
        "scenario @{pipeline().parameters.scenario}. Open the Monitoring hub for the failed activity.",
        depends=[{"activity": n, "dependencyConditions": ["Failed"]} for n, _, _ in acts]))
    return {"properties": {
        "description": "Demo 9 · import, validate, statistics, projection, reconcile. Synthetic data only.",
        "activities": out,
        "parameters": {"record_year": {"type": "int", "defaultValue": 2025}, "scenario": {"type": "string", "defaultValue": "B"}},
    }}


def step_pipelines(fc: Fabric, st: dict) -> None:
    ws = st["dev_ws"]
    st.setdefault("pl", {})
    for name, builder in (("pl_ds_monthly_scoring", pipeline_scoring), ("pl_oca_annual", pipeline_annual)):
        content = json.dumps(builder(st), indent=1)
        definition = {"parts": [{"path": "pipeline-content.json", "payload": b64(content), "payloadType": "InlineBase64"}]}
        it = fc.ensure_item(ws, name, "DataPipeline", definition)
        st["pl"][name] = it["id"]
        save_state(st)


STEPS = {"workspaces": step_workspaces, "silver": step_silver, "shortcut": step_shortcut, "env": step_env,
         "code": step_code, "notebooks": step_notebooks, "pipelines": step_pipelines}


def main(argv: list[str]) -> None:
    fc = Fabric(log=log)
    st = load_state()
    for name in argv or list(STEPS):
        log(f"== {name}")
        STEPS[name](fc, st)
        save_state(st)


if __name__ == "__main__":
    main(sys.argv[1:])
