# Sol2Silicon

**From a drone photo of a broken solar panel to a routable hardware accelerator: defect inspection and an HLS agent in one system.**

從太陽能板影像到硬體加速器：可見光＋紅外線找出裂紋與熱斑、說明成因，再由 AI agent 把其中的分類器做成可繞線的電路。

**Author:** 林孟霆 &nbsp;|&nbsp; B.S. in Computer Science, NTHU · M.S. student, College of AI, NYCU · Parallel Computing Systems Lab (PCS Lab), Institute of Electronics, NYCU<br>
清大資工學士 · 交大 AI 學院碩士生 · 交大電子所平行運算系統實驗室

[Slides (PDF)](slides/Sol2Silicon_slides.pdf) · [Slides with the demo video (PPTX)](slides/Sol2Silicon_slides.pptx) · [Demo video, 74 s](docs/demo.mp4)

![From inspection to accelerator](docs/demo.gif)

<sub>The inspection part of the demo uses a synthetic image pair and simple image rules, because the real images cannot be redistributed. The accelerator part replays a real recorded run.</sub>

## Highlights

- **47% fewer false crack alarms** when visible and infrared images are used together (131 -> 69 on 31,402 panels from scenes the models never saw).
- **Root cause of a hotspot correct in 87% of cases** instead of 47% with infrared alone (444 hotspots).
- **534x faster accelerator,** designed by an AI agent: 256,091 -> 480 cycles, checked with real global routing.
- **First real routing passed in 5 of 5 sessions** on this classifier when the agent sees the congestion prediction, 1 of 5 when it does not.
- **AI CUP 2026 (team entry): 0.8426 on the private leaderboard, 65th place;** the official baseline is 0.6523.

## Two halves, one pipeline

```
visible (EO) + infrared (IR) pair
   |
   |  1. INSPECT
   |-> find every module           YOLO11 oriented boxes + outline refinement
   |-> classify each module        module crops, synthetic defects, scene-wise folds
   |-> combine the two cameras     EO cracks and IR hotspots support each other
   |-> explain                     root-cause category + sentence, HTML report
   |
   |  2. ACCELERATE
   '-> 8-bit IR module classifier (edgecls, 916 parameters)
         -> HLS C++, checked bit for bit against the integer reference
         -> agent writes pragmas -> Vitis HLS -> Yosys -> OpenROAD placement
         -> U-Net predicts routing congestion, hotspots traced back to C lines
         -> the submitted design must pass real global routing
```

The web page talks to the agent through MCP, so the "hardware accelerator" tab shows how each design was found.

![Inspection page](docs/inspection_page.jpg)
<sub>Inspection page with the synthetic pair.</sub>

## Accelerator results (`edgecls`)

| Design | Latency (cycles) | Cells |
|---|---:|---:|
| No pragma | 256,091 | 22,193 |
| Best of 36 hand-written configurations | 11,609 | 46,794 |
| Agent, median of 5 sessions | 786 | varies |
| Agent, best session | **480** | 274,475 |

All five submitted designs passed real global routing. The goal was latency only, so the fastest design is also large.

**Limit:** `edgecls` shows the hardware flow. At 916 parameters it is too small to find hotspots reliably (average precision about 0.05), so real inspection uses the large models.

## Try it

No model, dataset or API key is needed for the demo.

```bash
pip install -r requirements.txt
python demo/make_synthetic_pair.py

# terminal 1: the HLS agent page, replaying recorded sessions
python physhls/agent/web/server.py                                   # http://127.0.0.1:5050
# terminal 2: the inspection page
python system/server.py --mock --demo demo/images                    # http://127.0.0.1:5000
```

Upload the two files from `demo/images/`, then open the hardware tab.

The **cross-modal comparison** tab lines up the two images and shows, for one panel, what the visible image says alone,
what the infrared image says alone, and what both say together: heat on a panel with a visible crack is explained by the
crack, heat without one points to a hidden fault. It uses the synthetic pair until you add labelled data and
`system/align_scores.json` (format in `system/align.py`).

![Cross-modal comparison](docs/cross_modal_page.jpg)
<sub>Synthetic image pair with its drawn labels. It is not a model result.</sub>

Downloads:

- **Download inspection result (JSON)** on the inspection tab: every module's polygon, class, cause text and matching
  panel in the other image (`linked_module`) for the frame on screen (the format of `POST /inspect`).
- **Download accelerator design package (.zip)** on the hardware tab: C source, the HLS directives the agent chose,
  scripts that rebuild the RTL and the layout, reports, congestion maps and the agent's decisions
  (`GET /accel/package/<session>`; MCP tool `accelerator_package`).

For real inspection, set `SOLAR_ROOT`, add your own EO/IR data in the layout described in `code/common.py`, train with the scripts in `code/`, and start the server without `--mock`.

## Layout

| Path | Content |
|---|---|
| `code/` | Detection, classification, EO/IR evidence, root-cause text, evaluation |
| `system/` | REST API, web page, report, MCP client |
| `hw/` | Quantised classifier -> HLS C++, MCP server |
| `physhls/`, `routevision/` | The HLS agent, EDA flow and congestion predictor |
| `demo/` | Synthetic image pair generator |
| `slides/`, `docs/` | Slides (Chinese) and the demo video |

## Who did what

I built the hardware half (quantisation, HLS generator, agent, congestion predictor), both web pages and the integration, and the detection code in `code/`. The AI CUP score is a **team** result: teammates wrote other detection and review pipelines that were merged into the final entry. The contribution table is in the appendix of the [slides](slides/Sol2Silicon_slides.pdf) (slide 13).

## What is not here

- **Competition data and submissions.** The detection part was developed for the AI CUP 2026 solar-panel task. Its images, labels and submission files are not redistributed.
- **Teammates' code.** The team's final entry also merged pipelines written by teammates. This repository has only my own pipeline, so it does not reproduce the team's final score.
- Trained weights, raw EDA output and full agent transcripts.

## Credits

[Ultralytics YOLO11](https://github.com/ultralytics/ultralytics) (AGPL-3.0), [timm](https://github.com/huggingface/pytorch-image-models), [InfraredSolarModules](https://github.com/RaptorMaps/InfraredSolarModules), [CircuitNet](https://github.com/circuitnet/CircuitNet), [OpenROAD](https://github.com/The-OpenROAD-Project/OpenROAD), [Yosys](https://github.com/YosysHQ/yosys), Nangate45 Open Cell Library, AMD Vitis HLS, [Model Context Protocol](https://modelcontextprotocol.io), Claude Code. Claude assisted with the code.
