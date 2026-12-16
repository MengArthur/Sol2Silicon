"""Re-implementation of the official AI CUP localization score (README sections 5-6).

F1_TIoU: per class c, per image
  r(g) = IoU(g, p*) * inter/area(g),   p* = prediction with the largest intersection (ties -> earlier)
  s(p) = IoU(p, g*) * (1 - o),          g* = GT with the largest intersection (ties -> earlier)
         o = area(p ∩ other same-class GTs, outside g*) / area(p)
  duplicates: several p with the same g* -> keep the highest s (ties -> earlier), others 0
  R_c = Σr / #GT, P_c = Σs / #pred (subset-wide), F1_c, F1_TIoU = mean over classes with GT or pred.
Matching (for the text score): same class, IoU >= 0.5, greedy by IoU, one-to-one.
"""
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

CLASSES = ("solar_panel", "crack", "hotspot")
ANOMALIES = ("crack", "hotspot")


def to_poly(points):
    pts = [(float(x), float(y)) for x, y in points]
    if len(pts) == 2:
        (x1, y1), (x2, y2) = pts
        return box(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    g = Polygon(pts)
    if not g.is_valid:
        g = g.buffer(0)
    return g


def _inter(G, P):
    I = np.zeros((len(G), len(P)))
    if len(G) and len(P):
        gi, pi = STRtree(P).query(G, predicate="intersects")
        for a, b in zip(gi, pi):
            I[a, b] = G[a].intersection(P[b]).area
    return I


def _iou(I, Ag, Ap):
    U = Ag[:, None] + Ap[None, :] - I
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(I > 0, I / U, 0.0)


def score_image_class(G, P):
    """G, P: shapely geometries of one image and one class (P in submission order).
    Returns (sum_r, sum_s, n_matched_iou50)."""
    if not G or not P:
        return 0.0, 0.0, 0
    I = _inter(G, P)
    Ag = np.array([g.area for g in G])
    Ap = np.array([p.area for p in P])
    IoU = _iou(I, Ag, Ap)

    sum_r = 0.0
    for gi in range(len(G)):
        pi = int(np.argmax(I[gi]))
        if I[gi, pi] > 0:
            sum_r += IoU[gi, pi] * I[gi, pi] / Ag[gi]

    s = np.zeros(len(P))
    best = np.full(len(P), -1)
    for pi in range(len(P)):
        col = I[:, pi]
        gi = int(np.argmax(col))
        if col[gi] <= 0 or Ap[pi] <= 0:
            continue
        best[pi] = gi
        others = [k for k in np.nonzero(col > 0)[0] if k != gi]
        o = 0.0
        if others:
            extra = P[pi].intersection(unary_union([G[k] for k in others])).difference(G[gi]).area
            o = extra / Ap[pi]
        s[pi] = IoU[gi, pi] * (1 - o)
    for gi in set(best[best >= 0].tolist()):
        idx = np.nonzero(best == gi)[0]
        keep = idx[int(np.argmax(s[idx]))]
        s[idx[idx != keep]] = 0.0

    # greedy one-to-one matching at IoU >= 0.5
    pairs = [(-IoU[g, p], g, p) for g, p in zip(*np.nonzero(IoU >= 0.5))]
    used_g, used_p, n_match = set(), set(), 0
    for _, g, p in sorted(pairs):
        if g not in used_g and p not in used_p:
            used_g.add(g)
            used_p.add(p)
            n_match += 1
    return sum_r, float(s.sum()), n_match


def evaluate(gt, pred, keys=None):
    """gt, pred: {image_key: [{'label','points'}, ...]}; images in `keys` (default: all gt keys).
    Returns dict with per-class R/P/F1, F1_TIoU and IoU>=0.5 match rate for anomalies."""
    keys = list(gt) if keys is None else list(keys)
    acc = {c: dict(r=0.0, s=0.0, ng=0, np=0, match=0) for c in CLASSES}
    for k in keys:
        for c in CLASSES:
            G = [to_poly(o["points"]) for o in gt.get(k, []) if o["label"] == c]
            P = [to_poly(o["points"]) for o in pred.get(k, []) if o["label"] == c]
            r, s, m = score_image_class(G, P)
            a = acc[c]
            a["r"] += r
            a["s"] += s
            a["ng"] += len(G)
            a["np"] += len(P)
            a["match"] += m
    out, f1s = {}, []
    for c, a in acc.items():
        R = a["r"] / a["ng"] if a["ng"] else 0.0
        P = a["s"] / a["np"] if a["np"] else 0.0
        F = 2 * R * P / (R + P) if R + P > 0 else 0.0
        out[c] = dict(R=R, P=P, F1=F, n_gt=a["ng"], n_pred=a["np"],
                      match_rate=a["match"] / a["ng"] if a["ng"] else 0.0)
        if a["ng"] or a["np"]:
            f1s.append(F)
    out["F1_TIoU"] = float(np.mean(f1s)) if f1s else 0.0
    return out


def format_report(res):
    lines = [f"{'class':12s} {'F1':>7s} {'R':>7s} {'P':>7s} {'#GT':>6s} {'#pred':>6s} {'match@0.5':>9s}"]
    for c in CLASSES:
        r = res[c]
        mr = f"{r['match_rate']:.3f}" if c in ANOMALIES else "-"
        lines.append(f"{c:12s} {r['F1']:7.4f} {r['R']:7.4f} {r['P']:7.4f} {r['n_gt']:6d} {r['n_pred']:6d} {mr:>9s}")
    lines.append(f"F1_TIoU = {res['F1_TIoU']:.4f}")
    return "\n".join(lines)


if __name__ == "__main__":
    # README section 5 worked example: F1_crack ≈ 0.4346; with one extra invalid polygon ≈ 0.364
    rect = lambda x1, y1, x2, y2: [[x1, y1], [x2, y2]]
    gt = {"img": [{"label": "crack", "points": rect(0, 0, 10, 10)},
                  {"label": "crack", "points": rect(20, 0, 30, 10)}]}
    pr = {"img": [{"label": "crack", "points": rect(0, 0, 10, 8)},
                  {"label": "crack", "points": rect(0, 0, 10, 5)},
                  {"label": "crack", "points": rect(5, 0, 30, 10)}]}
    print("example F1_crack:", round(evaluate(gt, pr)["crack"]["F1"], 4), "(expect 0.4346)")
    pr["img"].append({"label": "crack", "points": [[0, 0], [1, 1], [2, 2]]})
    print("with invalid    :", round(evaluate(gt, pr)["crack"]["F1"], 4), "(expect 0.364)")
