"""Validate the hotspot -> C tracing (progress-notes to-do #1).

For the configurations in configs/hier_check.txt the flow ran twice: flattened (as in the dataset) and with
the HLS module hierarchy kept (HIER=1). Using the TRUE utilisation map, it reports how much of the hotspot net
weight could be traced to C and where it points, so one can check by eye that e.g. a fully partitioned
histogram points at the `local` array and a fully partitioned FFT at `re` / `im`.

    python physhls/agent/trace_report.py            -> physhls/agent/results/trace_check.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PHYSHLS, RESULTS, RUNS, load_json, patches   # noqa: E402
from trace import trace                                         # noqa: E402

import numpy as np                                              # noqa: E402


def one(run):
    if not (run / "trace_index.json").exists() or not (run / "sample.npz").exists():
        return None
    t = trace(load_json(run / "trace_index.json"), patches(np.load(run / "sample.npz")["label"].astype(np.float32)))
    top = "; ".join(f"{l['kind']} {l['name']} (第 {l['line']} 行 {l['share']:.0%})" for l in t["locations"][:3])
    mods = ", ".join(f"{m['module']} {m['share']:.0%}" for m in t["modules"][:2])
    return t["traced_share"], top, mods


def main():
    lines = ["| 設定 | 版本 | 追溯到 C 的比例 | 前三個位置 | 主要模組 |", "|---|---|---|---|---|"]
    n = 0
    for l in (PHYSHLS / "configs" / "hier_check.txt").read_text(encoding="utf-8").splitlines():
        if not l.strip() or l.startswith("#"):
            continue
        hier = l.split()[0]
        flat = hier[:-len("_hier")]
        for name, label in ((flat, "攤平（dataset）"), (hier, "保留階層 HIER=1")):
            r = one(RUNS / name)
            if r:
                n += 1
                lines.append(f"| {flat} | {label} | {r[0]:.0%} | {r[1]} | {r[2]} |")
            else:
                lines.append(f"| {flat} | {label} | （沒有 trace_index） | | |")
    RESULTS.mkdir(parents=True, exist_ok=True)
    md = "# 熱點溯源驗證（真實使用率圖）\n\n" + "\n".join(lines) + "\n"
    (RESULTS / "trace_check.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"{n} traced runs -> {RESULTS / 'trace_check.md'}")


if __name__ == "__main__":
    main()
