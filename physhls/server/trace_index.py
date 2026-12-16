"""Per-patch tracing index of one placed layout: which C locations the nets in each 32x32 patch come from.

attribute.py traces the hotspots of ONE utilisation map. Its score is linear in the patches, so it can be split:
for every patch store (a) the pin count of the nets touching it and (b) that weight spread over the C locations
named by those nets. Any utilisation map (prediction of any model, or the truth) is then traced later without
the DEF file:  score[tag] = sum over hot patches of util * V[patch][tag],  total = sum util * T[patch].

    python trace_index.py <run_dir> <kernel.cpp>          -> <run_dir>/trace_index.json
    python trace_index.py --all <runs_dir> <kernels_dir>   (every run that has placed.def[.gz] and summary.json)
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "local"))
from extract import read_def          # noqa: E402
from attribute import c_index, tags   # noqa: E402

G, P = 256, 32


def index_run(run, src):
    run, src = Path(run), Path(src)
    units, die, comps, pins, nets, net_names = read_def(run / "placed.def")
    x0, y0, x1, y1 = die
    bw, bh = (x1 - x0) / G, (y1 - y0) / G

    def patch_of(x, y):
        return int(np.clip((y - y0) // bh, 0, G - 1)) // P, int(np.clip((x - x0) // bw, 0, G - 1)) // P

    loc = {name: (x, y) for name, (_, x, y) in comps.items()}
    lines, labels, arrays = c_index(src)
    T = defaultdict(float)
    V = defaultdict(lambda: defaultdict(float))
    M = defaultdict(lambda: defaultdict(float))
    for net, conns in zip(net_names, nets):
        inside = defaultdict(int)
        for inst, pin in conns:
            xy = pins.get(pin) if inst == "PIN" else loc.get(inst)
            if xy is not None:
                inside[patch_of(*xy)] += 1
        if not inside:
            continue
        found = set()
        for nm in [net] + [f"{i}/{p}" if i != "PIN" else p for i, p in conns]:
            found.update(tags(nm, labels, arrays))
        insts = [i for i, _ in conns if i != "PIN"]
        for rc, n in inside.items():
            key = f"{rc[0]},{rc[1]}"
            T[key] += n
            for t in found:
                V[key][f"{t[0]}:{t[1]}"] += n / len(found)
            for i in insts:
                M[key][i.rsplit("/", 1)[0] if "/" in i else "(top)"] += n / len(insts)

    def line_of(kind, v):
        return int(v) if kind == "line" else labels.get(v) if kind == "loop" else arrays.get(v)

    where = {}
    for key in V:
        for t in V[key]:
            kind, v = t.split(":", 1)
            ln = line_of(kind, v)
            where[t] = {"kind": kind, "name": v, "line": ln, "code": lines[ln - 1].strip() if ln and ln <= len(lines) else ""}
    out = {"run": run.name, "source": src.name, "T": dict(T),
           "V": {k: {t: round(w, 3) for t, w in v.items()} for k, v in V.items()},
           "M": {k: {m: round(w, 3) for m, w in sorted(v.items(), key=lambda kv: -kv[1])[:12]} for k, v in M.items()},
           "where": where}
    (run / "trace_index.json").write_text(json.dumps(out))
    return out


def main():
    if sys.argv[1] == "--all":
        runs, kdir = Path(sys.argv[2]), Path(sys.argv[3])
        n = 0
        for s in sorted(runs.glob("*/summary.json")):
            run = s.parent
            k = json.loads(s.read_text()).get("kernel")
            src = kdir / f"{k}.cpp"
            have_def = (run / "placed.def").exists() or (run / "placed.def.gz").exists()
            if not have_def or not src.exists() or (run / "trace_index.json").exists():
                continue
            try:
                out = index_run(run, src)
                tot = sum(out["T"].values())
                traced = sum(sum(v.values()) for v in out["V"].values())
                print(f"{run.name}: {len(out['where'])} C locations, {traced / tot:.0%} of pin weight traced", flush=True)
                n += 1
            except Exception as e:                       # one bad layout must not stop the batch
                print(f"{run.name}: FAILED {type(e).__name__}: {e}", flush=True)
        print(f"indexed {n} runs")
    else:
        out = index_run(sys.argv[1], sys.argv[2])
        print(json.dumps({k: v for k, v in out.items() if k == "where"}, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    main()
