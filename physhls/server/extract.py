"""DEF + global-route guides -> one RouteVision sample (sample.npz) in the CircuitNet layout.

X (4, 256, 256): cell density, RUDY, pin RUDY, macro (no macros here, all zero)
label (256, 256): max(horizontal, vertical) global-route utilisation per gcell, resized to 256 x 256
Usage: python extract.py <run_dir> <tech.lef> <macro.lef> <max_layer> <params comma list>
"""
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np

G = 256
ADJUST = {'metal2': 0.5, 'metal3': 0.5}          # same layer adjustments as pnr.tcl
ADJUST_DEFAULT = 0.25


def opener(p):
    p = Path(p)
    if p.exists():
        return open(p, errors='ignore')
    return gzip.open(str(p) + '.gz', 'rt', errors='ignore')


def read_lef_layers(path):
    """routing layer -> (direction, pitch in microns)"""
    layers, cur = {}, None
    for line in open(path, errors='ignore'):
        t = line.split()
        if not t:
            continue
        if t[0] == 'LAYER' and len(t) == 2:
            cur = {'name': t[1]}
        elif cur is not None and t[0] == 'TYPE' and t[1] == 'ROUTING':
            cur['routing'] = True
        elif cur is not None and t[0] == 'DIRECTION':
            cur['dir'] = t[1]
        elif cur is not None and t[0] == 'PITCH':
            cur['pitch'] = float(t[1])
        elif cur is not None and t[0] == 'END' and len(t) == 2 and t[1] == cur['name']:
            if cur.get('routing'):
                layers[cur['name']] = (cur['dir'][0], cur['pitch'])
            cur = None
    return layers


def read_lef_sizes(path):
    sizes, cur = {}, None
    for line in open(path, errors='ignore'):
        t = line.split()
        if len(t) >= 2 and t[0] == 'MACRO':
            cur = t[1]
        elif cur and len(t) >= 4 and t[0] == 'SIZE':
            sizes[cur] = (float(t[1]), float(t[3]))
    return sizes


def read_def(path):
    text = opener(path).read()
    units = float(re.search(r'UNITS DISTANCE MICRONS (\d+)', text).group(1))
    x0, y0, x1, y1 = map(float, re.search(r'DIEAREA \( (\S+) (\S+) \) \( (\S+) (\S+) \)', text).groups())
    comps = {}
    sec = text.split('\nCOMPONENTS', 1)[1].split('\nEND COMPONENTS', 1)[0]
    for m in re.finditer(r'-\s+(\S+)\s+(\S+)\s+\+\s+(?:PLACED|FIXED)\s+\(\s*(\S+)\s+(\S+)\s*\)', sec):
        comps[m.group(1)] = (m.group(2), float(m.group(3)), float(m.group(4)))
    pins = {}
    if '\nPINS' in text:
        sec = text.split('\nPINS', 1)[1].split('\nEND PINS', 1)[0]
        for blk in sec.split(';'):
            m = re.search(r'-\s+(\S+)', blk)
            p = re.search(r'(?:PLACED|FIXED)\s+\(\s*(\S+)\s+(\S+)\s*\)', blk)
            if m and p:
                pins[m.group(1)] = (float(p.group(1)), float(p.group(2)))
    nets, net_names = [], []
    sec = text.split('\nNETS', 1)[1].split('\nEND NETS', 1)[0]
    for blk in sec.split(';'):
        conns = re.findall(r'\(\s*(\S+)\s+(\S+)\s*\)', blk)
        if conns:
            nets.append(conns)
            m = re.search(r'-\s+(\S+)', blk)
            net_names.append(m.group(1) if m else '')
    return units, (x0, y0, x1, y1), comps, pins, nets, net_names


