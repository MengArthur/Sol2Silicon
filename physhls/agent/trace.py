"""Trace a utilisation map's hotspots back to C locations using a run's trace_index.json (see server/trace_index.py)."""
from collections import defaultdict

import numpy as np

from common import HOT


def trace(index, patch, top=5):
    """index: trace_index.json content; patch: 8x8 utilisation (predicted or true). Same rule as attribute.py:
    hot patches (>= HOT), or the 3 worst patches when none is hot; each weighted by its utilisation."""
    patch = np.asarray(patch, np.float32)
    hot = [(r, c) for r in range(8) for c in range(8) if patch[r, c] >= HOT]
    fallback = not hot
    if fallback:
        hot = [divmod(int(k), 8) for k in np.argsort(patch.reshape(-1))[::-1][:3]]
    score, mods, total = defaultdict(float), defaultdict(float), 0.0
    for r, c in hot:
        key, u = f"{r},{c}", float(patch[r, c])
        total += u * index["T"].get(key, 0.0)
        for t, w in index["V"].get(key, {}).items():
            score[t] += u * w
        for m, w in index["M"].get(key, {}).items():
            mods[m] += u * w
    if total <= 0:
        return {"hot_patches": len(hot) if not fallback else 0, "traced_share": 0.0, "locations": [], "modules": []}
    locs = []
    for t, s in sorted(score.items(), key=lambda kv: -kv[1])[:top]:
        w = index["where"].get(t, {})
        locs.append({"kind": w.get("kind"), "name": w.get("name"), "line": w.get("line"), "code": w.get("code", ""),
                     "share": round(s / total, 3)})
    return {"hot_patches": 0 if fallback else len(hot), "worst_patches_used": fallback,
            "traced_share": round(sum(score.values()) / total, 3), "locations": locs,
            "modules": [{"module": m, "share": round(s / total, 3)} for m, s in sorted(mods.items(), key=lambda kv: -kv[1])[:4]]}
