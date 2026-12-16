"""Print run results as one table (run after `remote.sh pull`). Optional arg: name prefix filter."""
import json
import sys
from pathlib import Path

runs = Path(__file__).resolve().parents[1] / "runs"
prefix = sys.argv[1] if len(sys.argv) > 1 else ""
cols = ["name", "status", "latency_best", "cells", "gr_usage_pct", "gr_overflow",
        "label_mean", "hot_patches", "gcells_ge_0.9"]
print(" | ".join(f"{c:>13}" for c in cols))
for p in sorted(runs.glob(f"{prefix}*/summary.json")):
    r = json.loads(p.read_text())
    ex = p.parent / "extract.json"
    if ex.exists():
        e = json.loads(ex.read_text())
        r["label_mean"] = round(e["label_mean"], 3)
        r["hot_patches"] = f'{e["patches_ge_0.6"]}/64'
        r["gcells_ge_0.9"] = round(e["gcells_ge_0.9"], 3)
    print(" | ".join(f"{str(r.get(c, '')):>13}" for c in cols))
