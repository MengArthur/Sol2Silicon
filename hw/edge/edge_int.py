"""Integer (8-bit) reference of the edge classifier - the exact arithmetic the HLS kernel implements.

Layout of one model (edge_model.json):
  H, W            input size (module crop, 1 channel, uint8, 128 = the module's own median temperature)
  conv1 / conv2   3x3 valid convolution -> >> shift -> clamp 0..255 -> 2x2 max-pool
  fc              fully connected on the flattened (channel, row, col) feature map -> K raw integer scores
  score[0]        anomaly logit * 2^out_frac ; score[1:4] root-cause logits * 2^out_frac
"""
import json

import numpy as np


def load(path):
    m = json.load(open(path, encoding="utf-8"))
    for k in ("W1", "B1", "W2", "B2", "WF", "BF"):
        m[k] = np.asarray(m[k], np.int64)
    return m


def _conv_pool(x, W, B, shift):
    n, _, h, w = x.shape
    oh, ow = h - 2, w - 2
    acc = np.zeros((n, W.shape[0], oh, ow), np.int64) + B[None, :, None, None]
    for ky in range(3):
        for kx in range(3):
            acc += np.einsum("oc,nchw->nohw", W[:, :, ky, kx], x[:, :, ky:ky + oh, kx:kx + ow])
    a = np.clip(acc >> shift, 0, 255)
    ph, pw = oh // 2, ow // 2
    return a[:, :, :ph * 2, :pw * 2].reshape(n, W.shape[0], ph, 2, pw, 2).max(axis=(3, 5))


def forward_int(m, img):
    """img: (N, H, W) uint8 -> (N, K) int64 raw scores."""
    x = img.astype(np.int64)[:, None] - 128
    a = _conv_pool(x, m["W1"], m["B1"], m["S1"])
    a = _conv_pool(a, m["W2"], m["B2"], m["S2"])
    return a.reshape(len(img), -1) @ m["WF"].T + m["BF"]


def prob(m, scores):
    """Anomaly probability from raw scores."""
    return 1 / (1 + np.exp(-scores[:, 0] / float(1 << m["out_frac"])))


def shapes(m):
    p1 = ((m["H"] - 2) // 2, (m["W"] - 2) // 2)
    p2 = ((p1[0] - 2) // 2, (p1[1] - 2) // 2)
    return p1, p2
