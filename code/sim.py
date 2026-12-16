"""Training-frame simulation (data augmentation) WITHOUT any information from the test set.

Only the training set and generic assumptions are used:
  - module size: a frame is shrunk so that its modules get a size drawn log-uniformly from the range of module sizes
    that exists in the TRAINING set itself (5th..95th percentile of all training module areas: IR 165 .. 32k px,
    EO 700 .. 127k px). Never enlarged; the
    shrunk frame is pasted at a random place of a black canvas of the same size (outside the modules everything is
    black anyway).
  - colour palette (IR): the generic iron palette of palettes.py with a random temperature window (where the coolest
    2%, the median and the hottest 2% of the module pixels land on the palette, drawn from broad uniform ranges).
    The crops are then cut through the normal inference path (crops.Frame -> ir_palette.to_gray3 = luminance).
"""
import cv2
import numpy as np

from palettes import iron_bgr

AREA_RANGE = {"IR": (165.0, 32000.0), "EO": (700.0, 127000.0)}    # p5..p95 of TRAINING module areas (px)


def sample_area(mod, rng):
    lo, hi = AREA_RANGE[mod]
    return float(np.exp(rng.uniform(np.log(lo), np.log(hi))))


def _jpeg(img, rng, lo=75, hi=95):
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(rng.randint(lo, hi + 1))])[1],
                        cv2.IMREAD_COLOR)


def median_area(shapes):
    a = [cv2.contourArea(np.asarray(s["points"], np.float32)) for s in shapes]
    return float(np.median(a)) if a else 0.0


def shrink(img, shapes, target, rng, min_factor=0.85):
    """modules -> ~target px (random place on a black canvas of the same size). None if it would not shrink."""
    cur = median_area(shapes)
    if cur <= 0:
        return None
    f = float(np.sqrt(target / cur))
    if f > min_factor:
        return None
    H, W = img.shape[:2]
    small = cv2.resize(img, (max(int(round(W * f)), 1), max(int(round(H * f)), 1)), interpolation=cv2.INTER_AREA)
    ox, oy = int(rng.randint(0, W - small.shape[1] + 1)), int(rng.randint(0, H - small.shape[0] + 1))
    canvas = np.zeros_like(img)
    canvas[oy:oy + small.shape[0], ox:ox + small.shape[1]] = small
    new = [dict(s, points=(np.asarray(s["points"], np.float32) * f + [ox, oy]).tolist()) for s in shapes]
    return canvas, new


def palette_render(gray, rng):
    """gray IR frame -> colour frame in the generic iron palette with a random temperature window"""
    g = gray.astype(np.float32)
    fg = g > 12
    if fg.sum() < 50:
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    p2, p50, p98 = np.percentile(g[fg], [2, 50, 98])
    w98 = rng.uniform(0.85, 1.0)
    w2 = rng.uniform(0.05, 0.5)
    w50 = rng.uniform(w2 + 0.15 * (w98 - w2), w98 - 0.15 * (w98 - w2))
    p50 = min(max(p50, p2 + 1), p98 - 1)
    lo_slope = (w50 - w2) / max(p50 - p2, 1.0)
    hi_slope = (w98 - w50) / max(p98 - p50, 1.0)
    t = np.where(g < p50, w50 + (g - p50) * lo_slope, w50 + (g - p50) * hi_slope)    # piecewise linear, extrapolated
    out = np.clip(iron_bgr(t) + rng.normal(0, 1.5, g.shape + (3,)), 0, 255)
    out[~fg] = 0
    return _jpeg(out.astype(np.uint8), rng)


def variants(mod, img, shapes, rng, n_extra=0):
    """-> list of (name, frame, shapes) simulated from one training frame (the original is NOT included).
    n_extra: additional copies for frames whose anomalies are a few rare physical modules."""
    out = []
    if mod == "IR":
        for _ in range(1 + n_extra):                                  # colour palette, at a random module size
            s = shrink(img, shapes, sample_area("IR", rng), rng)
            fr, shp = (s if s is not None else (img, shapes))
            out.append(("ir_colour", palette_render(fr[..., 1], rng), shp))
        s = shrink(img, shapes, sample_area("IR", rng), rng)           # gray, at a random module size
        if s is not None:
            out.append(("ir_gray_small", _jpeg(s[0], rng), s[1]))
    else:
        for _ in range(1 + n_extra):
            for _try in range(4):
                s = shrink(img, shapes, sample_area("EO", rng), rng)
                if s is not None:
                    out.append(("eo_small", _jpeg(s[0], rng, 80, 95), s[1]))
                    break
    return out
