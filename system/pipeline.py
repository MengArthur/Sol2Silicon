"""The inspection system for one frame: EO + IR image in, structured result out.

  detector (YOLO-OBB) -> outlines snapped to the black background -> module classifier ensemble
  -> cross-modal evidence -> root-cause sentence. Optionally the accelerator's bit-exact model runs next to
  the big classifier on the IR modules, so the two can be compared on live data.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "hw" / "edge"))
from assemble import EVIDENCE, choose_reason                      # noqa: E402
from align import link_modules                  # noqa: E402
from common import ANOMALY, CAUSES, RUNS, WORK, load_json         # noqa: E402
from common import ROOT as SOLAR                                  # noqa: E402
from crops import Frame                                           # noqa: E402
from ir_palette import to_gray3                                   # noqa: E402

try:                                                              # needs shapely; the competition mode does not
    from geometry import refine                                   # noqa: E402
except ImportError as _e:                                         # pragma: no cover
    refine = None
    print(f"outline refinement disabled ({_e}); install shapely for the live mode")

CAUSE_TEXT = {"C_through": "破裂深及導電層", "C_surface": "表面局部破損", "C_impact": "外力衝擊",
              "H_panel_crack": "模組板破裂導致發熱", "H_microcrack": "內部隱裂或電性異常", "H_bypass": "旁路二極體或電池串異常"}
DEFAULT_REASON = {"crack": "模組板破裂，導電路徑的完整性受到破壞。",
                  "hotspot": "推測為內部隱裂或電性異常，使局部電阻上升而產生異常發熱。"}


class Inspector:
    def __init__(self, mock=False, use_edge=True, device=None):
        self.mock = mock
        self.thr = {"EO": {"box": 0.25, "anom": 0.5}, "IR": {"box": 0.25, "anom": 0.5}}
        self.table, self.det, self.cls, self.edge = None, {}, {}, None
        if (WORK / "thresholds2.json").exists():
            self.thr = load_json(WORK / "thresholds2.json")
        if (WORK / "reason_table.json").exists():
            self.table = load_json(WORK / "reason_table.json")
        if use_edge:
            self._load_edge()
        if mock:
            return
        import torch
        from ultralytics import YOLO
        from cls_model import Net
        self.torch = torch
        self.dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        for mod in ("EO", "IR"):
            w = next((p for p in (RUNS / f"{mod}_v2_full" / "weights" / "best.pt", RUNS / f"{mod}_v2" / "weights" / "best.pt")
                      if p.exists()), None)
            if w is None:
                raise FileNotFoundError(f"no detector weights for {mod} under {RUNS}")
            self.det[mod] = YOLO(str(w))
            self.cls[mod] = []
            for ck in sorted((WORK / "cls" / mod).glob("*.pt")):
                d = torch.load(ck, map_location="cpu")
                m = Net(d["backbone"], pretrained=False)
                m.load_state_dict({n: v.float() for n, v in d["state"].items()})
                self.cls[mod].append(m.to(self.dev).eval())
            if not self.cls[mod]:
                raise FileNotFoundError(f"no classifier checkpoints for {mod} under {WORK / 'cls' / mod}")

    def _load_edge(self):
        try:
            import edge_int
            from gen_hls import EdgeLib
            mp = SOLAR / "hw_out" / "edge" / "edge_model.json"
            src = mp.parent / "kernel" / "edgecls.cpp"
            if mp.exists() and src.exists():
                m = edge_int.load(mp)
                self.edge = (m, EdgeLib(src, m), edge_int)
        except Exception as e:                                   # the accelerator model is optional
            print(f"edge model not loaded: {e}")

    # ------------------------------------------------------------------ stages
    def _detect(self, mod, img):
        if self.mock:                                            # connected components of the non-black area
            m = (img.max(2) > 12).astype(np.uint8)
            n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
            polys = []
            for c in range(1, n):
                if st[c, 4] >= 200:
                    cs, _ = cv2.findContours((lab == c).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    polys.append(cv2.boxPoints(cv2.minAreaRect(cs[0])).astype(np.float64))
            conf = np.full(len(polys), 0.9)
        else:
            feed = to_gray3(img) if mod == "IR" else img
            r = self.det[mod].predict(source=[feed], imgsz=1280 if mod == "EO" else 1024, conf=self.thr[mod]["box"],
                                      iou=0.3, agnostic_nms=True, max_det=450, half=self.dev == "cuda", verbose=False)[0]
            polys = list(r.obb.xyxyxyxy.cpu().numpy().astype(np.float64))
            conf = r.obb.conf.cpu().numpy()
        extras = []
        new = refine(img, polys, conf, extras=extras) if refine else [p.round(1).tolist() for p in polys]
        out = [(q, float(c)) for q, c in zip(new, conf) if q is not None] + [(q, 0.9) for q in extras]
        return out

    def _classify(self, mod, crops, scals):
        if not crops:
            return np.zeros((0, 4))
        if self.mock:                                            # crude stand-in: bright pixels inside the module
            out = []
            for c in crops:
                h, w = c.shape[:2]
                bright = (c[h // 6:h - h // 6, w // 6:w - w // 6].min(2) > 215).mean()
                out.append([min(1.0, float(bright) * (8 if mod == "IR" else 60)), 0.2, 0.6, 0.2])
            return np.array(out)
        from cls_model import norm_scal, to_tensor, tta_predict
        torch = self.torch
        res = []
        for i in range(0, len(crops), 64):
            x = torch.stack([to_tensor(c) for c in crops[i:i + 64]]).to(self.dev)
            s = torch.stack([norm_scal(v, mod) for v in scals[i:i + 64]]).to(self.dev)
            with torch.no_grad(), torch.autocast(self.dev, enabled=self.dev == "cuda"):
                pa, pc = tta_predict(self.cls[mod], x, s)
            res.append(np.concatenate([pa.float().cpu().numpy()[:, None], pc.float().cpu().numpy()], 1))
        return np.concatenate(res)

    def _edge(self, crops):
        m, lib, edge_int = self.edge
        imgs = np.stack([cv2.resize(np.ascontiguousarray(c[..., 2]), (m["W"], m["H"]), interpolation=cv2.INTER_AREA)
                         for c in crops])
        return edge_int.prob(m, lib.forward(imgs))

    # ------------------------------------------------------------------ one frame
    def inspect(self, eo, ir, frame="frame"):
        """eo, ir: BGR images (either may be None). Returns the result dictionary (JSON serialisable)."""
        t = {}
        mods, res = {"EO": eo, "IR": ir}, {"frame": frame, "modules": [], "summary": {}, "timing_ms": t}
        per = {}
        for mod, img in mods.items():
            if img is None:
                continue
            t0 = time.time()
            dets = self._detect(mod, img)
            t[f"{mod}_detect"] = round(1000 * (time.time() - t0))
            t0 = time.time()
            fr = Frame(img, mod)
            cs = [fr.crop(q) for q, _ in dets]
            probs = self._classify(mod, [c for c, _ in cs], [s for _, s in cs])
            t[f"{mod}_classify"] = round(1000 * (time.time() - t0))
            edge_p = None
            if mod == "IR" and self.edge is not None and cs:
                t0 = time.time()
                edge_p = self._edge([c for c, _ in cs])
                t["IR_edge_model"] = round(1000 * (time.time() - t0))
            per[mod] = (dets, probs, edge_p, img.shape)

        for mod, (dets, probs, edge_p, shape) in per.items():
            other = per.get("IR" if mod == "EO" else "EO")
            seen = other is not None and bool((other[1][:, 0] >= self.thr["IR" if mod == "EO" else "EO"]["anom"]).any())
            n_anom = 0
            for j, ((q, conf), pr) in enumerate(zip(dets, probs)):
                item = {"id": f"{mod}-{j}", "modality": mod, "polygon": q, "label": "solar_panel",
                        "confidence": round(conf, 3), "p_anomaly": round(float(pr[0]), 4)}
                if pr[0] >= self.thr[mod]["anom"]:
                    n_anom += 1
                    p = np.asarray(pr[1:], float) + 1e-4
                    p[0] *= EVIDENCE if seen else 1 / EVIDENCE          # evidence from the other modality
                    p /= p.sum()
                    label = ANOMALY[mod]
                    cause = CAUSES[mod][int(p.argmax())]
                    item.update(label=label, cause=cause, cause_text=CAUSE_TEXT[cause],
                                cause_p=np.round(p, 3).tolist(), other_modality_anomaly=seen,
                                reason=choose_reason(self.table[label], p) if self.table else DEFAULT_REASON[label])
                if edge_p is not None:
                    item["edge_p_anomaly"] = round(float(edge_p[j]), 4)
                res["modules"].append(item)
            res["summary"][mod] = {"panels": len(dets), ANOMALY[mod]: n_anom, "image_size": [shape[1], shape[0]]}
            if edge_p is not None and len(edge_p):
                big = probs[:, 0] >= self.thr[mod]["anom"]
                small = edge_p >= self.edge[0].get("threshold", 0.5)
                res["edge_model"] = {"modules": int(len(edge_p)), "agree": int((big == small).sum()),
                                     "flagged_by_edge": int(small.sum()), "flagged_by_ensemble": int(big.sum()),
                                     "parameters": self.edge[0].get("params")}
        if not link_modules(res):                  # panel-level fit; fall back to the relative-position hint
            self._link(res)
        if self.mock:                              # cause of a hotspot from the same panel in the visible image
            cracked = {m["id"] for m in res["modules"] if m["label"] == "crack"}
            for m in res["modules"]:
                if m["label"] == "hotspot":
                    m["cause"] = "H_panel_crack" if m.get("linked_module") in cracked else "H_microcrack"
                    m["cause_text"] = CAUSE_TEXT[m["cause"]]
                    m["reason"] = ("同一片模組在可見光影像有裂紋，導電路徑受損而發熱。" if m["cause"] == "H_panel_crack"
                                   else DEFAULT_REASON["hotspot"])
                m.pop("cause_p", None)
        return res

    @staticmethod
    def _link(res):
        """Best-effort EO<->IR correspondence of anomalous modules by relative position in the array.
        The two cameras are not pixel-aligned, so this is a hint for the operator, not a measurement."""
        cent = {}
        for mod in ("EO", "IR"):
            ms = [m for m in res["modules"] if m["modality"] == mod]
            if not ms:
                return
            c = np.array([np.mean(m["polygon"], axis=0) for m in ms])
            lo, hi = c.min(0), c.max(0)
            cent[mod] = (ms, (c - lo) / np.maximum(hi - lo, 1e-6))
        for mod, other in (("IR", "EO"), ("EO", "IR")):
            ms, c = cent[mod]
            oms, oc = cent[other]
            for m, p in zip(ms, c):
                if m["label"] != "solar_panel":
                    m["linked_module"] = oms[int(((oc - p) ** 2).sum(1).argmin())]["id"]
