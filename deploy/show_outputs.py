"""Print the text outputs of an executed notebook kept in deploy/.executed (debug helper)."""
import json
import sys
from pathlib import Path

for name in sys.argv[1:]:
    nb = json.loads((Path(__file__).parent / ".executed" / f"{name}.ipynb").read_text(encoding="utf-8"))
    print("=====", name)
    for i, c in enumerate(nb["cells"]):
        for o in c.get("outputs", []):
            t = o.get("text") or o.get("data", {}).get("text/plain") or ""
            t = "".join(t) if isinstance(t, list) else t
            print(f"[{i}] {o['output_type']}: {t[:1500]}")
