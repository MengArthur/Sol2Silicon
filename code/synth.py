"""Synthetic anomalies painted on normal module crops (few-shot data generation).

The training set contains only a handful of physically distinct defective modules, so the classifier
also sees artificial hot spots / cracks on many different normal modules from every scene.
"""
import cv2
import numpy as np

from crops import local_norm


def _soft(mask, k):
    k = int(k) | 1
    return cv2.GaussianBlur(mask.astype(np.float32), (k, k), 0)


def synth_hotspot(crop, rng):
    """crop: HxWx3 uint8 (raw, image-normalised, module-normalised). Returns (crop, cause index or -1)."""
    H, W = crop.shape[:2]
    m = np.zeros((H, W), np.float32)
    kind = rng.choice(["cell", "cells", "blob", "strip"], p=[0.3, 0.3, 0.15, 0.25])
    cause = -1
    if kind == "strip":                                   # bypass diode: a third of the module, full length
        w = int(W * rng.uniform(0.28, 0.38))
        x = int(rng.choice([0, (W - w) // 2, W - w]))
        m[:, x:x + w] = 1
        cause = 2
    elif kind == "blob":
        cx, cy = int(rng.randint(W // 8, 7 * W // 8)), int(rng.randint(H // 10, 9 * H // 10))
        cv2.ellipse(m, (cx, cy), (int(W * rng.uniform(0.08, 0.2)), int(H * rng.uniform(0.05, 0.14))),
                    float(rng.uniform(0, 180)), 0, 360, 1, -1)
    else:                                                 # heated cells (a module has 6 x 10..12 cells)
        cw, ch = W / 6, H / int(rng.choice([10, 12]))
        for _ in range(1 if kind == "cell" else int(rng.randint(2, 7))):
            i, j = int(rng.randint(0, 6)), int(rng.randint(0, int(H / ch)))
            nx, ny = int(rng.choice([1, 1, 2])), int(rng.choice([1, 1, 2, 3]))
            m[int(j * ch):int((j + ny) * ch), int(i * cw):int((i + nx) * cw)] = rng.uniform(0.6, 1.0)
    m = _soft(m, int(rng.choice([3, 5, 9])))
    amp = rng.uniform(25, 80)
    out = crop.astype(np.float32)
    out[..., 0] += amp * m
    out[..., 1] += amp * m * rng.uniform(0.8, 2.5)
    out = np.clip(out, 0, 255).astype(np.uint8)
    out[..., 2] = local_norm(out[..., 0])
    return out, cause


def synth_chip(crop, rng):
    """Local surface damage (the G01 look, also visible in many test close-ups): a few small, bright white,
    irregular chips on the glass, sometimes with short crack lines. Root cause = surface damage (index 1)."""
    H, W = crop.shape[:2]
    out = crop.astype(np.float32)
    alpha = np.zeros((H, W), np.float32)
    for _ in range(int(rng.choice([1, 1, 2, 2, 3, 4]))):
        cx, cy = rng.uniform(0.08, 0.92) * W, rng.uniform(0.05, 0.95) * H
        r = rng.uniform(2.5, 11.0)
        k = int(rng.randint(5, 10))
        ang = np.sort(rng.uniform(0, 2 * np.pi, k))
        rad = r * rng.uniform(0.45, 1.0, k)
        pts = np.stack([cx + rad * np.cos(ang), cy + rad * np.sin(ang) * rng.uniform(0.6, 1.4)], 1)
        cv2.fillPoly(alpha, [np.round(pts).astype(np.int32)], float(rng.uniform(0.75, 1.0)))
        if rng.rand() < 0.4:                              # short cracks running out of the chip
            for _ in range(int(rng.randint(1, 4))):
                a = rng.uniform(0, 2 * np.pi)
                L = r * rng.uniform(1.5, 5.0)
                cv2.line(alpha, (int(cx), int(cy)), (int(cx + L * np.cos(a)), int(cy + L * np.sin(a))),
                         float(rng.uniform(0.4, 0.8)), 1)
    alpha = _soft(alpha, int(rng.choice([1, 3, 3, 5])))[..., None]
    white = rng.uniform(215, 255)
    out = out * (1 - alpha) + white * alpha
    return np.clip(out, 0, 255).astype(np.uint8), 1


def synth_crack(crop, rng):
    """EO synthetic defect: 60% white surface chips, 40% shattered-glass texture."""
    if rng.rand() < 0.6:
        return synth_chip(crop, rng)
    return _shatter(crop, rng)


def _shatter(crop, rng):
    """Shattered-glass look: fine bright speckles and thin crack lines over part of the module."""
    H, W = crop.shape[:2]
    region = np.zeros((H, W), np.uint8)
    if rng.rand() < 0.5:                                  # half-plane
        y = 0 if rng.rand() < 0.5 else H
        pts = np.array([[0, rng.randint(0, H)], [W, rng.randint(0, H)], [W, y], [0, y]], np.int32)
        cv2.fillPoly(region, [pts], 1)
    else:
        cv2.ellipse(region, (int(rng.randint(0, W)), int(rng.randint(0, H))),
                    (int(W * rng.uniform(0.3, 0.9)), int(H * rng.uniform(0.2, 0.6))),
                    float(rng.uniform(0, 180)), 0, 360, 1, -1)
    reg = region.astype(np.float32)
    dots = (rng.rand(H, W) < rng.uniform(0.005, 0.03)).astype(np.float32) * reg
    dots = _soft(dots, 3) * rng.uniform(2.0, 4.0)
    lines = np.zeros((H, W), np.float32)
    c = np.array([rng.randint(0, W), rng.randint(0, H)])
    for _ in range(int(rng.randint(3, 9))):
        p = c.copy()
        for _ in range(int(rng.randint(2, 6))):
            q = p + rng.randint(-W // 3, W // 3 + 1, 2)
            cv2.line(lines, (int(p[0]), int(p[1])), (int(q[0]), int(q[1])), 1.0, 1)
            p = q
    lines = _soft(lines, 3) * reg
    bright = np.clip(dots + lines * rng.uniform(0.3, 1.0), 0, 1)[..., None]
    out = crop.astype(np.float32) * (1 - 0.15 * rng.rand() * reg[..., None]) + bright * rng.uniform(30, 90)
    return np.clip(out, 0, 255).astype(np.uint8), -1
