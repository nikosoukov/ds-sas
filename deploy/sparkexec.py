"""Execute a *Spark* notebook cell by cell through the Fabric Livy API and bring back the executed .ipynb.

The Jobs API (RunNotebook) proves a notebook runs headless but does not hand back cell outputs and only reports
"statements failed". A Livy session attached to the same default lakehouse and the same Environment lets us run
the same cells, see the real Spark errors and save the real outputs in the notebook (the demo fallback).

Differences from an interactive notebook session, handled here: `display()` is shimmed to print a table,
matplotlib figures are captured as PNG and attached as image outputs, and `notebookutils.notebook.exit(x)` is
turned into a printed EXIT_VALUE line.

Usage: python -m deploy.sparkexec nb_ds_01_spark_ml [more ...]   (nb_ds_* share one session on lh_ds, nb_sas_* one on lh_oca)
"""
from __future__ import annotations

import json
import re
import sys
import time

import nbformat

from deploy.deploy import ROOT, load_state
from deploy.fabric_client import Fabric

SHIM = r'''
import base64 as _b64, io as _io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as _plt
_FIGS = []
def _show(*a, **k):
    for n in _plt.get_fignums():
        buf = _io.BytesIO(); _plt.figure(n).savefig(buf, format="png", dpi=110, bbox_inches="tight")
        _FIGS.append(_b64.b64encode(buf.getvalue()).decode())
    _plt.close("all")
_plt.show = _show
def _emit_figs():
    _show()
    for f in _FIGS: print("__FIG__" + f)
    _FIGS.clear()
def display(obj, *a, **k):
    try:
        import pandas as pd
        if hasattr(obj, "toPandas"):
            obj = obj.limit(20).toPandas()
        if isinstance(obj, pd.DataFrame):
            print(obj.to_string(max_rows=25, max_cols=14)); return
    except Exception:
        pass
    print(obj)
'''


class Livy:
    def __init__(self, fc: Fabric, ws: str, lh: str, env: str | None, name: str, session_id: str | None = None):
        self.fc = fc
        self.base = f"/workspaces/{ws}/lakehouses/{lh}/livyapi/versions/2023-12-01/sessions"
        if session_id:
            self.sid = session_id
            return
        body = {"name": name, "kind": "pyspark", "driverCores": 4, "driverMemory": "28g", "executorCores": 4, "executorMemory": "28g",
                "conf": {"spark.dynamicAllocation.enabled": "true", "spark.dynamicAllocation.minExecutors": "1", "spark.dynamicAllocation.maxExecutors": "2"}}
        if env:
            body["conf"]["spark.fabric.environmentDetails"] = json.dumps({"id": env})
        t0 = time.time()
        self.sid = fc.request("POST", self.base, body, ok=(200, 201, 202), wait_lro=False).json()["id"]
        while True:
            s = fc.get(f"{self.base}/{self.sid}")
            if s.get("state") in ("idle", "error", "dead", "killed"):
                break
            time.sleep(10)
        if s["state"] != "idle":
            raise RuntimeError(f"livy session {s}")
        print(f"livy session {self.sid} ready in {time.time() - t0:.0f}s", flush=True)

    @classmethod
    def open(cls, fc: Fabric, st: dict, lh_key: str, keep: bool) -> "Livy":
        """Reuse the kept session for this lakehouse when it is still idle; otherwise start a new one."""
        key = f"livy_{lh_key}"
        if keep and st.get(key):
            try:
                lv = cls(fc, st["dev_ws"], st[lh_key], st["env"], "osfi-exec", session_id=st[key])
                if fc.get(f"{lv.base}/{lv.sid}").get("state") == "idle":
                    print(f"reusing livy session {lv.sid}", flush=True)
                    return lv
            except Exception:  # noqa: BLE001
                pass
        lv = cls(fc, st["dev_ws"], st[lh_key], st["env"], "osfi-exec")
        if keep:
            st[key] = lv.sid
            from deploy.deploy import save_state

            save_state(st)
        return lv

    def run(self, code: str, timeout: int = 3000) -> dict:
        r = self.fc.request("POST", f"{self.base}/{self.sid}/statements", {"code": code, "kind": "pyspark"}, ok=(200, 201, 202), wait_lro=False).json()
        sid, t0 = r["id"], time.time()
        while time.time() - t0 < timeout:
            s = self.fc.get(f"{self.base}/{self.sid}/statements/{sid}")
            if s.get("state") in ("available", "error", "cancelled"):
                return s
            time.sleep(4)
        raise TimeoutError("statement timeout")

    def close(self):
        try:
            self.fc.request("DELETE", f"{self.base}/{self.sid}", ok=(200, 202, 204, 404), wait_lro=False)
        except Exception:  # noqa: BLE001
            pass


