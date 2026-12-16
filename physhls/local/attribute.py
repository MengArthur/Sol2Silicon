"""
Trace predicted congestion hotspots back to the C source.

For one placed layout: predict the utilisation map with the PhysHLS U-Net, take the hotspot patches
(32x32 mean >= threshold), find the nets with pins inside them in placed.def, and turn the names Vitis HLS
gives those nets and instances into C locations:
    `..._ln29...`               an operation on source line 29
    `A_0_q0`, `buf_12_...`      array A / buf (partition 0 / 12) -> its declaration line
    `grp_..._Pipeline_prod_...`  module of the pipelined loop labelled `prod` (needs HIER=1 in run_one.sh)
Each net counts once per hotspot patch it has pins in, weighted by that patch's predicted utilisation.

    python physhls/local/attribute.py physhls/runs/<run> physhls/kernels/<kernel>.cpp [--label]
--label uses the true utilisation instead of the model (to check the tracing itself).
Writes <run>/attribution.json and prints a short report.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'server'))
from extract import read_def  # noqa: E402

G, P = 256, 32


def predict(sample, ckpt_dir):
    import torch
    sys.path.insert(0, str(HERE.parent))
    from routevision.dataset import Normalizer
    from routevision.models import UNet
    norm = Normalizer.from_json(ckpt_dir / 'physhls_norm.json')
    model = UNet(use_params=True, pretrained=False)
    model.load_state_dict(torch.load(ckpt_dir / 'physhls_unet.pt', map_location='cpu'))
    model.eval()
    x = torch.from_numpy(norm.x(sample['X'][None]))
    p = torch.from_numpy(norm.p(sample['params'][None]))
    with torch.no_grad():
        return model(x, p)[0].numpy()


def c_index(src):
    """Loop labels, array declarations and line text of the C source."""
    lines = src.read_text().splitlines()
    labels, arrays = {}, {}
    for i, line in enumerate(lines, 1):
        m = re.match(r'\s*(\w+)\s*:\s*$', line)
        if m and m.group(1) not in ('default', 'public', 'private'):
            labels[m.group(1)] = i + 1                        # the loop starts on the next line
        for name in re.findall(r'\b(?:dt|acc_t|short|int|char|unsigned char)\s+(\w+)\s*\[', line):
            arrays.setdefault(name, i)
        for name in re.findall(r'[,(]\s*(?:dt|acc_t|short|int|unsigned char)\s+(\w+)\s*\[', line):
            arrays.setdefault(name, i)
    return lines, labels, arrays


def tags(name, labels, arrays):
    """C locations named by one net or instance name: [('line', n) | ('array', a) | ('loop', l)]"""
    out = []
    for n in re.findall(r'_ln(\d+)', name):
        out.append(('line', int(n)))
    for lab in labels:
        if re.search(rf'Pipeline_{lab}(?:\b|_)', name) or re.search(rf'(?:^|_){lab}_loop', name):
            out.append(('loop', lab))
    leaf = name.split('/')[-1]
    for arr in arrays:
        if re.match(rf'{arr}(?:_\d+)*_(?:address|ce|we|d|q|load|addr|reg|fu|U|V|\d)', leaf) or leaf == arr:
            out.append(('array', arr))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('src')
    ap.add_argument('--model', default=str(HERE / 'train' / 'out'))
    ap.add_argument('--label', action='store_true', help='use the true utilisation map (checks the tracing only)')
    ap.add_argument('--threshold', type=float, default=0.6)
    ap.add_argument('--top', type=int, default=6)
    a = ap.parse_args()
    run, src = Path(a.run), Path(a.src)

    sample = np.load(run / 'sample.npz')
    util = sample['label'].astype(np.float32) if a.label else predict(sample, Path(a.model))
    patch = util.reshape(8, P, 8, P).mean(axis=(1, 3))
    hot = [(r, c) for r in range(8) for c in range(8) if patch[r, c] >= a.threshold]
    if not hot:                                   # nothing over the threshold: look at the 3 worst patches
        order = np.argsort(patch.reshape(-1))[::-1][:3]
        hot = [divmod(int(k), 8) for k in order]

    units, die, comps, pins, nets, net_names = read_def(run / 'placed.def')
    x0, y0, x1, y1 = die
    bw, bh = (x1 - x0) / G, (y1 - y0) / G

    def patch_of(x, y):
        # feature/label row 0 is y = y0 (the maps are stored with y increasing downwards in the image)
        return int(np.clip((y - y0) // bh, 0, G - 1)) // P, int(np.clip((x - x0) // bw, 0, G - 1)) // P

    loc = {name: (x, y) for name, (_, x, y) in comps.items()}
    hot_set = set(hot)
    lines, labels, arrays = c_index(src)
    score = defaultdict(float)
    module_score = defaultdict(float)
    total = 0.0
    for net, conns in zip(net_names, nets):
        inside = defaultdict(int)
        for inst, _ in conns:
            xy = pins.get(_) if inst == 'PIN' else loc.get(inst)
            if xy is None:
                continue
            rc = patch_of(*xy)
            if rc in hot_set:
                inside[rc] += 1
        if not inside:
            continue
        w = sum(float(patch[r, c]) * n for (r, c), n in inside.items())
        total += w
        names = [net] + [f'{i}/{p}' if i != 'PIN' else p for i, p in conns]
        found = set()
        for nm in names:
            found.update(tags(nm, labels, arrays))
        insts = [i for i, _ in conns if i != 'PIN']
        for i in insts:
            module_score[i.rsplit('/', 1)[0] if '/' in i else '(top)'] += w / len(insts)
        for t in found:
            score[t] += w / len(found)

    def line_of(t):
        kind, v = t
        return v if kind == 'line' else labels.get(v) if kind == 'loop' else arrays.get(v)

    ranked = sorted(score.items(), key=lambda kv: -kv[1])
    report = {
        'run': run.name, 'source': src.name, 'map': 'true label' if a.label else 'predicted',
        'hotspot_patches': [{'row': r, 'col': c, 'util': round(float(patch[r, c]), 3)} for r, c in hot],
        'traced_share': round(sum(score.values()) / total, 3) if total else 0.0,
        'locations': [{'kind': k, 'name': str(v), 'line': line_of((k, v)),
                       'code': lines[line_of((k, v)) - 1].strip() if line_of((k, v)) else '',
                       'share': round(s / total, 3)} for (k, v), s in ranked[:a.top]],
        'modules': [{'module': m, 'share': round(s / total, 3)}
                    for m, s in sorted(module_score.items(), key=lambda kv: -kv[1])[:a.top]],
    }
    (run / 'attribution.json').write_text(json.dumps(report, indent=1))
    print(f"{run.name}: {len(hot)} hotspot patches ({report['map']}), "
          f"{report['traced_share']:.0%} of hotspot net weight traced to C")
    for l in report['locations']:
        print(f"  {l['share']:6.1%}  {l['kind']:5s} {l['name']:12s} line {l['line']}: {l['code']}")
    print('  modules:', ', '.join(f"{m['module']} {m['share']:.0%}" for m in report['modules'][:4]))


if __name__ == '__main__':
    main()
