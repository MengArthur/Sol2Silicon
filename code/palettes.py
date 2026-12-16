"""Thermal colour palettes WITHOUT any information from the test set.

Inference (colour -> gray): hot-metal / iron-type thermal palettes (black -> purple -> red -> orange -> yellow ->
white) are designed so that brightness rises monotonically with temperature, so the standard luminance
Y = 0.299 R + 0.587 G + 0.114 B is a monotone temperature proxy for any palette of that family. No palette has to be
known or measured.

Training (gray -> colour, data augmentation): a generic iron palette defined by hand-picked colour stops of that
family (not fitted to any image), applied to TRAINING images with a random temperature window. The crops are then
converted back with the same luminance rule used at inference, so training and test go through the same path.
"""
import cv2
import numpy as np

# generic iron palette: (position 0..1, R, G, B)
IRON_STOPS = np.array([
    (0.00, 0, 0, 0),
    (0.15, 40, 0, 95),
    (0.30, 115, 0, 145),
    (0.45, 190, 25, 115),
    (0.60, 240, 85, 40),
    (0.75, 255, 165, 0),
    (0.90, 255, 235, 90),
    (1.00, 255, 255, 255),
], np.float32)

_POS = IRON_STOPS[:, 0]
_BGR = IRON_STOPS[:, [3, 2, 1]]


def iron_bgr(t):
    """t in [0, 1] (any shape) -> BGR float array (..., 3)"""
    t = np.clip(t, 0, 1)
    return np.stack([np.interp(t, _POS, _BGR[:, c]) for c in range(3)], -1)


def luma(img_bgr):
    """BGR uint8 -> float32 luminance (0..255)"""
    b, g, r = (img_bgr[..., i].astype(np.float32) for i in range(3))
    return 0.299 * r + 0.587 * g + 0.114 * b


def colour_to_gray3(img_bgr):
    """colour thermal image -> 3-channel gray (luminance); the blacked-out background stays 0"""
    y = np.clip(luma(img_bgr), 0, 255).astype(np.uint8)
    y[img_bgr.max(axis=2) <= 12] = 0
    return cv2.merge([y, y, y])
