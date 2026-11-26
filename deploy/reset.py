"""Reset the demo data so the notebooks can be re-run from scratch. Never deletes workspaces, lakehouses or notebooks.

Usage:
  python -m deploy.reset             # drop tables and generated files in lh_ds and lh_oca (generated data only)
  python -m deploy.reset --cleanup   # also delete the helper notebook zz_exec_runner and the Files/_nb scratch folder

Generation is deterministic (seed 20261022), so re-running the notebooks gives the same counts and the same SHA-256.
Tables/silver/customers in lh_ds is the shortcut to the stand-in lh_silver: it is left alone.
"""
from __future__ import annotations

import sys

from deploy.deploy import load_state
from deploy.fabric_client import Fabric

GENERATED = {
    "lh_ds": ["Tables/ds"],
    "lh_oca": ["Tables/oca", "Tables/ref", "Files/raw", "Files/reference", "Files/outputs", "Files/interface"],
}


def main(argv: list[str]) -> None:
    fc, st = Fabric(), load_state()
    for lh, paths in GENERATED.items():
        for p in paths:
            fc.onelake_delete(st["dev_ws"], st[lh], p)
            print(f"removed {lh}/{p}")
    if "--cleanup" in argv:
        fc.onelake_delete(st["dev_ws"], st["lh_oca"], "Files/_nb")
        runner = fc.find_item(st["dev_ws"], "zz_exec_runner", "Notebook")
        if runner:
            fc.delete_item(st["dev_ws"], runner["id"])
            print("deleted notebook zz_exec_runner")
    print("done. Re-run nb_ds_00 / nb_sas_00 and the notebooks in order (docs/runbook.md).")


if __name__ == "__main__":
    main(sys.argv[1:])
