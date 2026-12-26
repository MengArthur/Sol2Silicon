"""Inspection report: a list of per-frame results -> one HTML page (also usable from the command line).

  python system/report.py --limit 40 --out ~/solar/report.html      # inspect test frames and write the report
"""
import argparse
import html
import json
import sys
from collections import Counter
from pathlib import Path

LABEL_ZH = {"crack": "裂紋", "hotspot": "熱斑", "solar_panel": "正常"}


def render(results):
    panels, anomalies, causes = Counter(), [], Counter()
    for r in results:
        for mod, s in r.get("summary", {}).items():
            panels[mod] += s.get("panels", 0)
        for m in r.get("modules", []):
            if m["label"] != "solar_panel":
                anomalies.append((r["frame"], m))
                causes[m.get("cause_text", "未分類")] += 1
    n_crack = sum(m["label"] == "crack" for _, m in anomalies)
    n_hot = sum(m["label"] == "hotspot" for _, m in anomalies)
    rows = "".join(
        f"<tr><td>{html.escape(str(f))}</td><td>{html.escape(m['id'])}</td><td><span class='tag {m['label']}'>{LABEL_ZH[m['label']]}</span></td>"
        f"<td>{m.get('p_anomaly', '')}</td><td>{html.escape(m.get('cause_text', ''))}</td>"
        f"<td>{html.escape(m.get('reason', ''))}</td><td>{html.escape(str(m.get('linked_module', '')))}</td></tr>"
        for f, m in anomalies)
    cause_rows = "".join(f"<tr><td>{html.escape(k)}</td><td>{v}</td></tr>" for k, v in causes.most_common())
    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>太陽能板巡檢報告</title>