def _prep(src: str) -> str:
    src = re.sub(r"^\s*(%%?\w+.*)$", "", src, flags=re.M)
    return src.replace("notebookutils.notebook.exit(", "print('EXIT_VALUE', ")


MOUNT = r'''
import os as _os, notebookutils as _nbu
_c = dict(_nbu.runtime.context)
_nbu.fs.mount(f"abfss://{_c['defaultLakehouseWorkspaceId']}@onelake.dfs.fabric.microsoft.com/{_c['defaultLakehouseId']}", "/osfi_lh")
_os.environ["OSFI_LAKE_ROOT"] = _nbu.fs.getMountPath("/osfi_lh")
'''


def execute_notebook(lv: Livy, name: str, stop_on_error: bool = True) -> tuple[dict, nbformat.NotebookNode]:
    nb = nbformat.read(str(ROOT / "notebooks" / f"{name}.ipynb"), as_version=4)
    lv.run(SHIM)
    # A Livy session has no /lakehouse/default mount (a real notebook run does): mount the default lakehouse and point the notebook at it.
    lv.run(MOUNT)
    count, errors, t0 = 0, [], time.time()
    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        cell.outputs, cell.execution_count = [], None
        code = _prep(cell.source)
        if not code.strip():
            continue
        count += 1
        c0 = time.time()
        st = lv.run(code)
        out = st.get("output") or {}
        cell.execution_count = count
        text = (out.get("data") or {}).get("text/plain", "") if out.get("status") in ("ok", "error") else ""
        if out.get("status") == "error":
            cell.outputs.append(nbformat.v4.new_output("error", ename=out.get("ename", "Error"), evalue=out.get("evalue", ""),
                                                        traceback=[re.sub(r"\x1b\[[0-9;]*m", "", t) for t in out.get("traceback", [])]))
            errors.append({"cell": i, "ename": out.get("ename"), "evalue": out.get("evalue"), "traceback": out.get("traceback", [])[-8:]})
        if re.search(r"\b(plt|fig)\b", code) and out.get("status") == "ok":
            text += "\n" + lv.run("_emit_figs()").get("output", {}).get("data", {}).get("text/plain", "")
        figs = re.findall(r"__FIG__(\S+)", text)
        text = re.sub(r"__FIG__\S+\n?", "", text)
        if text.strip():
            cell.outputs.insert(0, nbformat.v4.new_output("stream", name="stdout", text=text if text.endswith("\n") else text + "\n"))
        for f in figs:
            cell.outputs.append(nbformat.v4.new_output("display_data", data={"image/png": f, "text/plain": "<Figure>"}))
        print(f"  cell {i} {time.time() - c0:5.1f}s {'ERROR ' + str(out.get('ename')) if out.get('status') == 'error' else 'ok'}", flush=True)
        if errors and stop_on_error:
            break
    return {"seconds": round(time.time() - t0, 1), "errors": errors}, nb


def main(args: list[str]) -> int:
    keep = "--keep" in args
    names = [a for a in args if not a.startswith("--")]
    code = next((a.split("=", 1)[1] for a in args if a.startswith("--code=")), None)
    fc, st = Fabric(), load_state()
    groups: dict[str, list[str]] = {}
    for n in names:
        groups.setdefault("lh_ds" if n.startswith("nb_ds_") else "lh_oca", []).append(n)
    if code:  # ad-hoc probe: --code=path/to/snippet.py runs it in the lh_ds session and prints the output
        lv = Livy.open(fc, st, "lh_ds", keep)
        try:
            from pathlib import Path

            print(lv.run(Path(code).read_text(encoding="utf-8")).get("output", {}).get("data", {}).get("text/plain", ""))
        finally:
            if not keep:
                lv.close()
        return 0
    rc = 0
    for lh_key, group in groups.items():
        lv = Livy.open(fc, st, lh_key, keep)
        try:
            for name in group:
                print(f"== {name}", flush=True)
                status, nb = execute_notebook(lv, name)
                out = ROOT / "deploy" / ".executed"
                out.mkdir(exist_ok=True)
                nbformat.write(nb, str(out / f"{name}.ipynb"))
                (out / f"{name}.status.json").write_text(json.dumps(status))
                print(f"{name}: {status['seconds']} s, {len(status['errors'])} errors")
                for e in status["errors"]:
                    print(f"  cell {e['cell']}: {e['ename']}: {e['evalue']}")
                    print("\n".join(re.sub(r"\x1b\[[0-9;]*m", "", t) for t in e["traceback"])[:3000])
                if status["errors"]:
                    rc = 1
                    break
        finally:
            if not keep:
                lv.close()
        if rc:
            break
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
