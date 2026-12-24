"""Draw a synthetic EO / IR image pair, so the web page can be tried without any real inspection data.

  python demo/make_synthetic_pair.py            -> demo/images/{EO,IR}/{image,label}/synthetic_001.{jpg,json}

The panels, the crack and the hotspots are drawn by code. They only show how the interface works and say nothing
about detection accuracy.
"""
import json
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parent / "images"
ROWS, COLS = 2, 5
SCALE, SHIFT = 2, 30          # the two cameras see the same panels: IR = EO / SCALE, moved down by SHIFT pixels
CRACKED, HOT = (3,), (3, 6)   # panel 3: crack and heat; panel 6: heat without a visible crack


def panel_grid(w, h, pad, gap):
    pw, ph = (w - 2 * pad - (COLS - 1) * gap) // COLS, (h - 2 * pad - (ROWS - 1) * gap) // ROWS
    return [(pad + c * (pw + gap), pad + r * (ph + gap), pw, ph) for r in range(ROWS) for c in range(COLS)]


def ir_grid():
    return [(x // SCALE, y // SCALE + SHIFT, w // SCALE, h // SCALE) for x, y, w, h in panel_grid(1920, 1080, 110, 26)]


def label(boxes, bad, name):
    return {"shapes": [{"label": name if i in bad else "solar_panel",
                        "points": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]} for i, (x, y, w, h) in enumerate(boxes)]}


def eo(rng):
    img = np.zeros((1080, 1920, 3), np.uint8)
    for i, (x, y, w, h) in enumerate(panel_grid(1920, 1080, 110, 26)):
        cv2.rectangle(img, (x, y), (x + w, y + h), (112 + i, 74 + i, 46), -1)
        for k in range(1, 6):
            cv2.line(img, (x + k * w // 6, y), (x + k * w // 6, y + h), (170, 150, 130), 2)
        for k in range(1, 10):
            cv2.line(img, (x, y + k * h // 10), (x + w, y + k * h // 10), (170, 150, 130), 2)
        cv2.rectangle(img, (x, y), (x + w, y + h), (205, 205, 205), 7)
        if i in CRACKED:                                        # branching crack
            p0 = np.array([x + w * 0.5, y + h * 0.45])
            for a in np.linspace(0, 2 * np.pi, 9)[:-1]:
                p = p0.copy()
                for _ in range(9):
                    q = p + 20 * np.array([np.cos(a), np.sin(a)]) + rng.normal(0, 5, 2)
                    cv2.line(img, tuple(int(v) for v in p), tuple(int(v) for v in q), (235, 235, 235), 2, cv2.LINE_AA)
                    p = q
    return img


def ir(rng):
    img = np.zeros((600, 960), np.float32)
    for i, (x, y, w, h) in enumerate(ir_grid()):
        img[y:y + h, x:x + w] = 118 + rng.normal(0, 3, (h, w))
        if i in HOT:                                        # two hot cells
            yy, xx = np.mgrid[0:h, 0:w]
            cy, cx = h * (0.45 if i == 3 else 0.7), w * 0.5
            img[y:y + h, x:x + w] += 150 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * 24 ** 2))
    return cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    for mod, im in (("EO", eo(rng)), ("IR", ir(rng))):
        p = OUT / mod / "image" / "synthetic_001.jpg"
        p.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(p), im, [cv2.IMWRITE_JPEG_QUALITY, 92])
        lab = label(panel_grid(1920, 1080, 110, 26), CRACKED, "crack") if mod == "EO" else label(ir_grid(), HOT, "hotspot")
        q = OUT / mod / "label" / "synthetic_001.json"
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text(json.dumps(lab), encoding="utf-8")
        print("wrote", p, q)