<style>
body{{font-family:"Noto Sans TC","Microsoft JhengHei",sans-serif;margin:0;color:#14211d;background:#eef1ef}}
header{{background:#14211d;color:#eef5f2;padding:16px 32px}} h1{{font-size:21px;margin:0}} main{{padding:8px 32px 40px;max-width:1300px;margin:auto}}
h2{{font-size:16px;margin:28px 0 10px;color:#0b7a68}} .cards{{display:flex;gap:14px;flex-wrap:wrap;margin-top:24px}}
.card{{background:#fff;border-radius:12px;padding:14px 20px;min-width:140px;color:#46574f}} .card b{{display:block;font-size:28px;color:#0b7a68}}
table{{border-collapse:collapse;width:100%;font-size:14px;background:#fff}} th,td{{border-bottom:1px solid #dde3df;padding:9px 12px;text-align:left;vertical-align:top}}
th{{background:#e2f1ed}} .tag{{padding:2px 10px;border-radius:6px;color:#fff}} .crack{{background:#d6336c}} .hotspot{{background:#1098c7}}
</style></head><body>
<header><h1>太陽能板巡檢報告</h1></header><main>
<div class="cards">
<div class="card"><b>{len(results)}</b>已檢查影格</div>
<div class="card"><b>{panels['EO']}</b>可見光模組數</div>
<div class="card"><b>{panels['IR']}</b>紅外線模組數</div>
<div class="card"><b>{n_crack}</b>裂紋</div>
<div class="card"><b>{n_hot}</b>熱斑</div>
</div>
<h2>成因統計</h2><table><tr><th>成因</th><th>數量</th></tr>{cause_rows or '<tr><td colspan=2>沒有異常</td></tr>'}</table>
<h2>異常清單</h2><table><tr><th>影格</th><th>模組</th><th>類別</th><th>異常機率</th><th>成因</th><th>根因說明</th><th>對應模組</th></tr>
{rows or '<tr><td colspan=7>沒有異常</td></tr>'}</table></main>
</body></html>"""


def render_final(anoms, ov):
    """Inspection report of the whole final submission (fixed content): summary, causes, and every anomaly as a
    picture of that module (served by /crop/...), cracks first. Clicking a picture opens that frame on the main page."""
    from collections import defaultdict
    by_label = defaultdict(list)
    for a in anoms:
        by_label[a[3]].append(a)
    causes = Counter(a[4] or "未分類" for a in anoms)
    def tiles(items):
        return "".join(
            f"<a class='t' href='/?frame={f}&mod={m}&i={j}' target='_blank'><img loading='lazy' src='/crop/{m}/{f}/{j}.jpg' alt=''>"
            f"<span class='f'>{f} · {m}</span><span class='c'>{html.escape(c)}</span></a>" for f, m, j, _, c, _r in items)
    n_frames = ov.get("frames", 0)
    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>太陽能板巡檢報告</title>
<style>
body{{margin:0;background:#eef1ef;color:#14211d;font:16px/1.6 "Microsoft JhengHei UI","Microsoft JhengHei","Noto Sans TC",sans-serif}}
header{{background:#14211d;color:#eef5f2;padding:18px 32px}} header h1{{margin:0;font-size:22px}}
main{{max-width:1560px;margin:0 auto;padding:24px 32px}}
.cards{{display:flex;gap:16px;flex-wrap:wrap}} .card{{background:#fff;border:1px solid #dfe5e2;border-radius:14px;padding:16px 22px;min-width:170px}}
.card b{{display:block;font-size:32px;line-height:1.2}} .card span{{color:#6b7a74;font-size:15px;font-weight:600}}
h2{{font-size:20px;margin:30px 0 12px}} h2 small{{color:#6b7a74;font-weight:400;font-size:15px;margin-left:8px}}
table{{border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;min-width:420px}}
td,th{{padding:9px 16px;border-bottom:1px solid #dfe5e2;text-align:left}} th{{background:#f6f8f7;color:#6b7a74;font-size:14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px}}
.t{{background:#fff;border:1px solid #dfe5e2;border-radius:12px;padding:8px;text-decoration:none;color:#14211d;display:flex;flex-direction:column;gap:2px}}
.t:hover{{border-color:#0b7a68;box-shadow:0 4px 14px rgba(20,33,29,.12)}}
.t img{{width:100%;height:130px;object-fit:contain;background:#0d1412;border-radius:8px}}
.t .f{{font-weight:700;font-size:14px}} .t .c{{color:#6b7a74;font-size:13px}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px}}
</style></head><body>
<header><h1>太陽能板巡檢報告</h1></header>
<main>
<div class="cards">
<div class="card"><b>{n_frames}</b><span>巡檢影格</span></div>
<div class="card"><b>{len(ov.get("frames_with_anomaly", []))}</b><span>有異常的影格</span></div>
<div class="card"><b>{len(by_label["crack"])}</b><span>裂紋模組</span></div>
<div class="card"><b>{len(by_label["hotspot"])}</b><span>熱斑模組</span></div>
</div>
<h2>成因統計</h2>
<table><tr><th>成因</th><th>模組數</th></tr>{"".join(f"<tr><td>{html.escape(k)}</td><td>{v}</td></tr>" for k, v in causes.most_common())}</table>
<h2><span class="dot" style="background:#ff2e88"></span>裂紋<small>{len(by_label["crack"])} 片，點圖片開啟該影格</small></h2>
<div class="grid">{tiles(by_label["crack"])}</div>
<h2><span class="dot" style="background:#00c8f0"></span>熱斑<small>{len(by_label["hotspot"])} 片，點圖片開啟該影格</small></h2>
<div class="grid">{tiles(by_label["hotspot"])}</div>
</main></body></html>"""


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
    import cv2
    from common import ROOT, TEST_ROOT
    from pipeline import Inspector
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", default=str(TEST_ROOT))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--out", default=str(ROOT / "report.html"))
    ap.add_argument("--mock", action="store_true")
    args = ap.parse_args()
    insp = Inspector(mock=args.mock)
    results = []
    for p in sorted((Path(args.demo) / "EO" / "image").glob("*.jpg"))[:args.limit]:
        ir = Path(args.demo) / "IR" / "image" / p.name
        results.append(insp.inspect(cv2.imread(str(p)), cv2.imread(str(ir)) if ir.exists() else None, p.stem))
        print(p.stem, results[-1]["summary"], flush=True)
    out = Path(args.out).expanduser()
    out.write_text(render(results), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    print("wrote", out, "and", out.with_suffix(".json"))


if __name__ == "__main__":
    main()
