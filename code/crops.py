"""Turn one module (a quadrilateral in the image) into a fixed-size, upright crop plus a few scalar features."""
import cv2
import numpy as np

from ir_palette import to_gray3

import os as _os

# SOLAR_CROP=WxH (e.g. 256x448) switches the crop size for a whole run (crops, training and prediction alike)
CROP_W, CROP_H = (int(v) for v in _os.environ.get("SOLAR_CROP", "192x320").split("x"))
# SOLAR_CTX=1.6 cuts the module plus a margin (quad scaled about its centre) so the model also sees the neighbours
CTX = float(_os.environ.get("SOLAR_CTX", "1.0"))
# SOLAR_DIFF=1 (IR only): channel 2 becomes "this module minus the pixel-wise median module of the same frame"
# (Frame.set_modules must be called with all module outlines of the frame). Fixed-position bright parts that every
# module has (junction box, frame edges) and a frame-wide temperature level cancel; only what is special about this
# module remains. Without set_modules (or with < 3 modules) channel 2 stays the module-normalised view.
DIFF = _os.environ.get("SOLAR_DIFF", "0") == "1"
N_SCAL = 4


def order_quad(pts):
    """Any polygon -> 4 corners ordered tl, tr, br, bl with the long side vertical (portrait)."""
    p = np.asarray(pts, np.float32)
    if len(p) == 2:
        (x1, y1), (x2, y2) = p
        p = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], np.float32)
    elif len(p) != 4:
        p = cv2.boxPoints(cv2.minAreaRect(p))
    c = p.mean(0)
    p = p[np.argsort(np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0]))]      # clockwise on screen
    p = np.roll(p, -int(np.argmin(p.sum(1))), axis=0)                  # start at top-left
    top = np.linalg.norm(p[1] - p[0]) + np.linalg.norm(p[2] - p[3])
    side = np.linalg.norm(p[3] - p[0]) + np.linalg.norm(p[2] - p[1])
    if top > side:                                                     # landscape -> rotate to portrait
        p = np.roll(p, -1, axis=0)
    return p


def local_norm(raw):
    """Per-crop contrast stretch: where is this module hotter than its own typical temperature?"""
    r = raw.astype(np.float32)
    med = np.median(r)
    lo, hi = np.percentile(r, [5, 95])
    sd = max((hi - lo) / 3.29, 2.0)
    return np.clip((r - med) / (3 * sd) * 127 + 128, 0, 255).astype(np.uint8)


class Frame:
    """Per-image preprocessing shared by all modules of the image."""

    def __init__(self, img, mod):
        self.mod = mod
        self.h, self.w = img.shape[:2]
        fg = img.max(axis=2) > 12
        if mod == "IR":
            g = to_gray3(img)[..., 0].astype(np.float32)                 # colour palette -> gray
            v = g[fg] if fg.any() else g.ravel()
            self.med = float(np.median(v))
            lo, hi = np.percentile(v, [5, 95])
            self.std = float(max((hi - lo) / 3.29, 2.0))                 # robust std of the whole image
            norm = np.clip((g - self.med) / (3 * self.std) * 127 + 128, 0, 255)
            self.src = np.dstack([g, norm]).astype(np.uint8)
        else:
            self.src = img
        self.ref = None

    def _warp(self, pts):
        q = order_quad(pts)
        dst = np.array([[0, 0], [CROP_W, 0], [CROP_W, CROP_H], [0, CROP_H]], np.float32)
        qc = q if CTX == 1.0 else ((q - q.mean(0)) * CTX + q.mean(0)).astype(np.float32)
        M = cv2.getPerspectiveTransform(qc, dst)
        return q, cv2.warpPerspective(self.src, M, (CROP_W, CROP_H), flags=cv2.INTER_LINEAR)

    def set_modules(self, polys):
        """SOLAR_DIFF: pixel-wise median of all modules of this frame, as the same-frame reference."""
        if not DIFF or self.mod != "IR":
            return
        polys = [p for p in polys if p is not None and len(p) >= 2]
        if len(polys) < 3:
            self.ref = None
            return
        stack = np.stack([self._warp(p)[1][..., 0].astype(np.float32) for p in polys])
        self.ref = np.median(stack, 0)

    def crop(self, pts):
        """-> (crop HxWx3 uint8, 4 scalars). IR channels: raw, image-normalised, module-normalised
        (SOLAR_DIFF: module minus same-frame median module)."""
        q, c = self._warp(pts)
        area = cv2.contourArea(q)
        w = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
        h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
        s = [float(np.log(max(area, 1) / (self.w * self.h))), float(h / max(w, 1))]
        if self.mod == "IR":
            raw = c[..., 0].astype(np.float32)
            s += [float((raw.mean() - self.med) / self.std), float((np.percentile(raw, 99) - self.med) / self.std)]
            if DIFF and self.ref is not None:
                r = raw - self.ref
                r -= np.median(r)               # drop the module's overall offset (whole-module warmth is not a hotspot)
                d = np.clip(r / (3 * self.std) * 127 * 1.5 + 128, 0, 255).astype(np.uint8)
                c = np.dstack([c[..., 0], c[..., 1], d])
            else:
                c = np.dstack([c[..., 0], c[..., 1], local_norm(c[..., 0])])
        else:
            g = c.mean(2)
            s += [float(g.mean() / 255), float(g.std() / 255)]
        return c, s
