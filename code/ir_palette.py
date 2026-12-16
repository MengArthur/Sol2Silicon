"""Undo pseudo-colour thermal palettes (no information from the test set is used).

All training IR images are grayscale, but some test IR images are rendered with a colour palette.

to_gray3(img)              : luminance (palettes.colour_to_gray3). Iron / hot-metal palettes are designed so that
                             brightness rises with temperature, so luminance is a monotone temperature proxy for any
                             palette of that family; nothing about the specific palette has to be known.
to_gray3(img, curve=False) : nearest entry of the standard OpenCV INFERNO palette (used by predict.py for the module
                             detector, so the existing module detections stay reproducible). It saturates at the hot
                             end (yellow and white both map near 255), which is why the classifier uses luminance.
"""
import cv2
import numpy as np

from palettes import colour_to_gray3

_LUT = None


def _lut():
    global _LUT
    if _LUT is None:
        pal = cv2.applyColorMap(np.arange(256, dtype=np.uint8).reshape(-1, 1), cv2.COLORMAP_INFERNO)
        pal = pal[:, 0, :].astype(np.float32)                       # 256 x BGR
        g = np.arange(32, dtype=np.float32) * 8 + 4                  # 5-bit colour cube centres
        grid = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        idx = np.empty(len(grid), np.uint8)
        for i in range(0, len(grid), 4096):
            d = ((grid[i:i + 4096, None, :] - pal[None]) ** 2).sum(2)
            idx[i:i + 4096] = d.argmin(1)
        _LUT = idx.reshape(32, 32, 32)
    return _LUT


def is_colored(img):
    mx = img.max(axis=2)
    m = mx > 40
    if not m.any():
        return False
    return float((mx.astype(np.int16) - img.min(axis=2))[m].mean()) > 25


def to_gray3(img, curve=True):
    """BGR image -> 3-channel grayscale-looking image (unchanged if it is already gray). See module docstring."""
    if not is_colored(img):
        return img
    if curve:
        return colour_to_gray3(img)
    q = img >> 3
    gray = _lut()[q[..., 0], q[..., 1], q[..., 2]]
    gray[img.max(axis=2) <= 12] = 0                                  # keep the blacked-out background black
    return cv2.merge([gray, gray, gray])
