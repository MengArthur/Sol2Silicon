"""Web server of the inspection system (REST API + demo page).

  python system/server.py                 # real models (run on the GPU server after training)
  python system/server.py --mock          # no models: simple image heuristics, to try the page anywhere
Endpoints:
  POST /inspect            multipart form: eo=<image>, ir=<image>, frame=<name>   -> result JSON
  GET  /examples           frames available in the demo folder (test set)
  POST /inspect_example    {"name": "synthetic_001"}                                    -> result JSON
  GET  /image/<mod>/<name> image of an example frame
  GET  /report             HTML inspection report of everything inspected in this session
  GET  /results            raw JSON of the session
  GET  /align/frame/<name> same panel in EO and IR (fitted live) + one image vs both images on that frame
  GET  /accel/space        accelerator design space              (through the MCP server)
  POST /accel/optimize     {"target_latency_us", "max_iterations", "strategy", "dry_run"}   (through MCP)
  GET  /accel/sessions     earlier optimisation sessions                                    (through MCP)
  GET  /competition/overview   final AI CUP submission: score card, object / cause counts
  POST /competition/frame      {"name": "synthetic_001"} -> that frame from the final submission (Inspector format)
  POST /accel/run          {"kernel": "edgecls", "mode": "cached"|"live"}  -> hardware accelerator from the RouteVision
                           HLS Agent, through the MCP tool accelerate_kernel (hw/mcp_server.py -> RV_AGENT_URL)
  GET  /accel/status/<id>  progress / result of that run (MCP tool accelerator_status)
  GET  /accel/package/<id> design package (zip) of that run: C source, directives, scripts to rebuild RTL / layout,
                           reports, congestion maps, agent decisions (from the RouteVision HLS Agent service)
  GET  /rv/meta, POST /rv/run, GET /rv/sessions, GET /rv/live   (old) proxy to the RouteVision HLS agent service
"""
import argparse
import json
import os
import sys
import threading
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, Response, jsonify, request, send_file, send_from_directory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "code"))
from common import TEST_ROOT                    # noqa: E402
import align                                    # noqa: E402
import competition                              # noqa: E402
import mcp_client                               # noqa: E402
from pipeline import Inspector                  # noqa: E402
from report import render, render_final                 # noqa: E402

app = Flask(__name__, static_folder=str(HERE / "static"), static_url_path="/static")


@app.after_request
def small_writes(resp):
    """Send the body in 8 KB pieces. On the user's Windows PC a single local send above ~40 KB stalls ~19 s in 10-30 %
    of the requests (measured 2026-12-11); 8 KB pieces never did."""
    if not resp.direct_passthrough and resp.is_sequence:
        data = resp.get_data()
        if len(data) > 8192:
            resp.response = [data[i:i + 8192] for i in range(0, len(data), 8192)]
            resp.headers["Content-Length"] = str(len(data))
    return resp
STATE = {"inspector": None, "results": {}, "demo": TEST_ROOT, "lock": threading.Lock()}


def decode(file):
    if file is None:
        return None
    return cv2.imdecode(np.frombuffer(file.read(), np.uint8), cv2.IMREAD_COLOR)


def run(eo, ir, frame):
    with STATE["lock"]:                         # one frame at a time on the GPU
        res = STATE["inspector"].inspect(eo, ir, frame)
    STATE["results"][frame] = res
    return res


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/inspect")
def inspect():
    eo, ir = decode(request.files.get("eo")), decode(request.files.get("ir"))
    if eo is None and ir is None:
        return jsonify(error="send at least one image as form field 'eo' or 'ir'"), 400
    return jsonify(run(eo, ir, request.form.get("frame") or "upload"))


@app.get("/examples")
def examples():
    d = STATE["demo"] / "EO" / "image"
    names = sorted(p.stem for p in d.glob("*.jpg")) if d.exists() else []
    return jsonify(names=names)


@app.get("/info")
def info():
    """mock = no models loaded on this machine (the live mode cannot really inspect here)."""
    return jsonify(mock=bool(getattr(STATE["inspector"], "mock", True)), final=competition.available())


CROPS = {}


