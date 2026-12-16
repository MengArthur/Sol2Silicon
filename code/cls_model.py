"""Module classifier: pretrained backbone + scalar features -> anomaly logit and root-cause logits."""
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from crops import CROP_H, CROP_W, N_SCAL, local_norm
from synth import synth_crack, synth_hotspot

MEAN = np.array([0.485, 0.456, 0.406], np.float32) * 255
STD = np.array([0.229, 0.224, 0.225], np.float32) * 255
SCAL_MEAN = {"EO": [-5.0, 1.7, 0.4, 0.15], "IR": [-5.0, 1.7, 0.0, 2.0]}
SCAL_STD = {"EO": [1.5, 0.4, 0.2, 0.1], "IR": [1.5, 0.4, 1.5, 2.0]}


class Net(nn.Module):
    def __init__(self, backbone, pretrained=True):
        super().__init__()
        import timm
        self.size = None
        kw = {}
        if "vit" in backbone or "dinov" in backbone or "eva" in backbone:
            p = 14 if "patch14" in backbone else 16
            self.size = (CROP_H // p * p + (p if CROP_H % p else 0), CROP_W // p * p + (p if CROP_W % p else 0))
            kw["img_size"] = self.size
        self.b = timm.create_model(backbone, pretrained=pretrained, num_classes=0, **kw)
        d = self.b.num_features
        self.s = nn.Sequential(nn.Linear(N_SCAL, 32), nn.GELU())
        self.drop = nn.Dropout(0.2)
        self.anom = nn.Linear(d + 32, 1)
        self.cause = nn.Linear(d + 32, 3)

    def forward(self, x, scal):
        if self.size is not None and x.shape[-2:] != self.size:
            x = F.interpolate(x, size=self.size, mode="bilinear", align_corners=False)
        f = self.drop(torch.cat([self.b(x), self.s(scal)], 1))
        return self.anom(f)[:, 0], self.cause(f)


def to_tensor(crop):
    return torch.from_numpy(((crop.astype(np.float32) - MEAN) / STD).transpose(2, 0, 1).copy())


def norm_scal(scal, mod):
    return torch.tensor((np.asarray(scal, np.float32) - SCAL_MEAN[mod]) / SCAL_STD[mod], dtype=torch.float32)


class CropSet(torch.utils.data.Dataset):
    """items: list of dicts {x: uint8 crop or (array, index), y, cause, w, scal}; train=True adds augmentation."""

    def __init__(self, X, items, mod, train, synth_p=0.15):
        self.X, self.items, self.mod, self.train, self.synth_p = X, items, mod, train, synth_p
        self.normals = [i for i, it in enumerate(items) if it["y"] == 0 and it.get("src", 0) == 0]

    def __len__(self):
        return len(self.items)

    def _aug(self, c, rng):
        if rng.rand() < 0.5:
            c = c[:, ::-1]
        if rng.rand() < 0.5:
            c = c[::-1]
        c = np.ascontiguousarray(c)
        if rng.rand() < 0.3:                                 # looks like a module seen from further away
            f = rng.uniform(0.2, 0.7)
            small = cv2.resize(c, (max(int(CROP_W * f), 8), max(int(CROP_H * f), 8)), interpolation=cv2.INTER_AREA)
            c = cv2.resize(small, (CROP_W, CROP_H), interpolation=cv2.INTER_LINEAR)
        if rng.rand() < 0.2:
            c = cv2.GaussianBlur(c, (3, 3), 0)
        if rng.rand() < 0.25:
            c = cv2.imdecode(cv2.imencode(".jpg", c, [cv2.IMWRITE_JPEG_QUALITY, int(rng.randint(35, 90))])[1], 1)
        c = c.astype(np.float32)
        a, b, g = rng.uniform(0.75, 1.3), rng.uniform(-25, 25), rng.uniform(0.7, 1.4)
        if self.mod == "IR":                                 # gain / offset / non-linear palette response
            raw = np.clip(255 * (np.clip(c[..., 0] * a + b, 0, 255) / 255) ** g, 0, 255)
            c[..., 0] = raw
            c[..., 1] = np.clip((c[..., 1] - 128) * rng.uniform(0.7, 1.4) + 128 + rng.uniform(-15, 15), 0, 255)
            c[..., 2] = local_norm(raw)
        else:
            c = np.clip(255 * (np.clip(c * a + b, 0, 255) / 255) ** g, 0, 255)
            if rng.rand() < 0.5:                             # colour temperature
                c = np.clip(c * rng.uniform(0.9, 1.1, 3), 0, 255)
        return c.astype(np.uint8)

    def __getitem__(self, i):
        it = self.items[i]
        c = self.X[it["x"]] if isinstance(it["x"], (int, np.integer)) else it["x"]
        y, cause, w, scal = it["y"], it["cause"], it.get("lw", 1.0), list(it["scal"])
        if self.train:
            rng = np.random.RandomState(torch.randint(0, 2 ** 31 - 1, (1,)).item())
            big = self.mod == "IR" or scal[0] > -4.5         # cracks are only annotated on close-ups
            if y == 0 and it.get("src", 0) == 0 and big and rng.rand() < self.synth_p:
                c, cause = (synth_hotspot if self.mod == "IR" else synth_crack)(np.array(c), rng)
                y, w = 1, 0.5
                if self.mod == "IR":
                    scal[3] += 1.5
            c = self._aug(np.array(c), rng)
            scal = [s + rng.normal(0, 0.15) for s in scal]
        return to_tensor(np.asarray(c)), norm_scal(scal, self.mod), torch.tensor(float(y)), torch.tensor(cause), torch.tensor(float(w))


def tta_predict(models, x, scal):
    """Mean over models and 4 flips. Returns (p_anomaly [B], p_cause [B,3])."""
    pa, pc = 0, 0
    views = [x, x.flip(-1), x.flip(-2), x.flip(-1).flip(-2)]
    for m in models:
        for v in views:
            a, c = m(v, scal)
            pa = pa + torch.sigmoid(a.float())
            pc = pc + torch.softmax(c.float(), 1)
    n = len(models) * len(views)
    return pa / n, pc / n
