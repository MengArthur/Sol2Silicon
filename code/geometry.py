"""Snap detected module boxes to the blacked-out background.

Everything outside the annotated modules is filled with black (train and test alike), so the
non-black area is the union of all module polygons. A detector only has to say how many modules
there are and roughly where; the exact outline comes from the mask:

  1. paint every detection into an id map (higher confidence wins overlaps), restricted to non-black pixels
  2. let each detection grow into nearby unclaimed non-black pixels (nearest detection, limited distance)
  3. a detection that is alone in its connected component takes the whole component
  4. fit a quadrilateral to each cell; detections left with almost no pixels (on black / duplicates) are dropped
"""
import cv2
import numpy as np
from shapely.geometry import Polygon


def fg_mask(img, thr=12):
    return (img.max(axis=2) > thr).astype(np.uint8)


def _fit_quad(cell, x0, y0, grow):
    cs, _ = cv2.findContours(cell, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None
    cnt = max(cs, key=cv2.contourArea)
    hull = cv2.convexHull(cnt)
    if len(hull) < 3 or cv2.contourArea(hull) < 4:
        return None
    peri = cv2.arcLength(hull, True)
    quad = None
    for eps in (0.02, 0.03, 0.05, 0.08):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            quad = ap[:, 0, :].astype(np.float64)
            break
    if quad is None:
        quad = cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float64)
    quad += (x0, y0)
    p = Polygon(quad)
    if not p.is_valid or p.area <= 0:
        return None
    if grow:                                   # optional outward/inward offset (0 was best on the training set)
        p = p.buffer(grow, join_style=2)
        if p.is_empty or p.geom_type != "Polygon":
            return None
    pts = np.asarray(p.exterior.coords)[:-1]
    return [[round(float(x), 1), round(float(y), 1)] for x, y in pts]


def refine(img, polys, confs=None, thr=12, max_grow=0.10, min_keep=0.3, grow=0.0, debug=None, extras=None):
    """img: original BGR image; polys: list of (N,2) arrays; returns list (same length) of point lists or None."""
    H, W = img.shape[:2]
    n = len(polys)
    if n == 0:
        return []
    m = fg_mask(img, thr)
    _, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    order = np.argsort(confs) if confs is not None else np.arange(n)[::-1]
    idmap = np.zeros((H, W), np.int32)
    ipolys = [np.round(np.asarray(p, np.float64)).astype(np.int32) for p in polys]
    for i in order:
        cv2.fillPoly(idmap, [ipolys[i]], int(i) + 1)
    idmap[m == 0] = 0

    det_area = np.array([max(cv2.contourArea(np.asarray(p, np.float32)), 1.0) for p in polys])
    short = np.array([min(cv2.minAreaRect(np.asarray(p, np.float32))[1]) for p in polys])

    # component each detection lives in (majority label under its painted pixels)
    comp = np.zeros(n + 1, np.int64)
    flat_id, flat_lab = idmap.ravel(), lab.ravel()
    sel = flat_id > 0
    if sel.any():
        pair = flat_id[sel].astype(np.int64) * (lab.max() + 1) + flat_lab[sel]
        u, c = np.unique(pair, return_counts=True)
        det_of, lab_of = u // (lab.max() + 1), u % (lab.max() + 1)
        for d in np.unique(det_of):
            k = det_of == d
            comp[d] = lab_of[k][c[k].argmax()]

    # grow into unclaimed foreground: nearest detection, same component, limited distance
    src = (idmap == 0).astype(np.uint8)
    if src.any() and not src.all():
        dist, lbl = cv2.distanceTransformWithLabels(src, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
        lut = np.zeros(int(lbl.max()) + 1, np.int32)
        lut[lbl[src == 0]] = idmap[src == 0]
        near = lut[lbl]
        lim = np.concatenate([[0.0], max_grow * short])
        ok = (idmap == 0) & (m > 0) & (dist <= lim[near]) & (lab == comp[near])
        idmap[ok] = near[ok]

    cell_area = np.bincount(idmap.ravel(), minlength=n + 1)
    comp_area = np.bincount(lab.ravel())
    dets_in_comp = np.bincount(comp[1:][comp[1:] > 0], minlength=len(comp_area))

    out = [None] * n
    for i in range(n):
        d = i + 1
        if cell_area[d] < min_keep * det_area[i] or comp[d] == 0:
            continue
        c = comp[d]
        whole = dets_in_comp[c] == 1 and cell_area[d] >= 0.6 * comp_area[c] and comp_area[c] <= 1.8 * det_area[i]
        pad = int(max_grow * short[i]) + 3
        x, y, w, h = cv2.boundingRect(ipolys[i])
        if whole:
            x0, y0, cw, ch = (int(v) for v in stats[c, :4])
            cell = (lab[y0:y0 + ch, x0:x0 + cw] == c).astype(np.uint8)
        else:
            x0, y0 = max(x - pad, 0), max(y - pad, 0)
            cell = (idmap[y0:y + h + pad, x0:x + w + pad] == d).astype(np.uint8)
        out[i] = _fit_quad(cell, x0, y0, grow)
        if debug is not None:
            debug[i] = 'whole' if whole else 'part'
    if extras is not None:
        extras.extend(_recover(m, idmap, det_area, out))
    return out


def _recover(m, idmap, det_area, out):
    """Module-sized non-black regions that no detection claimed -> extra modules (missed by the detector)."""
    kept = [a for a, o in zip(det_area, out) if o is not None]
    if not kept:
        return []
    med = float(np.median(kept))
    left = ((m > 0) & (idmap == 0)).astype(np.uint8)
    left = cv2.morphologyEx(left, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(left, connectivity=4)
    found = []
    for c in range(1, n):
        x0, y0, w, h, area = (int(v) for v in stats[c])
        if not 0.5 * med <= area <= 1.6 * med:
            continue
        cell = (lab[y0:y0 + h, x0:x0 + w] == c).astype(np.uint8)
        cs, _ = cv2.findContours(cell, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        (_, (rw, rh), _) = cv2.minAreaRect(max(cs, key=cv2.contourArea))
        if rw * rh <= 0 or area / (rw * rh) < 0.8:          # not a clean quadrilateral
            continue
        q = _fit_quad(cell, x0, y0, 0.0)
        if q is not None:
            found.append(q)
    return found