@app.get("/crop/<mod>/<name>/<int:idx>.jpg")
def crop(mod, name, idx):
    """One module of the final submission, cut out of its test image with its outline drawn (for the report)."""
    key = (mod, Path(name).stem, idx)
    if key not in CROPS:
        objs = competition.submission().get(f"test/{mod}/image/{key[1]}.jpg") if mod in ("EO", "IR") else None
        img = cv2.imread(str(STATE["demo"] / mod / "image" / f"{key[1]}.jpg")) if objs else None
        if img is None or idx >= len(objs):
            return jsonify(error="not found"), 404
        o = objs[idx]
        pts = np.array(o["points"], np.float32)
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        m = max(x1 - x0, y1 - y0) * 0.35 + 8
        X0, Y0 = int(max(0, x0 - m)), int(max(0, y0 - m))
        X1, Y1 = int(min(img.shape[1], x1 + m)), int(min(img.shape[0], y1 + m))
        color = (136, 46, 255) if o["label"] == "crack" else (240, 200, 0)
        lw = max(2, int(round((X1 - X0) / 90)))
        cv2.polylines(img, [pts.astype(np.int32).reshape(-1, 1, 2)], True, (0, 0, 0), lw + 3, cv2.LINE_AA)
        cv2.polylines(img, [pts.astype(np.int32).reshape(-1, 1, 2)], True, color, lw, cv2.LINE_AA)
        c = img[Y0:Y1, X0:X1]
        s = 260 / max(c.shape[:2])
        if s < 1:
            c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        CROPS[key] = cv2.imencode(".jpg", c, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
    from flask import Response
    return Response(CROPS[key], mimetype="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.get("/image/<mod>/<name>")
def image(mod, name):
    p = STATE["demo"] / mod / "image" / (Path(name).stem + ".jpg")
    if mod not in ("EO", "IR") or not p.exists():
        return jsonify(error="not found"), 404
    return send_file(str(p), mimetype="image/jpeg")


@app.post("/inspect_example")
def inspect_example():
    name = Path((request.get_json(silent=True) or {}).get("name", "")).stem
    imgs = [cv2.imread(str(STATE["demo"] / m / "image" / f"{name}.jpg"), cv2.IMREAD_COLOR) for m in ("EO", "IR")]
    if imgs[0] is None and imgs[1] is None:
        return jsonify(error=f"no example named {name}"), 404
    return jsonify(run(imgs[0], imgs[1], name))


@app.get("/competition/overview")
def competition_overview():
    if not competition.available():
        return jsonify(error="no competition submission in this copy"), 404
    return jsonify(competition.overview())


@app.post("/competition/frame")
def competition_frame():
    name = Path((request.get_json(silent=True) or {}).get("name", "")).stem
    if not competition.available():
        return jsonify(error="no competition submission in this copy"), 404
    res = competition.frame(name)
    if not res["modules"]:
        return jsonify(error=f"{name} is not in the final submission"), 404
    STATE["results"][f"{name} (competition)"] = res
    return jsonify(res)


@app.get("/align/examples")
def align_examples():
    """Frames of the "one image vs both images" comparison (labelled frames; model scores if available)."""
    return jsonify(names=align.names())


@app.get("/align/frame/<name>")
def align_frame(name):
    if name not in align.names():
        return jsonify(error=f"no comparison example named {name}"), 404
    return jsonify(align.example(name))


@app.get("/align/image/<mod>/<name>")
def align_image(mod, name):
    p = align.image_path(mod, name) if mod in ("EO", "IR") else None
    if p is None or not p.exists():
        return jsonify(error="not found"), 404
    return send_file(str(p), mimetype="image/jpeg")


# ---- RouteVision HLS agent runs as its own web service; the inspection system
#      asks it to optimise this system's accelerator kernel (edgecls) and shows the session it started.
RV_URL = os.environ.get("RV_AGENT_URL", "http://127.0.0.1:5050")


def rv(path, body=None):
    import urllib.request
    req = urllib.request.Request(RV_URL + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    err = None
    for _ in range(3):                           # Flask's dev server on Windows sometimes resets a connection
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8")), 200
        except Exception as e:                   # the agent service is a separate program; say so clearly
            err = e
            if body is not None:
                break                            # never start a second agent run by retrying a POST
    return {"error": f"RouteVision Agent 服務沒有回應（{RV_URL}）：{err}"}, 502


@app.get("/rv/meta")
def rv_meta():
    d, code = rv("/api/meta")
    if code == 200:
        d["url"] = RV_URL
    return jsonify(d), code


@app.post("/rv/run")
def rv_run():
    d, code = rv("/api/run", request.get_json(silent=True) or {})
    if code == 200:
        d["url"] = f"{RV_URL}/?s={d.get('session')}"
    return jsonify(d), code


@app.get("/rv/live")
def rv_live():
    """Real closed-loop sessions (agent wrote its own directives, real flow on the EDA server)."""
    d, code = rv("/api/live/sessions")
    if code == 200:
        d = {"sessions": d, "url": RV_URL}
    return jsonify(d), code


@app.get("/rv/sessions")
def rv_sessions():
    d, code = rv("/api/sessions")
    return jsonify(d), code


@app.get("/results")
def results():
    return jsonify(STATE["results"])


@app.get("/report")
def report():
    if not competition.available():
        return render(list(STATE["results"].values()))          # everything inspected since the server started
    return render_final(competition.anomalies(), competition.overview())


@app.post("/accel/run")
def accel_run():
    b = request.get_json(silent=True) or {}
    r = mcp_client.call_tool("accelerate_kernel", {"kernel": b.get("kernel", "edgecls"), "mode": b.get("mode", "cached")})
    return jsonify(r), (502 if isinstance(r, dict) and r.get("error") else 200)


@app.get("/accel/status/<sid>")
def accel_status(sid):
    r = mcp_client.call_tool("accelerator_status", {"session": Path(sid).name})
    return jsonify(r), (502 if isinstance(r, dict) and r.get("error") else 200)


@app.get("/accel/package/<sid>")
def accel_package(sid):
    """Download the accelerator design package of a finished run (built by the RouteVision HLS Agent service)."""
    import urllib.error
    import urllib.request
    sid = Path(sid).name
    try:
        with urllib.request.urlopen(f"{RV_URL}/api/p/design/{sid}.zip", timeout=120) as r:
            data, cd = r.read(), r.headers.get("Content-Disposition")
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", errors="ignore")
        try:
            msg = json.loads(msg).get("error", msg)
        except ValueError:
            pass
        return jsonify(error=f"RouteVision Agent 服務：{msg}"), e.code
    except Exception as e:
        return jsonify(error=f"RouteVision Agent 服務沒有回應（{RV_URL}）：{e}"), 502
    return Response(data, mimetype="application/zip",
                    headers={"Content-Disposition": cd or f'attachment; filename="edgecls_{sid}_design.zip"'})


@app.get("/accel/space")
def accel_space():
    return jsonify(mcp_client.call_tool("describe_design_space"))


@app.post("/accel/optimize")
def accel_optimize():
    b = request.get_json(silent=True) or {}
    args = {"target_latency_us": float(b.get("target_latency_us", 2000)), "max_iterations": int(b.get("max_iterations", 6)),
            "strategy": b.get("strategy", "rule"), "dry_run": bool(b.get("dry_run", False))}
    return jsonify(mcp_client.call_tool("optimize_accelerator", args))


@app.get("/accel/sessions")
def accel_sessions():
    return jsonify(mcp_client.call_tool("list_sessions"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--demo", default=None, help="folder with EO/image and IR/image (default: the test set)")
    args = ap.parse_args()
    import socket
    with socket.socket() as c:                     # Windows lets two servers share a port and the OLD one keeps answering
        c.settimeout(1)
        if c.connect_ex(("127.0.0.1", args.port)) == 0:
            raise SystemExit(f"埠 {args.port} 已經有另一個伺服器在跑（可能是舊版）：請先關掉它")
    if args.demo:
        STATE["demo"] = Path(args.demo)
    STATE["inspector"] = Inspector(mock=args.mock)
    print(f"inspection system on http://{args.host}:{args.port}  (mock={args.mock}, demo folder {STATE['demo']})")
    app.run(host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