def features(units, die, comps, pins, nets, sizes):
    x0, y0, x1, y1 = die
    bw, bh = (x1 - x0) / G, (y1 - y0) / G                     # bin size in DBU
    um = 1.0 / units
    density = np.zeros((G, G))
    centers = {}
    for name, (macro, x, y) in comps.items():
        w, h = sizes.get(macro, (0.0, 0.0))
        w, h = w * units, h * units
        centers[name] = (x + w / 2, y + h / 2)
        # spread the cell area over the bins it overlaps
        i0, i1 = int((x - x0) // bw), int((x + w - x0) // bw)
        j0, j1 = int((y - y0) // bh), int((y + h - y0) // bh)
        for i in range(max(i0, 0), min(i1, G - 1) + 1):
            ox = min(x + w, x0 + (i + 1) * bw) - max(x, x0 + i * bw)
            for j in range(max(j0, 0), min(j1, G - 1) + 1):
                oy = min(y + h, y0 + (j + 1) * bh) - max(y, y0 + j * bh)
                if ox > 0 and oy > 0:
                    density[j, i] += ox * oy
    density /= bw * bh

    diff = np.zeros((G + 1, G + 1))
    pin_rudy = np.zeros((G, G))
    for conns in nets:
        pts = []
        for inst, _ in conns:
            if inst == 'PIN':
                continue
            if inst in centers:
                pts.append(centers[inst])
        pts += [pins[p] for i, p in conns if i == 'PIN' and p in pins]
        if len(pts) < 2:
            continue
        xs, ys = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        w = max(xs.max() - xs.min(), bw) * um
        h = max(ys.max() - ys.min(), bh) * um
        v = (w + h) / (w * h)
        i0 = int(np.clip((xs.min() - x0) // bw, 0, G - 1)); i1 = int(np.clip((xs.max() - x0) // bw, 0, G - 1))
        j0 = int(np.clip((ys.min() - y0) // bh, 0, G - 1)); j1 = int(np.clip((ys.max() - y0) // bh, 0, G - 1))
        diff[j0, i0] += v; diff[j0, i1 + 1] -= v; diff[j1 + 1, i0] -= v; diff[j1 + 1, i1 + 1] += v
        pi = np.clip(((xs - x0) // bw).astype(int), 0, G - 1)
        pj = np.clip(((ys - y0) // bh).astype(int), 0, G - 1)
        np.add.at(pin_rudy, (pj, pi), v)
    rudy = diff.cumsum(0).cumsum(1)[:G, :G]
    return np.stack([density, rudy, pin_rudy, np.zeros((G, G))]).astype(np.float32)


def read_grt_table(log_path):
    """Final congestion report from openroad.log: layer -> (resource, demand) as counted by the router."""
    log = Path(log_path).read_text(errors='ignore') if Path(log_path).exists() else ''
    out = {}
    for m in re.finditer(r'^\s*(metal\d+)\s+(\d+)\s+(\d+)\s+[\d.]+%', log.split('Final congestion report')[-1], re.M):
        out[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return out


def label_map(guide_path, die, units, layers, max_layer, grt=None):
    x0, y0, x1, y1 = die
    rects = []
    for line in opener(guide_path):
        t = line.split()
        if len(t) == 5:
            rects.append((int(t[0]), int(t[1]), int(t[2]), int(t[3]), t[4]))
    gsize = np.bincount([r[2] - r[0] for r in rects]).argmax()   # most common guide width = one gcell
    nx, ny = int(np.ceil((x1 - x0) / gsize)), int(np.ceil((y1 - y0) / gsize))
    top = int(max_layer.replace('metal', ''))
    used = {n: v for n, v in layers.items() if 2 <= int(n.replace('metal', '')) <= top}
    per_layer = {n: np.zeros((ny + 1, nx + 1)) for n in used}
    for xa, ya, xb, yb, lay in rects:
        if lay not in used:
            continue
        i0, i1 = [min(max(int(v), 0), nx - 1) for v in ((xa - x0) // gsize, (xb - 1 - x0) // gsize)]
        j0, j1 = [min(max(int(v), 0), ny - 1) for v in ((ya - y0) // gsize, (yb - 1 - y0) // gsize)]
        d = per_layer[lay]
        d[j0, i0] += 1; d[j0, i1 + 1] -= 1; d[j1 + 1, i0] -= 1; d[j1 + 1, i1 + 1] += 1
    # Guides over-count (they mark allowed regions, and stack at pins), so each layer's map is
    # rescaled to the router's own total demand and capacity when the log has them.
    grt = grt or {}
    demand = {d: np.zeros((ny, nx)) for d in 'HV'}
    cap = {d: 0.0 for d in 'HV'}
    for n, (dr, pitch) in used.items():
        m = per_layer[n].cumsum(0).cumsum(1)[:ny, :nx]
        if n in grt and m.sum() > 0:
            resource, total = grt[n]
            demand[dr] += m * (total / m.sum())
            cap[dr] += resource / (nx * ny)
        else:
            demand[dr] += m
            cap[dr] += gsize / units / pitch * (1 - ADJUST.get(n, ADJUST_DEFAULT))
    util = {d: demand[d] / cap[d] for d in 'HV'}
    m = np.maximum(util['H'], util['V'])
    # resize gcell grid -> 256 x 256 (nearest), the same grid as the features
    jj = np.minimum((np.arange(G) * ny) // G, ny - 1)
    ii = np.minimum((np.arange(G) * nx) // G, nx - 1)
    return m[np.ix_(jj, ii)].astype(np.float32), {'gcell_um': gsize / units, 'grid': [nx, ny],
                                                   'mean_util_H': float(util['H'].mean()),
                                                   'mean_util_V': float(util['V'].mean())}


def main():
    run, tech, macro_lef, max_layer, params = sys.argv[1:6]
    run = Path(run)
    units, die, comps, pins, nets, _ = read_def(run / 'placed.def')
    X = features(units, die, comps, pins, nets, read_lef_sizes(macro_lef))
    label, info = label_map(run / 'route.guide', die, units, read_lef_layers(tech), max_layer,
                            read_grt_table(run / 'openroad.log'))
    p = np.array([float(v) for v in params.split(',')], np.float32)
    np.savez_compressed(run / 'sample.npz', X=X.astype(np.float16), label=label.astype(np.float16), params=p)
    patch = label.reshape(8, 32, 8, 32).mean(axis=(1, 3))
    info.update({'label_mean': float(label.mean()), 'label_max': float(label.max()),
                 'gcells_ge_0.9': float((label >= 0.9).mean()),
                 'patches_ge_0.6': int((patch >= 0.6).sum()), 'patches_ge_0.5': int((patch >= 0.5).sum()),
                 'cells': len(comps), 'nets': len(nets)})
    (run / 'extract.json').write_text(json.dumps(info))
    print(json.dumps(info))


if __name__ == '__main__':
    main()
