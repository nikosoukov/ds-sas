"""Execute a *Python* notebook inside Fabric's Python runtime and bring back the executed .ipynb (with outputs).

A small runner notebook (`zz_exec_runner`, Python, default lakehouse lh_oca) reads the notebook from
lh_oca/Files/_nb/<name>.ipynb, executes it top to bottom with nbclient in the same container, and writes
Files/_nb/executed/<name>.ipynb plus a traceback log. This is used to (a) debug without the opaque
"statement failed" message of the Jobs API and (b) capture real Fabric outputs to save in the notebook.
The runner is deleted by `deploy.reset --cleanup` / at the end of the build.

Usage: python -m deploy.pyexec nb_sas_03_statistics [more]
"""
from __future__ import annotations

import json
import sys
import time

from deploy.deploy import ROOT, load_state, notebook_bytes, save_state
from deploy.fabric_client import Fabric, b64

RUNNER = "zz_exec_runner"
RUNNER_CELLS = '''import json, sys, time, traceback
from pathlib import Path
import nbformat
from nbclient import NotebookClient

base = Path("/lakehouse/default/Files/_nb")
target = (base / "target.txt").read_text().strip()
nb = nbformat.read(str(base / f"{target}.ipynb"), as_version=4)
for c in nb.cells:
    if c.cell_type == "code":
        c.outputs, c.execution_count = [], None
t0 = time.time()
client = NotebookClient(nb, timeout=3000, kernel_name="python3", allow_errors=True,
                        resources={"metadata": {"path": "/lakehouse/default/Files"}})
client.execute()
out = base / "executed"
out.mkdir(exist_ok=True)
nbformat.write(nb, str(out / f"{target}.ipynb"))
errs = [(i, o) for i, c in enumerate(nb.cells) if c.cell_type == "code" for o in c.outputs if o.output_type == "error"]
(out / f"{target}.status.json").write_text(json.dumps({"seconds": round(time.time() - t0, 1), "errors": [
    {"cell": i, "ename": o["ename"], "evalue": o["evalue"], "traceback": o["traceback"]} for i, o in errs]}))
print("done", target, round(time.time() - t0, 1), "s", len(errs), "errors")
'''


def ensure_runner(fc: Fabric, st: dict) -> str:
    nb = {"cells": [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": RUNNER_CELLS.splitlines(True)}],
          "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
    payload = notebook_bytes(nb, RUNNER, st)
    definition = {"format": "ipynb", "parts": [{"path": "notebook-content.ipynb", "payload": b64(payload), "payloadType": "InlineBase64"}]}
    it = fc.ensure_item(st["dev_ws"], RUNNER, "Notebook", definition)
    st.setdefault("nb", {})[RUNNER] = it["id"]
    return it["id"]


def execute(fc: Fabric, st: dict, name: str, path=None) -> dict:
    ws, lh = st["dev_ws"], st["lh_oca"]
    runner = ensure_runner(fc, st)
    src = path or (ROOT / "notebooks" / f"{name}.ipynb")
    fc.onelake_upload(ws, lh, f"Files/_nb/{name}.ipynb", src.read_bytes())
    fc.onelake_upload(ws, lh, "Files/_nb/target.txt", name.encode())
    t0 = time.time()
    j = fc.run_job(ws, runner, "RunNotebook")
    print(f"runner job {j['status']} in {time.time() - t0:.0f}s {j.get('failureReason') or ''}")
    try:
        status = json.loads(fc.onelake_read(ws, lh, f"Files/_nb/executed/{name}.status.json"))
        executed = fc.onelake_read(ws, lh, f"Files/_nb/executed/{name}.ipynb")
    except Exception as exc:  # noqa: BLE001
        print("no executed notebook:", str(exc)[:200])
        return {}
    out = ROOT / "deploy" / ".executed"
    out.mkdir(exist_ok=True)
    (out / f"{name}.ipynb").write_bytes(executed)
    print(f"{name}: {status['seconds']} s, {len(status['errors'])} errors")
    for e in status["errors"]:
        print(f"  cell {e['cell']}: {e['ename']}: {e['evalue']}")
        print("\n".join(e["traceback"][-6:])[:2500])
    return status


if __name__ == "__main__":
    from pathlib import Path

    fc, st = Fabric(), load_state()
    for n in sys.argv[1:]:
        p = ROOT / "deploy" / "probes" / f"{n}.ipynb"
        status = execute(fc, st, n, p if p.exists() else None)
        if p.exists():
            ex = json.loads((ROOT / "deploy" / ".executed" / f"{n}.ipynb").read_text(encoding="utf-8"))
            for c in ex["cells"]:
                for o in c.get("outputs", []):
                    print("".join(o.get("text", [])))
