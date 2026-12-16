"""Snap the INTERNAL edges of module quads to the visible seam between neighbouring modules.

The outer outline of a block of touching modules is exact (it is the edge of the blacked-out background), but the
boundary between two touching modules comes from the detector and is often off by a few pixels. On the training
set the annotated boundary lies on the visible gap (EO: bright frame line, IR: dark line) between the modules.
The score counts IoU x coverage per module, so a few pixels on a 35 x 56 px far-view module cost every class.

For every edge whose outside is foreground (= a neighbour module, i.e. an internal edge) we try parallel shifts
within +-R px and keep the shift with the strongest thin-line contrast (line vs. both sides), minus a small
penalty per pixel moved. The quad is rebuilt from its 4 (shifted) edge lines.
"""
import cv2
import numpy as np


def _gray(img):
    g = (0.299 * img[..., 2] + 0.587 * img[..., 1] + 0.114 * img[..., 0]).astype(np.float32)
    return cv2.GaussianBlur(g, (0, 0), 0.7)


def _sample(g, pts):
    x = np.clip(pts[:, 0], 0, g.shape[1] - 1.001)
    y = np.clip(pts[:, 1], 0, g.shape[0] - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    return (g[y0, x0] * (1 - fx) * (1 - fy) + g[y0, x0 + 1] * fx * (1 - fy)
            + g[y0 + 1, x0] * (1 - fx) * fy + g[y0 + 1, x0 + 1] * fx * fy)


def _intersect(p1, d1, p2, d2):
    A = np.array([d1, -d2]).T
    if abs(np.linalg.det(A)) < 1e-6:
        return None
    t = np.linalg.solve(A, p2 - p1)
    return p1 + t[0] * d1


def snap(img, quads, fg=None, rel=0.06, min_r=1.5, lam=0.15, side=None, step=0.25):
    """img BGR, quads: list of (4,2) arrays (any order of corners, convex). Returns list of (4,2) arrays."""
    g = _gray(img)
    if fg is None:
        fg = (img.max(axis=2) > 12)
    out = []
    for q in quads:
        q = np.asarray(q, np.float64)
        if len(q) != 4:
            out.append(q)
            continue
        c = q.mean(0)
        P, D, N, L = [], [], [], []
        for i in range(4):
            a, b = q[i], q[(i + 1) % 4]
            d = b - a
            ln = np.linalg.norm(d)
            d = d / max(ln, 1e-6)
            n = np.array([-d[1], d[0]])
            if np.dot(n, (a + b) / 2 - c) < 0:
                n = -n                                              # outward normal
            P.append(a.copy()); D.append(d); N.append(n); L.append(ln)
        for i in range(4):
            a, d, n, ln = P[i], D[i], N[i], L[i]
            span = L[(i + 1) % 4]                                    # module size across this edge
            t = np.linspace(0.15, 0.85, max(int(ln * 0.7), 8)) * ln
            base = a[None] + t[:, None] * d[None]
            out_pts = base + n * 3.0
            ox = np.clip(np.round(out_pts[:, 0]).astype(int), 0, fg.shape[1] - 1)
            oy = np.clip(np.round(out_pts[:, 1]).astype(int), 0, fg.shape[0] - 1)
            if fg[oy, ox].mean() < 0.8:                              # outer edge: already exact (mask)
                continue
            R = max(min_r, rel * span)
            w = side if side else max(1.5, 0.035 * span)
            best, bd = -1e9, 0.0
            for s in np.arange(-R, R + 1e-6, step):
                line = base + n * s
                v0 = _sample(g, line)
                v1 = _sample(g, line + n * w)
                v2 = _sample(g, line - n * w)
                resp = np.abs(v0 - 0.5 * (v1 + v2))
                score = np.median(resp) - lam * abs(s)
                if score > best:
                    best, bd = score, s
            P[i] = a + n * bd
        new = []
        for i in range(4):
            p = _intersect(P[i - 1], D[i - 1], P[i], D[i])
            new.append(p if p is not None else q[i])
        new = np.array(new)
        if not np.isfinite(new).all() or np.abs(new - q).max() > 0.25 * max(L):
            new = q
        out.append(new)
    return out
