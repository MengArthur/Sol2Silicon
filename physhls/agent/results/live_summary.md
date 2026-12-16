# 真實閉迴圈（Agent 自己寫 pragma，每次 evaluate 真的跑 HLS → 合成 → 擺放）

共 216 個 session，新跑了 1182 個不同設計（同一設計被兩個 session 用到只算一次）。「36 組最佳」= 原本事先跑好的 36 組設定裡，真實可繞線且延遲最低的那組。

| 方法 | kernel | 資訊 | 交出延遲 | 36 組最佳 | 比 36 組最佳 | 可繞 | 評估 | 新跑設計 | 真實繞線 | 流程時間 | 輸入 token |
|---|---|---|---:|---:|---:|:-:|---:|---:|---:|---:|---:|
| haiku/medium | GEMM | hls | 264 | 264 | +0% | ✓ | 8 | 8 | 3 | 61.7 分 | 181k |
| haiku/medium | GEMM | rv_trace | 264 | 264 | +0% | ✓ | 5 | 5 | 1 | 18.7 分 | 113k |
| haiku/medium | Histogram | hls | 588 | 358 | +64% | ✓ | 5 | 5 | 4 | 4.7 分 | 93k |
| haiku/medium | Histogram | rv_trace | 332 | 358 | -7% | ✓ | 7 | 7 | 3 | 2.8 分 | 181k |
| haiku/medium | FFT | hls | 909 | 1807 | -50% | ✓ | 8 | 8 | 4 | 10.4 分 | 244k |
| haiku/medium | FFT | rv_trace | 909 | 1807 | -50% | ✓ | 10 | 10 | 2 | 7.8 分 | 212k |
| haiku/medium | Stencil | hls | 1958 | 2583 | -24% | ✓ | 3 | 3 | 1 | 16.0 分 | 63k |
| haiku/medium | Stencil | rv_trace | 1958 | 2583 | -24% | ✓ | 4 | 4 | 1 | 14.2 分 | 66k |
| haiku/medium | FIR | hls | 265 | 265 | +0% | ✓ | 1 | 1 | 1 | 2.0 分 | 36k |
| haiku/medium | FIR | rv_trace | 265 | 265 | +0% | ✓ | 2 | 2 | 1 | 4.0 分 | 52k |
| haiku/medium | CNN 加速器 | hls | 792 | 11609 | -93% | ✓ | 5 | 5 | 2 | 21.1 分 | 142k |
| haiku/medium | CNN 加速器 | rv_trace | 926 | 11609 | -92% | ✓ | 6 | 6 | 4 | 24.0 分 | 251k |
| haiku/medium/explore | GEMM | hls | 264 | 264 | +0% | ✓ | 7 | 7 | 1 | 5.8 分 | 125k |
| haiku/medium/explore | GEMM | rv_trace | 32 | 264 | -88% | ✓ | 3 | 3 | 1 | 12.2 分 | 74k |
| haiku/medium/explore | Histogram | hls | 332 | 358 | -7% | ✓ | 11 | 11 | 7 | 10.0 分 | 348k |
| haiku/medium/explore | Histogram | rv_trace | 332 | 358 | -7% | ✓ | 10 | 10 | 4 | 3.7 分 | 190k |
| haiku/medium/explore | FFT | hls | 910 | 1807 | -50% | ✓ | 12 | 12 | 3 | 44.0 分 | 250k |
| haiku/medium/explore | FFT | rv_trace | 909 | 1807 | -50% | ✓ | 8 | 8 | 2 | 7.3 分 | 228k |
| haiku/medium/explore | Stencil | hls | 461 | 2583 | -82% | ✓ | 12 | 12 | 7 | 109.1 分 | 452k |
| haiku/medium/explore | Stencil | rv_trace | 995 | 2583 | -61% | ✓ | 10 | 10 | 6 | 87.5 分 | 447k |
| haiku/medium/explore | FIR | hls | 73 | 265 | -72% | ✓ | 11 | 11 | 7 | 41.1 分 | 239k |
| haiku/medium/explore | FIR | rv_trace | 73 | 265 | -72% | ✓ | 9 | 9 | 6 | 29.1 分 | 274k |
| haiku/medium/explore | CNN 加速器 | hls | None | 11609 | - | 未交卷 | 5 | 5 | 0 | 135.1 分 | -k |
| haiku/medium/explore | CNN 加速器 | rv_trace | 490 | 11609 | -96% | ✓ | 9 | 9 | 7 | 77.3 分 | 478k |
| haiku/medium/grpA | GEMM | hls | 32 | 264 | -88% | ✓ | 9 | 9 | 3 | 31.1 分 | 178k |
| haiku/medium/grpA | GEMM | hls | 32 | 264 | -88% | ✓ | 7 | 7 | 2 | 7.1 分 | 139k |
| haiku/medium/grpA | GEMM | hls | 264 | 264 | +0% | ✓ | 11 | 10 | 5 | 82.7 分 | 388k |
| haiku/medium/grpA | GEMM | hls | 32 | 264 | -88% | ✓ | 6 | 6 | 3 | 17.6 分 | 146k |
| haiku/medium/grpA | GEMM | hls | 32 | 264 | -88% | ✓ | 4 | 4 | 3 | 0.0 分 | 107k |
| haiku/medium/grpA | Histogram | hls | 332 | 358 | -7% | ✗ | 12 | 12 | 6 | 19.2 分 | 253k |
| haiku/medium/grpA | Histogram | hls | 332 | 358 | -7% | ✓ | 10 | 10 | 8 | 26.7 分 | 384k |
| haiku/medium/grpA | FFT | hls | 909 | 1807 | -50% | ✓ | 12 | 12 | 7 | 14.4 分 | 316k |
| haiku/medium/grpA | FFT | hls | 909 | 1807 | -50% | ✓ | 12 | 12 | 6 | 26.7 分 | 264k |
| haiku/medium/grpA | Stencil | hls | 740 | 2583 | -71% | ✓ | 11 | 11 | 4 | 98.6 分 | 314k |
| haiku/medium/grpA | Stencil | hls | 589 | 2583 | -77% | ✓ | 9 | 9 | 3 | 81.0 分 | 230k |
| haiku/medium/grpA | Stencil | hls | 1437 | 2583 | -44% | ✓ | 12 | 12 | 5 | 104.7 分 | 269k |
| haiku/medium/grpA | Stencil | hls | 1958 | 2583 | -24% | ✓ | 8 | 8 | 6 | 96.2 分 | 157k |
| haiku/medium/grpA | Stencil | hls | 445 | 2583 | -83% | ✓ | 11 | 11 | 4 | 89.9 分 | 293k |
| haiku/medium/grpA | FIR | hls | 73 | 265 | -72% | ✓ | 9 | 8 | 7 | 65.7 分 | 269k |
| haiku/medium/grpA | FIR | hls | 73 | 265 | -72% | ✓ | 10 | 10 | 6 | 49.4 分 | 273k |
| haiku/medium/grpA | FIR | hls | 73 | 265 | -72% | ✓ | 10 | 10 | 5 | 67.3 分 | 262k |
| haiku/medium/grpA | FIR | hls | 73 | 265 | -72% | ✓ | 8 | 8 | 5 | 20.0 分 | 211k |
| haiku/medium/grpA | FIR | hls | 73 | 265 | -72% | ✓ | 9 | 9 | 5 | 64.2 分 | 281k |
| haiku/medium/grpA | CNN 加速器 | hls | 785 | 11609 | -93% | ✓ | 6 | 6 | 1 | 123.1 分 | 268k |
| haiku/medium/grpA | CNN 加速器 | hls | 7826 | 11609 | -33% | ✓ | 9 | 9 | 5 | 108.4 分 | 393k |
| haiku/medium/grpA | CNN 加速器 | hls | 424 | 11609 | -96% | ✓ | 11 | 11 | 3 | 77.4 分 | 357k |
| haiku/medium/grpA | CNN 加速器 | hls | 605 | 11609 | -95% | ✓ | 9 | 9 | 3 | 61.1 分 | 310k |
| haiku/medium/grpA | CNN 加速器 | hls | 256091 | 11609 | +2106% | ✓ | 9 | 9 | 3 | 118.9 分 | 378k |
| haiku/medium/grpB | GEMM | rv_trace | 264 | 264 | +0% | ✓ | 6 | 6 | 3 | 43.7 分 | 204k |
| haiku/medium/grpB | GEMM | rv_trace | 264 | 264 | +0% | ✓ | 8 | 8 | 2 | 10.8 分 | 267k |
| haiku/medium/grpB | GEMM | rv_trace | 72 | 264 | -73% | ✓ | 12 | 12 | 3 | 25.6 分 | 468k |
| haiku/medium/grpB | GEMM | rv_trace | 72 | 264 | -73% | ✓ | 11 | 11 | 3 | 9.0 分 | 366k |
| haiku/medium/grpB | GEMM | rv_trace | 72 | 264 | -73% | ✓ | 12 | 12 | 6 | 39.5 分 | 670k |
| haiku/medium/grpB | Histogram | rv_trace | 588 | 358 | +64% | ✓ | 11 | 11 | 6 | 7.0 分 | 447k |
| haiku/medium/grpB | Histogram | rv_trace | 316 | 358 | -12% | ✓ | 12 | 12 | 7 | 10.4 分 | 313k |
| haiku/medium/grpB | FFT | rv_trace | 877 | 1807 | -51% | ✓ | 11 | 11 | 2 | 36.9 分 | 412k |
| haiku/medium/grpB | FFT | rv_trace | 910 | 1807 | -50% | ✓ | 8 | 8 | 1 | 16.4 分 | 256k |
| haiku/medium/grpB | Stencil | rv_trace | 461 | 2583 | -82% | ✓ | 11 | 11 | 4 | 92.4 分 | 565k |
| haiku/medium/grpB | Stencil | rv_trace | 740 | 2583 | -71% | ✓ | 11 | 11 | 3 | 76.2 分 | 278k |
| haiku/medium/grpB | Stencil | rv_trace | 1189 | 2583 | -54% | ✓ | 8 | 8 | 3 | 83.0 分 | 284k |
| haiku/medium/grpB | Stencil | rv_trace | 611 | 2583 | -76% | ✓ | 11 | 11 | 6 | 57.1 分 | 482k |
| haiku/medium/grpB | Stencil | rv_trace | 995 | 2583 | -61% | ✓ | 7 | 7 | 4 | 73.0 分 | 258k |
| haiku/medium/grpB | FIR | rv_trace | 73 | 265 | -72% | ✓ | 8 | 8 | 6 | 45.7 分 | 307k |
| haiku/medium/grpB | FIR | rv_trace | 73 | 265 | -72% | ✓ | 9 | 9 | 5 | 62.6 分 | 299k |
| haiku/medium/grpB | FIR | rv_trace | 73 | 265 | -72% | ✓ | 10 | 10 | 6 | 15.2 分 | 349k |
| haiku/medium/grpB | FIR | rv_trace | 73 | 265 | -72% | ✓ | 9 | 9 | 6 | 55.7 分 | 386k |
| haiku/medium/grpB | FIR | rv_trace | 73 | 265 | -72% | ✓ | 9 | 9 | 5 | 5.5 分 | 278k |
| haiku/medium/grpB | CNN 加速器 | rv_trace | 782 | 11609 | -93% | ✓ | 9 | 9 | 1 | 50.3 分 | 293k |
| haiku/medium/grpB | CNN 加速器 | rv_trace | 2375 | 11609 | -80% | ✓ | 10 | 10 | 2 | 69.1 分 | 203k |
| haiku/medium/grpB | CNN 加速器 | rv_trace | 913 | 11609 | -92% | ✓ | 9 | 9 | 5 | 87.2 分 | 440k |
| haiku/medium/grpB | CNN 加速器 | rv_trace | 786 | 11609 | -93% | ✓ | 10 | 10 | 4 | 68.2 分 | 375k |
| haiku/medium/grpB | CNN 加速器 | rv_trace | 480 | 11609 | -96% | ✓ | 12 | 12 | 6 | 106.3 分 | 415k |
| haiku/medium/grpC | GEMM | hls | 72 | 264 | -73% | ✓ | 10 | 8 | 6 | 8.3 分 | 217k |
| haiku/medium/grpC | GEMM | hls | 264 | 264 | +0% | ✓ | 9 | 7 | 3 | 18.3 分 | 164k |
| haiku/medium/grpC | GEMM | hls | 264 | 264 | +0% | ✓ | 7 | 5 | 2 | 19.9 分 | 138k |
| haiku/medium/grpC | GEMM | hls | 72 | 264 | -73% | ✓ | 8 | 6 | 4 | 3.4 分 | 174k |
| haiku/medium/grpC | GEMM | hls | 72 | 264 | -73% | ✓ | 12 | 10 | 6 | 17.6 分 | 260k |
| haiku/medium/grpC | Histogram | hls | 332 | 358 | -7% | ✓ | 8 | 6 | 5 | 6.6 分 | 193k |
| haiku/medium/grpC | Histogram | hls | 332 | 358 | -7% | ✓ | 9 | 7 | 5 | 2.4 分 | 197k |
| haiku/medium/grpC | FFT | hls | 909 | 1807 | -50% | ✓ | 9 | 7 | 4 | 34.1 分 | 231k |
| haiku/medium/grpC | FFT | hls | 909 | 1807 | -50% | ✓ | 9 | 7 | 6 | 75.1 分 | 290k |
| haiku/medium/grpC | Stencil | hls | 1958 | 2583 | -24% | ✓ | 6 | 4 | 2 | 50.7 分 | 134k |
| haiku/medium/grpC | Stencil | hls | 1448 | 2583 | -44% | ✓ | 6 | 4 | 3 | 55.5 分 | 140k |
| haiku/medium/grpC | Stencil | hls | 1510 | 2583 | -42% | ✓ | 9 | 7 | 1 | 40.7 分 | 180k |
| haiku/medium/grpC | Stencil | hls | 998 | 2583 | -61% | ✓ | 8 | 6 | 3 | 62.9 分 | 163k |
| haiku/medium/grpC | Stencil | hls | 995 | 2583 | -61% | ✓ | 7 | 6 | 1 | 28.8 分 | 134k |
| haiku/medium/grpC | FIR | hls | 73 | 265 | -72% | ✓ | 9 | 8 | 7 | 63.0 分 | 252k |
| haiku/medium/grpC | FIR | hls | 265 | 265 | +0% | ✓ | 3 | 2 | 1 | 3.2 分 | 59k |
| haiku/medium/grpC | FIR | hls | 265 | 265 | +0% | ✓ | 10 | 9 | 5 | 23.3 分 | 246k |
| haiku/medium/grpC | FIR | hls | 73 | 265 | -72% | ✓ | 10 | 9 | 6 | 0.0 分 | 242k |
| haiku/medium/grpC | FIR | hls | 73 | 265 | -72% | ✓ | 9 | 8 | 7 | 0.0 分 | 240k |
| haiku/medium/grpC | CNN 加速器 | hls | 2979 | 11609 | -74% | ✓ | 12 | 11 | 4 | 72.4 分 | 372k |
| haiku/medium/grpC | CNN 加速器 | hls | 3620 | 11609 | -69% | ✓ | 12 | 11 | 7 | 50.6 分 | 433k |
| haiku/medium/grpC | CNN 加速器 | hls | 1213 | 11609 | -90% | ✓ | 11 | 10 | 3 | 69.9 分 | 315k |
| haiku/medium/grpC | CNN 加速器 | hls | 25118 | 11609 | +116% | ✓ | 6 | 4 | 2 | 112.2 分 | 197k |
| haiku/medium/grpC | CNN 加速器 | hls | 2851 | 11609 | -75% | ✓ | 10 | 9 | 5 | 22.5 分 | 347k |
| haiku/medium/grpD | GEMM | rv_trace | 72 | 264 | -73% | ✓ | 10 | 8 | 6 | 25.5 分 | 353k |
| haiku/medium/grpD | GEMM | rv_trace | 72 | 264 | -73% | ✓ | 10 | 7 | 5 | 27.2 分 | 306k |
| haiku/medium/grpD | GEMM | rv_trace | 264 | 264 | +0% | ✓ | 11 | 9 | 5 | 25.3 分 | 244k |
| haiku/medium/grpD | GEMM | rv_trace | 264 | 264 | +0% | ✓ | 10 | 8 | 5 | 19.1 分 | 307k |
| haiku/medium/grpD | GEMM | rv_trace | 32 | 264 | -88% | ✓ | 7 | 6 | 3 | 84.6 分 | 176k |
| haiku/medium/grpD | Histogram | rv_trace | 587 | 358 | +64% | ✓ | 10 | 9 | 4 | 8.5 分 | 237k |
| haiku/medium/grpD | Histogram | rv_trace | 332 | 358 | -7% | ✓ | 10 | 8 | 4 | 1.5 分 | 250k |
| haiku/medium/grpD | FFT | rv_trace | 909 | 1807 | -50% | ✓ | 11 | 9 | 5 | 24.4 分 | 307k |
| haiku/medium/grpD | FFT | rv_trace | 877 | 1807 | -51% | ✓ | 10 | 8 | 6 | 10.2 分 | 329k |
| haiku/medium/grpD | Stencil | rv_trace | 588 | 2583 | -77% | ✓ | 9 | 8 | 4 | 78.7 分 | 280k |
| haiku/medium/grpD | Stencil | rv_trace | 589 | 2583 | -77% | ✓ | 10 | 9 | 4 | 79.6 分 | 259k |
| haiku/medium/grpD | Stencil | rv_trace | 611 | 2583 | -76% | ✓ | 8 | 7 | 4 | 13.2 分 | 208k |
| haiku/medium/grpD | Stencil | rv_trace | 611 | 2583 | -76% | ✓ | 9 | 8 | 3 | 60.0 分 | 251k |
| haiku/medium/grpD | Stencil | rv_trace | 740 | 2583 | -71% | ✓ | 8 | 7 | 4 | 0.0 分 | 199k |
| haiku/medium/grpD | FIR | rv_trace | 73 | 265 | -72% | ✓ | 11 | 10 | 7 | 82.4 分 | 323k |
| haiku/medium/grpD | FIR | rv_trace | 73 | 265 | -72% | ✓ | 10 | 9 | 6 | 3.4 分 | 254k |
| haiku/medium/grpD | FIR | rv_trace | 73 | 265 | -72% | ✓ | 10 | 9 | 7 | 5.9 分 | 291k |
| haiku/medium/grpD | FIR | rv_trace | 73 | 265 | -72% | ✓ | 8 | 7 | 5 | 14.2 分 | 211k |
| haiku/medium/grpD | FIR | rv_trace | 73 | 265 | -72% | ✓ | 8 | 7 | 5 | 0.0 分 | 208k |
| haiku/medium/grpD | CNN 加速器 | rv_trace | 4158 | 11609 | -64% | ✓ | 12 | 11 | 9 | 54.3 分 | 512k |
| haiku/medium/grpD | CNN 加速器 | rv_trace | 4701 | 11609 | -60% | ✓ | 8 | 7 | 2 | 25.2 分 | 235k |
| haiku/medium/grpD | CNN 加速器 | rv_trace | 9032 | 11609 | -22% | ✓ | 11 | 9 | 5 | 42.5 分 | 398k |
| haiku/medium/grpD | CNN 加速器 | rv_trace | 7846 | 11609 | -32% | ✓ | 12 | 11 | 4 | 37.3 分 | 382k |
| haiku/medium/grpD | CNN 加速器 | rv_trace | 4571 | 11609 | -61% | ✓ | 6 | 4 | 3 | 19.1 分 | 166k |
| haiku/medium/grpE | GEMM | rv | 72 | 264 | -73% | ✓ | 11 | 9 | 8 | 20.1 分 | 355k |
| haiku/medium/grpE | GEMM | rv | 72 | 264 | -73% | ✓ | 11 | 9 | 7 | 32.9 分 | 315k |
| haiku/medium/grpE | GEMM | rv | 72 | 264 | -73% | ✓ | 9 | 7 | 6 | 10.4 分 | 264k |
| haiku/medium/grpE | GEMM | rv | 72 | 264 | -73% | ✓ | 10 | 8 | 7 | 20.2 分 | 318k |
| haiku/medium/grpE | GEMM | rv | 136 | 264 | -48% | ✓ | 10 | 8 | 6 | 15.2 分 | 238k |
| haiku/medium/grpE | Histogram | rv | 332 | 358 | -7% | ✓ | 11 | 9 | 5 | 4.1 分 | 289k |
| haiku/medium/grpE | Histogram | rv | 332 | 358 | -7% | ✓ | 11 | 9 | 7 | 4.8 分 | 284k |
| haiku/medium/grpE | FFT | rv | 909 | 1807 | -50% | ✓ | 9 | 7 | 4 | 14.8 分 | 257k |
| haiku/medium/grpE | FFT | rv | 909 | 1807 | -50% | ✓ | 9 | 7 | 5 | 2.0 分 | 253k |
| haiku/medium/grpE | Stencil | rv | 845 | 2583 | -67% | ✓ | 8 | 7 | 4 | 75.2 分 | 246k |
| haiku/medium/grpE | Stencil | rv | 740 | 2583 | -71% | ✓ | 8 | 7 | 3 | 85.0 分 | 214k |
| haiku/medium/grpE | Stencil | rv | 845 | 2583 | -67% | ✓ | 8 | 7 | 4 | 76.7 分 | 203k |
| haiku/medium/grpE | Stencil | rv | 845 | 2583 | -67% | ✓ | 8 | 7 | 4 | 55.2 分 | 198k |
| haiku/medium/grpE | Stencil | rv | 1508 | 2583 | -42% | ✓ | 7 | 6 | 2 | 27.9 分 | 132k |
| haiku/medium/grpE | FIR | rv | 265 | 265 | +0% | ✓ | 5 | 4 | 1 | 4.8 分 | 87k |
| haiku/medium/grpE | FIR | rv | 73 | 265 | -72% | ✓ | 10 | 9 | 5 | 5.0 分 | 259k |
| haiku/medium/grpE | FIR | rv | 73 | 265 | -72% | ✓ | 10 | 9 | 6 | 49.8 分 | 261k |
| haiku/medium/grpE | FIR | rv | 2305 | 265 | +770% | ✓ | 12 | 11 | 7 | 31.1 分 | 339k |
| haiku/medium/grpE | FIR | rv | 73 | 265 | -72% | ✓ | 10 | 9 | 8 | 0.0 分 | 281k |
| haiku/medium/grpE | CNN 加速器 | rv | 5636 | 11609 | -51% | ✓ | 10 | 9 | 6 | 46.5 分 | 373k |
| haiku/medium/grpE | CNN 加速器 | rv | 1070 | 11609 | -91% | ✓ | 12 | 11 | 8 | 71.8 分 | 563k |
| haiku/medium/grpE | CNN 加速器 | rv | 1896 | 11609 | -84% | ✓ | 11 | 10 | 8 | 102.7 分 | 475k |
| haiku/medium/grpE | CNN 加速器 | rv | 783 | 11609 | -93% | ✓ | 8 | 7 | 3 | 54.8 分 | 190k |
| haiku/medium/grpE | CNN 加速器 | rv | 734 | 11609 | -94% | ✓ | 9 | 8 | 5 | 104.3 分 | 310k |
| sonnet | GEMM | hls | 264 | 264 | +0% | ✓ | 2 | 2 | 2 | 1.0 分 | 39k |
| sonnet | GEMM | rv_trace | 1032 | 264 | +291% | ✓ | 5 | 4 | 2 | 3.1 分 | 101k |
| sonnet | Histogram | hls | 332 | 358 | -7% | ✓ | 2 | 2 | 2 | 0.6 分 | 46k |
| sonnet | Histogram | rv_trace | 587 | 358 | +64% | ✓ | 5 | 5 | 3 | 2.8 分 | 111k |
| sonnet | FFT | hls | 909 | 1807 | -50% | ✓ | 3 | 3 | 1 | 2.8 分 | 58k |
| sonnet | FFT | rv_trace | 909 | 1807 | -50% | ✓ | 3 | 3 | 1 | 2.5 分 | 79k |
| sonnet | Stencil | hls | 1958 | 2583 | -24% | ✓ | 2 | 2 | 2 | 26.1 分 | 48k |
| sonnet | Stencil | rv_trace | 1942 | 2583 | -25% | ✓ | 3 | 3 | 1 | 11.4 分 | 61k |
| sonnet | FIR | hls | 265 | 265 | +0% | ✓ | 1 | 0 | 1 | 0.0 分 | 30k |
| sonnet | FIR | rv_trace | 265 | 265 | +0% | ✓ | 1 | 1 | 1 | 2.6 分 | 33k |
| sonnet | CNN 加速器 | hls | 1736 | 11609 | -85% | ✓ | 4 | 4 | 3 | 11.5 分 | 98k |
| sonnet | CNN 加速器 | rv_trace | 1297 | 11609 | -89% | ✓ | 4 | 4 | 2 | 13.9 分 | 104k |
| sonnet/explore | GEMM | hls | 72 | 264 | -73% | ✓ | 6 | 6 | 5 | 21.4 分 | 119k |
| sonnet/explore | GEMM | rv_trace | 73 | 264 | -72% | ✓ | 11 | 11 | 5 | 38.0 分 | 282k |
| sonnet/explore | Histogram | hls | 332 | 358 | -7% | ✓ | 8 | 8 | 6 | 13.5 分 | 164k |
| sonnet/explore | Histogram | rv_trace | 332 | 358 | -7% | ✓ | 10 | 10 | 7 | 6.5 分 | 305k |
| sonnet/explore | FFT | hls | 909 | 1807 | -50% | ✓ | 5 | 5 | 1 | 64.7 分 | 93k |
| sonnet/explore | FFT | rv_trace | 877 | 1807 | -51% | ✓ | 11 | 11 | 6 | 17.6 分 | 432k |
| sonnet/explore | Stencil | hls | None | 2583 | - | 未交卷 | 10 | 10 | 7 | 119.4 分 | -k |
| sonnet/explore | Stencil | rv_trace | None | 2583 | - | 未交卷 | 9 | 9 | 1 | 111.1 分 | -k |
| sonnet/explore | FIR | hls | 73 | 265 | -72% | ✓ | 6 | 6 | 6 | 18.7 分 | 124k |
| sonnet/explore | FIR | rv_trace | 73 | 265 | -72% | ✓ | 6 | 6 | 3 | 7.3 分 | 125k |
| sonnet/explore | CNN 加速器 | hls | None | 11609 | - | 未交卷 | 9 | 9 | 5 | 123.5 分 | -k |
| sonnet/explore | CNN 加速器 | rv_trace | 784 | 11609 | -93% | ✓ | 11 | 11 | 5 | 64.1 分 | 371k |
| search/greedy | GEMM | hls | 1033 | 264 | +291% | ✓ | 10 | 8 | 1 | 22.9 分 | -k |
| search/greedy | GEMM | rv | 3137 | 264 | +1088% | ✓ | 10 | 6 | 1 | 28.7 分 | -k |
| search/greedy | Histogram | hls | 1123 | 358 | +214% | ✓ | 12 | 10 | 3 | 13.9 分 | -k |
| search/greedy | Histogram | rv | 1123 | 358 | +214% | ✓ | 12 | 10 | 3 | 4.7 分 | -k |
| search/greedy | FFT | hls | 1807 | 1807 | +0% | ✓ | 12 | 10 | 3 | 33.3 分 | -k |
| search/greedy | FFT | rv | 970 | 1807 | -46% | ✓ | 10 | 8 | 1 | 27.5 分 | -k |
| search/greedy | Stencil | hls | 4831 | 2583 | +87% | ✓ | 11 | 9 | 2 | 50.5 分 | -k |
| search/greedy | Stencil | rv | 4831 | 2583 | +87% | ✓ | 11 | 9 | 2 | 0.0 分 | -k |
| search/greedy | FIR | hls | 7522 | 265 | +2738% | ✓ | 11 | 9 | 3 | 22.6 分 | -k |
| search/greedy | FIR | rv | 9378 | 265 | +3439% | ✓ | 11 | 9 | 2 | 7.0 分 | -k |
| search/greedy | CNN 加速器 | hls | 43549 | 11609 | +275% | ✓ | 10 | 9 | 1 | 22.3 分 | -k |
| search/greedy | CNN 加速器 | rv | 43549 | 11609 | +275% | ✓ | 10 | 9 | 1 | 0.0 分 | -k |
| search/random/s0 | GEMM | hls | 2193 | 264 | +731% | ✗ | 12 | 12 | 3 | 59.5 分 | -k |
| search/random/s0 | GEMM | rv | 2193 | 264 | +731% | ✓ | 11 | 11 | 2 | 1.6 分 | -k |
| search/random/s0 | Histogram | hls | 547 | 358 | +53% | ✗ | 12 | 12 | 3 | 10.1 分 | -k |
| search/random/s0 | Histogram | rv | 547 | 358 | +53% | ✗ | 12 | 12 | 3 | 0.6 分 | -k |
| search/random/s0 | FFT | hls | 878 | 1807 | -51% | ✗ | 12 | 12 | 3 | 155.2 分 | -k |
| search/random/s0 | FFT | rv | 878 | 1807 | -51% | ✗ | 12 | 12 | 3 | 130.4 分 | -k |
| search/random/s0 | Stencil | hls | 12826 | 2583 | +397% | ✗ | 11 | 11 | 1 | 128.1 分 | -k |
| search/random/s0 | Stencil | rv | 1372 | 2583 | -47% | ✗ | 11 | 11 | 1 | 75.0 分 | -k |
| search/random/s0 | FIR | hls | 73 | 265 | -72% | ✓ | 11 | 11 | 2 | 0.0 分 | -k |
| search/random/s0 | FIR | rv | 73 | 265 | -72% | ✓ | 11 | 11 | 2 | 5.5 分 | -k |
| search/random/s0 | CNN 加速器 | hls | 123422 | 11609 | +963% | ✓ | 11 | 11 | 1 | 214.1 分 | -k |
| search/random/s0 | CNN 加速器 | rv | 33023 | 11609 | +184% | ✗ | 11 | 11 | 1 | 125.0 分 | -k |
| search/random/s1 | GEMM | hls | 264 | 264 | +0% | ✓ | 12 | 11 | 3 | 32.7 分 | -k |
| search/random/s1 | GEMM | rv | 136 | 264 | -48% | ✓ | 12 | 11 | 3 | 0.0 分 | -k |
| search/random/s1 | Histogram | hls | 540 | 358 | +51% | ✗ | 12 | 12 | 3 | 37.5 分 | -k |
| search/random/s1 | Histogram | rv | 1127 | 358 | +215% | ✓ | 11 | 11 | 3 | 27.7 分 | -k |
| search/random/s1 | FFT | hls | 742 | 1807 | -59% | ✗ | 11 | 11 | 2 | 167.5 分 | -k |
| search/random/s1 | FFT | rv | 742 | 1807 | -59% | ✗ | 11 | 11 | 2 | 125.0 分 | -k |
| search/random/s1 | Stencil | hls | 29462 | 2583 | +1041% | ✗ | 11 | 11 | 2 | 33.6 分 | -k |
| search/random/s1 | Stencil | rv | 29462 | 2583 | +1041% | ✗ | 11 | 11 | 2 | 45.2 分 | -k |
| search/random/s1 | FIR | hls | 137 | 265 | -48% | ✓ | 11 | 11 | 3 | 26.6 分 | -k |
| search/random/s1 | FIR | rv | 137 | 265 | -48% | ✓ | 10 | 10 | 1 | 0.2 分 | -k |
| search/random/s1 | CNN 加速器 | hls | 48577 | 11609 | +318% | ✗ | 11 | 11 | 1 | 204.4 分 | -k |
| search/random/s1 | CNN 加速器 | rv | 48577 | 11609 | +318% | ✗ | 11 | 11 | 1 | 125.0 分 | -k |
| search/random/s2 | GEMM | hls | 1033 | 264 | +291% | ✓ | 12 | 12 | 3 | 83.6 分 | -k |
| search/random/s2 | GEMM | rv | 10773 | 264 | +3981% | ✗ | 11 | 11 | 2 | 27.6 分 | -k |
| search/random/s2 | Histogram | hls | 1065 | 358 | +197% | ✗ | 12 | 12 | 3 | 48.9 分 | -k |
| search/random/s2 | Histogram | rv | 871 | 358 | +143% | ✗ | 12 | 12 | 3 | 1.1 分 | -k |
| search/random/s2 | FFT | hls | 2271 | 1807 | +26% | ✗ | 12 | 12 | 3 | 152.6 分 | -k |
| search/random/s2 | FFT | rv | 2260 | 1807 | +25% | ✓ | 10 | 10 | 1 | 75.1 分 | -k |
| search/random/s2 | Stencil | hls | 16586 | 2583 | +542% | ✗ | 11 | 11 | 1 | 165.8 分 | -k |
| search/random/s2 | Stencil | rv | 697 | 2583 | -73% | ✗ | 10 | 10 | 0 | 100.0 分 | -k |
| search/random/s2 | FIR | hls | 73 | 265 | -72% | ✓ | 11 | 11 | 2 | 0.0 分 | -k |
| search/random/s2 | FIR | rv | 73 | 265 | -72% | ✓ | 11 | 11 | 2 | 3.9 分 | -k |
| search/random/s2 | CNN 加速器 | hls | 2607 | 11609 | -78% | ✓ | 10 | 10 | 1 | 185.3 分 | -k |
| search/random/s2 | CNN 加速器 | rv | 2607 | 11609 | -78% | ✓ | 10 | 10 | 1 | 125.0 分 | -k |

| 方法 | 資訊 | 可繞 | 比 36 組最佳快／打平／慢（不可繞算慢） | 延遲 / 36 組最佳（幾何平均；不可繞以不加 pragma 計） | 平均評估 | 平均真實繞線 |
|---|---|---:|---|---:|---:|---:|
| haiku/medium | hls | 6/6 | 3／2／1 | 0.591 | 5.0 | 2.5 |
| haiku/medium | rv_trace | 6/6 | 4／2／0 | 0.552 | 5.67 | 2.0 |
| haiku/medium/explore | hls | 5/6 | 4／1／1 | 0.893 | 9.67 | 4.17 |
| haiku/medium/explore | rv_trace | 6/6 | 6／0／0 | 0.252 | 8.17 | 4.33 |
| haiku/medium/grpA | hls | 23/24 | 21／1／2 | 0.327 | 9.33 | 4.5 |
| haiku/medium/grpB | rv_trace | 24/24 | 21／2／1 | 0.284 | 9.75 | 4.12 |
| haiku/medium/grpC | hls | 24/24 | 19／4／1 | 0.472 | 8.71 | 4.08 |
| haiku/medium/grpD | rv_trace | 24/24 | 21／2／1 | 0.388 | 9.54 | 4.79 |
| haiku/medium/grpE | rv | 24/24 | 22／1／1 | 0.359 | 9.46 | 5.38 |
| sonnet | hls | 6/6 | 4／2／0 | 0.613 | 2.33 | 1.83 |
| sonnet | rv_trace | 6/6 | 3／1／2 | 0.804 | 3.5 | 1.67 |
| sonnet/explore | hls | 4/6 | 4／0／2 | 1.569 | 7.33 | 5.0 |
| sonnet/explore | rv_trace | 5/6 | 5／0／1 | 0.596 | 9.67 | 4.5 |
| search/greedy | hls | 6/6 | 0／1／5 | 3.67 | 11.0 | 2.17 |
| search/greedy | rv | 6/6 | 1／0／5 | 4.131 | 10.67 | 1.67 |
| search/random | hls | 7/18 | 4／1／13 | 2.838 | 11.39 | 2.22 |
| search/random | rv | 8/18 | 5／0／13 | 3.008 | 11.0 | 1.83 |

RouteVision 在 Agent／搜尋送去真實繞線的 469 個設計上：「可不可繞」判斷一致 295/469。

| 模型 | kernel | 預測熱點 | 真實熱點 | 真實可繞 |
|---|---|---:|---:|:-:|
| sonnet | GEMM | 3 | 6 | ✗ |
| sonnet | GEMM | 0 | 1 | ✓ |
| sonnet | Histogram | 0 | 1 | ✓ |
| sonnet | Histogram | 0 | 35 | ✗ |
| sonnet | Histogram | 0 | 29 | ✗ |
| sonnet | FFT | 3 | 2 | ✓ |
| sonnet | Stencil | 5 | 4 | ✓ |
| sonnet | FIR | 2 | 1 | ✓ |
| sonnet | CNN 加速器 | 29 | 19 | ✗ |
| sonnet | CNN 加速器 | 4 | 2 | ✓ |
| haiku/medium | GEMM | 2 | 4 | ✓ |
| haiku/medium | Histogram | 0 | 7 | ✗ |
| haiku/medium | Histogram | 0 | 35 | ✗ |
| haiku/medium | Histogram | 0 | 2 | ✓ |
| haiku/medium | FFT | 0 | 5 | ✗ |
| haiku/medium | FFT | 0 | 1 | ✓ |
| haiku/medium | Stencil | 0 | 0 | ✓ |
| haiku/medium | FIR | 2 | 1 | ✓ |
| haiku/medium | CNN 加速器 | 4 | 3 | ✓ |
| haiku/medium | CNN 加速器 | 1 | 0 | ✓ |
| haiku/medium | CNN 加速器 | 2 | 0 | ✓ |
| haiku/medium | CNN 加速器 | 4 | 2 | ✓ |
| search/greedy | GEMM | 1 | 3 | ✓ |
| search/greedy | FFT | 0 | 4 | ✓ |
| search/greedy | Histogram | 0 | 1 | ✓ |
| search/greedy | Histogram | 0 | 6 | ✗ |
| search/greedy | Histogram | 0 | 33 | ✗ |
| search/greedy | Histogram | 0 | 29 | ✗ |
| search/greedy | Stencil | 0 | 13 | ✗ |
| search/greedy | Stencil | 0 | 3 | ✓ |
| search/greedy | FIR | 3 | 5 | ✗ |
| search/greedy | FIR | 2 | 2 | ✓ |
| search/greedy | CNN 加速器 | 1 | 1 | ✓ |
| search/random/s0 | GEMM | 0 | 5 | ✗ |
| search/random/s0 | GEMM | 0 | 0 | ✓ |
| search/random/s0 | FFT | 16 | 23 | ✗ |
| search/random/s0 | FFT | 28 | 43 | ✗ |
| search/random/s0 | FFT | 24 | 38 | ✗ |
| search/random/s0 | FFT | 12 | 34 | ✗ |
| search/random/s0 | Histogram | 4 | 5 | ✗ |
| search/random/s0 | Histogram | 0 | 33 | ✗ |
| search/random/s0 | Histogram | 0 | 29 | ✗ |
| search/random/s0 | Stencil | 11 | 11 | ✗ |
| search/random/s0 | FIR | 0 | 18 | ✗ |
| search/random/s0 | FIR | 0 | 3 | ✓ |
| search/random/s0 | CNN 加速器 | 6 | 25 | ✗ |
| search/random/s1 | GEMM | 7 | 5 | ✗ |
| search/random/s1 | GEMM | 30 | 47 | ✗ |
| search/random/s1 | GEMM | 17 | 42 | ✗ |
| search/random/s1 | GEMM | 0 | 3 | ✓ |
| search/random/s1 | Histogram | 0 | 1 | ✓ |
| search/random/s1 | Histogram | 3 | 13 | ✗ |
| search/random/s1 | Histogram | 3 | 6 | ✗ |
| search/random/s1 | FFT | 21 | 23 | ✗ |
| search/random/s1 | FFT | 26 | 28 | ✗ |
| search/random/s1 | FFT | 14 | 18 | ✗ |
| search/random/s1 | Stencil | 5 | 38 | ✗ |
| search/random/s1 | Stencil | 17 | 23 | ✗ |
| search/random/s1 | Stencil | 6 | 32 | ✗ |
| search/random/s1 | FIR | 1 | 4 | ✓ |
| search/random/s1 | CNN 加速器 | 17 | 31 | ✗ |
| search/random/s1 | CNN 加速器 | 11 | 8 | ✗ |
| search/random/s2 | GEMM | 4 | 6 | ✗ |
| search/random/s2 | GEMM | 3 | 7 | ✗ |
| search/random/s2 | GEMM | 0 | 9 | ✗ |
| search/random/s2 | Histogram | 1 | 6 | ✗ |
| search/random/s2 | Histogram | 1 | 8 | ✗ |
| search/random/s2 | Histogram | 0 | 6 | ✗ |
| search/random/s2 | FFT | 4 | 1 | ✓ |
| search/random/s2 | Stencil | 1 | 31 | ✗ |
| search/random/s2 | FIR | 0 | 18 | ✗ |
| search/random/s2 | FIR | 0 | 2 | ✓ |
| search/random/s2 | CNN 加速器 | 0 | 3 | ✓ |
| sonnet/explore | GEMM | 4 | 6 | ✗ |
| sonnet/explore | GEMM | 4 | 25 | ✗ |
| sonnet/explore | GEMM | 0 | 7 | ✗ |
| sonnet/explore | GEMM | 0 | 2 | ✓ |
| sonnet/explore | GEMM | 2 | 2 | ✓ |
| sonnet/explore | Histogram | 0 | 7 | ✗ |
| sonnet/explore | Histogram | 46 | 52 | ✗ |
| sonnet/explore | Histogram | 0 | 30 | ✗ |
| sonnet/explore | Histogram | 1 | 30 | ✗ |
| sonnet/explore | Histogram | 0 | 2 | ✓ |
| sonnet/explore | Histogram | 2 | 29 | ✗ |
| sonnet/explore | Histogram | 0 | 19 | ✗ |
| sonnet/explore | FFT | 3 | 2 | ✓ |
| sonnet/explore | FFT | 16 | 29 | ✗ |
| sonnet/explore | FFT | 10 | 22 | ✗ |
| sonnet/explore | FFT | 6 | 6 | ✗ |
| sonnet/explore | FFT | 3 | 12 | ✗ |
| sonnet/explore | FFT | 1 | 4 | ✓ |
| sonnet/explore | Stencil | 0 | 53 | ✗ |
| sonnet/explore | FIR | 0 | 3 | ✓ |
| sonnet/explore | FIR | 1 | 18 | ✗ |
| sonnet/explore | FIR | 4 | 23 | ✗ |
| sonnet/explore | CNN 加速器 | 17 | 8 | ✗ |
| sonnet/explore | CNN 加速器 | 4 | 2 | ✓ |
| sonnet/explore | CNN 加速器 | 2 | 1 | ✓ |
| sonnet/explore | CNN 加速器 | 12 | 10 | ✗ |
| sonnet/explore | CNN 加速器 | 14 | 16 | ✗ |
| haiku/medium/explore | GEMM | 0 | 4 | ✓ |
| haiku/medium/explore | Histogram | 0 | 7 | ✗ |
| haiku/medium/explore | Histogram | 38 | 50 | ✗ |
| haiku/medium/explore | Histogram | 0 | 2 | ✓ |
| haiku/medium/explore | Histogram | 0 | 6 | ✗ |
| haiku/medium/explore | FFT | 0 | 5 | ✗ |
| haiku/medium/explore | FFT | 0 | 1 | ✓ |
| haiku/medium/explore | Stencil | 5 | 3 | ✓ |
| haiku/medium/explore | Stencil | 3 | 7 | ✗ |
| haiku/medium/explore | Stencil | 0 | 6 | ✗ |
| haiku/medium/explore | Stencil | 3 | 5 | ✗ |
| haiku/medium/explore | Stencil | 4 | 5 | ✗ |
| haiku/medium/explore | Stencil | 4 | 15 | ✗ |
| haiku/medium/explore | FIR | 2 | 1 | ✓ |
| haiku/medium/explore | FIR | 1 | 5 | ✗ |
| haiku/medium/explore | FIR | 0 | 23 | ✗ |
| haiku/medium/explore | FIR | 0 | 2 | ✓ |
| haiku/medium/explore | FIR | 2 | 21 | ✗ |
| haiku/medium/explore | FIR | 0 | 12 | ✗ |
| haiku/medium/explore | CNN 加速器 | 16 | 6 | ✗ |
| haiku/medium/explore | CNN 加速器 | 4 | 2 | ✓ |
| haiku/medium/explore | CNN 加速器 | 5 | 1 | ✓ |
| haiku/medium/explore | CNN 加速器 | 4 | 10 | ✗ |
| haiku/medium/explore | CNN 加速器 | 2 | 0 | ✓ |
| haiku/medium/explore | CNN 加速器 | 1 | 2 | ✓ |
| haiku/medium/explore | CNN 加速器 | 0 | 4 | ✓ |
| haiku/medium/grpD | FFT | 17 | 25 | ✗ |
| haiku/medium/grpD | FFT | 0 | 2 | ✓ |
| haiku/medium/grpD | FFT | 10 | 22 | ✗ |
| haiku/medium/grpD | FFT | 5 | 19 | ✗ |
| haiku/medium/grpD | FFT | 13 | 20 | ✗ |
| haiku/medium/grpD | GEMM | 6 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 30 | 47 | ✗ |
| haiku/medium/grpD | GEMM | 2 | 20 | ✗ |
| haiku/medium/grpD | GEMM | 7 | 4 | ✓ |
| haiku/medium/grpD | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpD | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 5 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 3 | ✓ |
| haiku/medium/grpD | FIR | 1 | 18 | ✗ |
| haiku/medium/grpD | FIR | 4 | 23 | ✗ |
| haiku/medium/grpD | FIR | 0 | 12 | ✗ |
| haiku/medium/grpE | GEMM | 8 | 0 | ✓ |
| haiku/medium/grpE | GEMM | 11 | 3 | ✓ |
| haiku/medium/grpE | GEMM | 3 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 0 | 0 | ✓ |
| haiku/medium/grpE | GEMM | 17 | 42 | ✗ |
| haiku/medium/grpE | GEMM | 17 | 43 | ✗ |
| haiku/medium/grpE | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 34 | ✗ |
| haiku/medium/grpB | Histogram | 16 | 38 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 3 | ✓ |
| haiku/medium/grpB | Histogram | 0 | 29 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 6 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 6 | ✗ |
| haiku/medium/grpB | GEMM | 2 | 4 | ✓ |
| haiku/medium/grpB | GEMM | 39 | 52 | ✗ |
| haiku/medium/grpB | GEMM | 23 | 47 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 2 | 1 | ✓ |
| haiku/medium/grpE | GEMM | 11 | 3 | ✓ |
| haiku/medium/grpE | GEMM | 3 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 0 | 1 | ✓ |
| haiku/medium/grpE | GEMM | 7 | 3 | ✓ |
| haiku/medium/grpE | GEMM | 8 | 15 | ✗ |
| haiku/medium/grpE | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpE | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpE | Stencil | 0 | 3 | ✓ |
| haiku/medium/grpE | Stencil | 2 | 9 | ✗ |
| haiku/medium/grpE | Stencil | 0 | 4 | ✓ |
| haiku/medium/grpB | Histogram | 0 | 7 | ✗ |
| haiku/medium/grpB | Histogram | 1 | 35 | ✗ |
| haiku/medium/grpB | Histogram | 27 | 43 | ✗ |
| haiku/medium/grpB | Histogram | 2 | 30 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 6 | ✗ |
| haiku/medium/grpB | Histogram | 0 | 2 | ✓ |
| haiku/medium/grpB | Histogram | 0 | 2 | ✓ |
| haiku/medium/grpE | GEMM | 6 | 1 | ✓ |
| haiku/medium/grpE | GEMM | 7 | 5 | ✗ |
| haiku/medium/grpE | GEMM | 0 | 3 | ✓ |
| haiku/medium/grpE | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpE | GEMM | 10 | 15 | ✗ |
| haiku/medium/grpD | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpD | Stencil | 1 | 1 | ✓ |
| haiku/medium/grpD | Stencil | 3 | 6 | ✗ |
| haiku/medium/grpD | Stencil | 0 | 4 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 0 | 0 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 1 | 2 | ✓ |
| haiku/medium/grpE | Stencil | 1 | 4 | ✓ |
| haiku/medium/grpE | Stencil | 6 | 3 | ✓ |
| haiku/medium/grpE | Stencil | 3 | 3 | ✓ |
| haiku/medium/grpD | GEMM | 6 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 7 | 5 | ✗ |
| haiku/medium/grpD | GEMM | 0 | 3 | ✓ |
| haiku/medium/grpD | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpD | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 1 | 0 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 3 | 0 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 5 | 6 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 0 | 9 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 7 | 12 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 6 | 6 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 4 | 7 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 1 | 3 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 7 | 10 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 3 | 4 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 1 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 3 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 1 | 1 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 2 | 3 | ✓ |
| haiku/medium/grpE | FFT | 0 | 2 | ✓ |
| haiku/medium/grpE | FFT | 10 | 19 | ✗ |
| haiku/medium/grpE | FFT | 21 | 25 | ✗ |
| haiku/medium/grpE | FFT | 13 | 20 | ✗ |
| haiku/medium/grpB | FIR | 1 | 5 | ✗ |
| haiku/medium/grpB | FIR | 0 | 0 | ✓ |
| haiku/medium/grpB | FIR | 0 | 2 | ✓ |
| haiku/medium/grpB | FIR | 2 | 21 | ✗ |
| haiku/medium/grpB | FIR | 4 | 23 | ✗ |
| haiku/medium/grpB | FIR | 1 | 11 | ✗ |
| haiku/medium/grpB | GEMM | 2 | 4 | ✓ |
| haiku/medium/grpB | GEMM | 0 | 0 | ✓ |
| haiku/medium/grpB | Stencil | 4 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 2 | 10 | ✗ |
| haiku/medium/grpB | Stencil | 3 | 5 | ✗ |
| haiku/medium/grpB | Stencil | 1 | 1 | ✓ |
| haiku/medium/grpD | Histogram | 0 | 31 | ✗ |
| haiku/medium/grpD | Histogram | 46 | 52 | ✗ |
| haiku/medium/grpD | Histogram | 0 | 5 | ✗ |
| haiku/medium/grpD | Histogram | 0 | 0 | ✓ |
| haiku/medium/grpE | Histogram | 0 | 5 | ✗ |
| haiku/medium/grpE | Histogram | 46 | 52 | ✗ |
| haiku/medium/grpE | Histogram | 0 | 33 | ✗ |
| haiku/medium/grpE | Histogram | 0 | 2 | ✓ |
| haiku/medium/grpE | Histogram | 0 | 21 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 10 | 4 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 8 | 7 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 5 | 6 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 3 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 4 | 5 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 2 | 4 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 0 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpD | Stencil | 1 | 7 | ✗ |
| haiku/medium/grpD | Stencil | 1 | 4 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 1 | 0 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 0 | 0 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 1 | 1 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 1 | 0 | ✓ |
| haiku/medium/grpB | FFT | 2 | 4 | ✓ |
| haiku/medium/grpB | FFT | 2 | 1 | ✓ |
| haiku/medium/grpB | FFT | 1 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 1 | 5 | ✗ |
| haiku/medium/grpB | Stencil | 2 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 8 | 0 | ✓ |
| haiku/medium/grpD | GEMM | 11 | 3 | ✓ |
| haiku/medium/grpD | GEMM | 3 | 4 | ✓ |
| haiku/medium/grpD | GEMM | 0 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 3 | 14 | ✗ |
| haiku/medium/grpD | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 0 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpD | Stencil | 2 | 4 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 3 | 4 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 8 | 6 | ✗ |
| haiku/medium/grpE | GEMM | 6 | 1 | ✓ |
| haiku/medium/grpE | GEMM | 3 | 14 | ✗ |
| haiku/medium/grpE | GEMM | 2 | 8 | ✗ |
| haiku/medium/grpE | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 4 | 16 | ✗ |
| haiku/medium/grpE | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpE | GEMM | 11 | 3 | ✓ |
| haiku/medium/grpE | GEMM | 3 | 4 | ✓ |
| haiku/medium/grpE | GEMM | 0 | 0 | ✓ |
| haiku/medium/grpE | GEMM | 35 | 47 | ✗ |
| haiku/medium/grpE | GEMM | 6 | 7 | ✗ |
| haiku/medium/grpE | GEMM | 1 | 4 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 10 | 4 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 14 | 11 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 3 | 5 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 6 | 4 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 3 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 2 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 5 | 4 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 6 | 4 | ✓ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 5 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 3 | ✓ |
| haiku/medium/grpD | FIR | 1 | 18 | ✗ |
| haiku/medium/grpD | FIR | 4 | 23 | ✗ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpB | GEMM | 0 | 3 | ✓ |
| haiku/medium/grpB | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpB | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpB | GEMM | 0 | 3 | ✓ |
| haiku/medium/grpB | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpB | GEMM | 6 | 16 | ✗ |
| haiku/medium/grpB | FIR | 1 | 5 | ✗ |
| haiku/medium/grpB | FIR | 0 | 2 | ✓ |
| haiku/medium/grpB | FIR | 0 | 26 | ✗ |
| haiku/medium/grpB | FIR | 7 | 24 | ✗ |
| haiku/medium/grpB | FIR | 0 | 6 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 5 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 3 | ✓ |
| haiku/medium/grpD | FIR | 1 | 18 | ✗ |
| haiku/medium/grpD | FIR | 4 | 23 | ✗ |
| haiku/medium/grpD | FIR | 0 | 12 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 1 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 1 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 9 | 7 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 1 | 3 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 5 | 5 | ✗ |
| haiku/medium/grpD | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpD | Stencil | 6 | 5 | ✗ |
| haiku/medium/grpD | Stencil | 3 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 7 | 5 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 5 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 5 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 4 | 2 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 7 | 13 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 5 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 4 | 5 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 3 | 2 | ✓ |
| haiku/medium/grpD | FIR | 0 | 5 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 3 | ✓ |
| haiku/medium/grpD | FIR | 1 | 18 | ✗ |
| haiku/medium/grpD | FIR | 1 | 29 | ✗ |
| haiku/medium/grpB | Stencil | 3 | 2 | ✓ |
| haiku/medium/grpB | Stencil | 1 | 5 | ✗ |
| haiku/medium/grpB | Stencil | 2 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 4 | 2 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 8 | 6 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 8 | 4 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 6 | 4 | ✓ |
| haiku/medium/grpE | FIR | 0 | 5 | ✗ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 0 | 3 | ✓ |
| haiku/medium/grpE | FIR | 1 | 18 | ✗ |
| haiku/medium/grpE | FIR | 4 | 23 | ✗ |
| haiku/medium/grpD | FIR | 0 | 5 | ✗ |
| haiku/medium/grpD | FIR | 0 | 0 | ✓ |
| haiku/medium/grpD | FIR | 0 | 3 | ✓ |
| haiku/medium/grpD | FIR | 1 | 18 | ✗ |
| haiku/medium/grpD | FIR | 4 | 23 | ✗ |
| haiku/medium/grpD | CNN 加速器 | 1 | 1 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 3 | 3 | ✓ |
| haiku/medium/grpD | CNN 加速器 | 4 | 4 | ✓ |
| haiku/medium/grpD | FFT | 17 | 25 | ✗ |
| haiku/medium/grpD | FFT | 13 | 22 | ✗ |
| haiku/medium/grpD | FFT | 0 | 2 | ✓ |
| haiku/medium/grpD | FFT | 5 | 19 | ✗ |
| haiku/medium/grpD | FFT | 13 | 20 | ✗ |
| haiku/medium/grpD | FFT | 1 | 3 | ✓ |
| haiku/medium/grpB | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpB | Stencil | 3 | 3 | ✓ |
| haiku/medium/grpB | Stencil | 5 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 2 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 2 | 3 | ✓ |
| haiku/medium/grpB | Stencil | 9 | 5 | ✗ |
| haiku/medium/grpB | FIR | 2 | 1 | ✓ |
| haiku/medium/grpB | FIR | 0 | 0 | ✓ |
| haiku/medium/grpB | FIR | 0 | 3 | ✓ |
| haiku/medium/grpB | FIR | 2 | 21 | ✗ |
| haiku/medium/grpB | FIR | 4 | 23 | ✗ |
| haiku/medium/grpB | FIR | 0 | 12 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 3 | 2 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 4 | 1 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 4 | 1 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 13 | 28 | ✗ |
| haiku/medium/grpB | CNN 加速器 | 0 | 2 | ✓ |
| haiku/medium/grpB | CNN 加速器 | 4 | 3 | ✓ |
| haiku/medium/grpE | Histogram | 0 | 5 | ✗ |
| haiku/medium/grpE | Histogram | 41 | 52 | ✗ |
| haiku/medium/grpE | Histogram | 32 | 49 | ✗ |
| haiku/medium/grpE | Histogram | 0 | 32 | ✗ |
| haiku/medium/grpE | Histogram | 0 | 2 | ✓ |
| haiku/medium/grpE | Histogram | 0 | 19 | ✗ |
| haiku/medium/grpE | Histogram | 0 | 19 | ✗ |
| haiku/medium/grpE | Stencil | 4 | 4 | ✓ |
| haiku/medium/grpE | Stencil | 2 | 1 | ✓ |
| haiku/medium/grpE | Stencil | 1 | 9 | ✗ |
| haiku/medium/grpE | Stencil | 1 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 12 | 9 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 2 | 1 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 2 | 1 | ✓ |
| haiku/medium/grpD | Stencil | 1 | 2 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 0 | ✓ |
| haiku/medium/grpD | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpD | Stencil | 1 | 7 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 3 | 5 | ✗ |
| haiku/medium/grpE | CNN 加速器 | 3 | 1 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 1 | 3 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 0 | 1 | ✓ |
| haiku/medium/grpE | CNN 加速器 | 2 | 6 | ✗ |
| haiku/medium/grpE | FFT | 0 | 6 | ✗ |
| haiku/medium/grpE | FFT | 13 | 22 | ✗ |
| haiku/medium/grpE | FFT | 0 | 1 | ✓ |
| haiku/medium/grpE | FFT | 0 | 1 | ✓ |
| haiku/medium/grpE | FFT | 5 | 19 | ✗ |
| haiku/medium/grpD | GEMM | 6 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 9 | 21 | ✗ |
| haiku/medium/grpD | GEMM | 3 | 14 | ✗ |
| haiku/medium/grpD | GEMM | 4 | 19 | ✗ |
| haiku/medium/grpD | GEMM | 2 | 20 | ✗ |
| haiku/medium/grpB | GEMM | 2 | 4 | ✓ |
| haiku/medium/grpB | GEMM | 3 | 10 | ✗ |
| haiku/medium/grpB | GEMM | 2 | 7 | ✗ |
| haiku/medium/grpB | GEMM | 0 | 5 | ✗ |
| haiku/medium/grpB | GEMM | 1 | 2 | ✓ |
| haiku/medium/grpB | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 0 | 5 | ✗ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 0 | 3 | ✓ |
| haiku/medium/grpE | FIR | 2 | 21 | ✗ |
| haiku/medium/grpE | FIR | 4 | 23 | ✗ |
| haiku/medium/grpB | FIR | 1 | 5 | ✗ |
| haiku/medium/grpB | FIR | 0 | 23 | ✗ |
| haiku/medium/grpB | FIR | 0 | 2 | ✓ |
| haiku/medium/grpB | FIR | 2 | 21 | ✗ |
| haiku/medium/grpB | FIR | 4 | 23 | ✗ |
| haiku/medium/grpB | FIR | 0 | 12 | ✗ |
| haiku/medium/grpD | Histogram | 0 | 5 | ✗ |
| haiku/medium/grpD | Histogram | 46 | 52 | ✗ |
| haiku/medium/grpD | Histogram | 38 | 50 | ✗ |
| haiku/medium/grpD | Histogram | 0 | 2 | ✓ |
| haiku/medium/grpE | FIR | 11 | 11 | ✗ |
| haiku/medium/grpE | FIR | 3 | 8 | ✗ |
| haiku/medium/grpE | FIR | 0 | 4 | ✓ |
| haiku/medium/grpE | FIR | 8 | 7 | ✗ |
| haiku/medium/grpE | FIR | 0 | 3 | ✓ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpB | Stencil | 0 | 0 | ✓ |
| haiku/medium/grpB | Stencil | 3 | 6 | ✗ |
| haiku/medium/grpB | Stencil | 3 | 4 | ✓ |
| haiku/medium/grpB | Stencil | 3 | 3 | ✓ |
| haiku/medium/grpD | GEMM | 0 | 1 | ✓ |
| haiku/medium/grpD | GEMM | 3 | 14 | ✗ |
| haiku/medium/grpD | GEMM | 0 | 4 | ✓ |
| haiku/medium/grpE | Stencil | 1 | 1 | ✓ |
| haiku/medium/grpE | Stencil | 1 | 5 | ✗ |
| haiku/medium/grpE | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpE | Stencil | 1 | 3 | ✓ |
| haiku/medium/grpE | Stencil | 0 | 1 | ✓ |
| haiku/medium/grpE | Stencil | 10 | 4 | ✓ |
| haiku/medium/grpE | FIR | 1 | 2 | ✓ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 1 | 5 | ✗ |
| haiku/medium/grpE | FIR | 0 | 0 | ✓ |
| haiku/medium/grpE | FIR | 0 | 2 | ✓ |
| haiku/medium/grpE | FIR | 2 | 21 | ✗ |
| haiku/medium/grpE | FIR | 4 | 23 | ✗ |
| haiku/medium/grpE | FIR | 1 | 11 | ✗ |
| haiku/medium/grpB | FIR | 0 | 0 | ✓ |
| haiku/medium/grpB | FIR | 0 | 2 | ✓ |
| haiku/medium/grpB | FIR | 2 | 21 | ✗ |
| haiku/medium/grpB | FIR | 4 | 23 | ✗ |
| haiku/medium/grpB | FIR | 1 | 11 | ✗ |

交出的設計：

- haiku/medium / GEMM / hls：延遲 264，util 0.7，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B`
- haiku/medium / GEMM / rv_trace：延遲 264，util 0.7，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll gemm/prod; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium / Histogram / hls：延遲 588，util 0.55，`set_directive_pipeline hist/acc; set_directive_pipeline hist/init; set_directive_pipeline hist/out`
- haiku/medium / Histogram / rv_trace：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium / FFT / hls：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium / FFT / rv_trace：延遲 909，util 0.6，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out`
- haiku/medium / Stencil / hls：延遲 1958，util 0.7，`set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_loop_flatten stencil/load_r`
- haiku/medium / Stencil / rv_trace：延遲 1958，util 0.7，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_pipeline -II 1 stencil/load_c`
- haiku/medium / FIR / hls：延遲 265，util 0.7，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_pipeline fir/samp -II 1`
- haiku/medium / FIR / rv_trace：延遲 265，util 0.7，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_pipeline -II 1 fir/samp`
- haiku/medium / CNN 加速器 / hls：延遲 792，util 0.55，`set_directive_pipeline edgecls/conv1_col; set_directive_pipeline edgecls/conv2_col; set_directive_pipeline edgecls/fc_c; set_directive_array_partition -type complete edgecls W1; set_directive_array_partition -type complete edgecls W2; set_directive_array_partition -type complete edgecls f1 -dim 1; set_directive_array_partition -type cyclic -factor 8 edgecls img; set_directive_array_partition -type complete edgecls f2 -dim 1; set_directive_array_partition -type complete edgecls WF -dim 2`
- haiku/medium / CNN 加速器 / rv_trace：延遲 926，util 0.55，`set_directive_pipeline edgecls/conv1_col; set_directive_pipeline edgecls/conv2_col; set_directive_unroll edgecls/conv1_k; set_directive_unroll edgecls/conv2_k; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 1 edgecls W1; set_directive_array_partition -type complete -dim 1 edgecls W2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img; set_directive_pipeline edgecls/fc_row; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls WF`
- haiku/medium/explore / GEMM / hls：延遲 264，util 0.7，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/explore / GEMM / rv_trace：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type complete -dim 2 gemm C`
- haiku/medium/explore / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/explore / Histogram / rv_trace：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out; set_directive_pipeline -II 1 hist/acc`
- haiku/medium/explore / FFT / hls：延遲 910，util 0.6，`set_directive_pipeline -II 2 fft/bfly; set_directive_pipeline fft/bitrev; set_directive_pipeline fft/out; set_directive_array_partition -type cyclic -factor 4 fft re`
- haiku/medium/explore / FFT / rv_trace：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out`
- haiku/medium/explore / Stencil / hls：延遲 461，util 0.55，`set_directive_pipeline stencil/load_c; set_directive_unroll stencil/load_c -factor 8; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in; set_directive_pipeline stencil/col; set_directive_unroll stencil/col -factor 3; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out`
- haiku/medium/explore / Stencil / rv_trace：延遲 995，util 0.7，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in`
- haiku/medium/explore / FIR / hls：延遲 73，util 0.55，`set_directive_pipeline -II 1 fir/samp; set_directive_unroll fir/mac; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll -factor 4 fir/samp; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/explore / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/explore / CNN 加速器 / hls：延遲 None，util None，`（無）`
- haiku/medium/explore / CNN 加速器 / rv_trace：延遲 490，util 0.55，`set_directive_pipeline -II 4 edgecls/conv1_row; set_directive_pipeline edgecls/conv2_col; set_directive_pipeline edgecls/fc_c; set_directive_unroll edgecls/fc_row; set_directive_unroll edgecls/fc_col; set_directive_array_partition -type cyclic -factor 16 edgecls img; set_directive_array_partition -type cyclic -factor 18 -dim 2 edgecls WF; set_directive_array_partition -type complete edgecls f2`
- haiku/medium/grpA / GEMM / hls：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type complete -dim 2 gemm C`
- haiku/medium/grpA / GEMM / hls：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type complete -dim 2 gemm C`
- haiku/medium/grpA / GEMM / hls：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/grpA / GEMM / hls：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type complete -dim 2 gemm C`
- haiku/medium/grpA / GEMM / hls：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type complete -dim 2 gemm C`
- haiku/medium/grpA / Histogram / hls：延遲 332，util 0.7，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpA / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline hist/init; set_directive_pipeline hist/out`
- haiku/medium/grpA / FFT / hls：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpA / FFT / hls：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpA / Stencil / hls：延遲 740，util 0.6，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 4 stencil/load_c; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil out`
- haiku/medium/grpA / Stencil / hls：延遲 589，util 0.55，`set_directive_unroll -factor 3 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 4 stencil/load_c; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 5 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out`
- haiku/medium/grpA / Stencil / hls：延遲 1437，util 0.7，`set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_pipeline -II 1 stencil/load_r`
- haiku/medium/grpA / Stencil / hls：延遲 1958，util 0.7，`set_directive_array_partition -type complete stencil filt; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_pipeline stencil/col; set_directive_pipeline stencil/load_c`
- haiku/medium/grpA / Stencil / hls：延遲 445，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 3 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 8 stencil/load_c; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out`
- haiku/medium/grpA / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline fir/samp -II 1`
- haiku/medium/grpA / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpA / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_pipeline fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline fir/samp`
- haiku/medium/grpA / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_pipeline -II 1 fir/samp; set_directive_unroll -factor 4 fir/samp`
- haiku/medium/grpA / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/shift_loop; set_directive_unroll fir/mac; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline fir/samp`
- haiku/medium/grpA / CNN 加速器 / hls：延遲 785，util 0.7，`set_directive_pipeline edgecls/conv1_col; set_directive_pipeline edgecls/conv2_col; set_directive_pipeline edgecls/fc_c; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls f2; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type cyclic -factor 8 edgecls img`
- haiku/medium/grpA / CNN 加速器 / hls：延遲 7826，util 0.55，`set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2`
- haiku/medium/grpA / CNN 加速器 / hls：延遲 424，util 0.55，`set_directive_unroll -factor 3 edgecls/conv1_col; set_directive_pipeline edgecls/conv1_col; set_directive_pipeline edgecls/conv2_col; set_directive_array_partition -type cyclic -factor 16 edgecls img; set_directive_pipeline edgecls/fc_c; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type complete -dim 2 edgecls WF`
- haiku/medium/grpA / CNN 加速器 / hls：延遲 605，util 0.55，`set_directive_unroll -factor 3 edgecls/conv1_col; set_directive_pipeline -II 2 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img`
- haiku/medium/grpA / CNN 加速器 / hls：延遲 256091，util 0.7，`（無）`
- haiku/medium/grpB / GEMM / rv_trace：延遲 264，util 0.7，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/grpB / GEMM / rv_trace：延遲 264，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/grpB / GEMM / rv_trace：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpB / GEMM / rv_trace：延遲 72，util 0.55，`set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C; set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col`
- haiku/medium/grpB / GEMM / rv_trace：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpB / Histogram / rv_trace：延遲 588，util 0.7，`set_directive_pipeline -II 1 hist/acc; set_directive_array_partition -type cyclic -factor 4 hist local; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpB / Histogram / rv_trace：延遲 316，util 0.55，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/acc; set_directive_unroll -factor 2 hist/out; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpB / FFT / rv_trace：延遲 877，util 0.6，`set_directive_pipeline -II 2 fft/bfly; set_directive_array_partition -type complete fft W_RE; set_directive_array_partition -type complete fft W_IM; set_directive_unroll -factor 2 fft/bitrev; set_directive_pipeline -II 1 fft/bitrev; set_directive_unroll -factor 2 fft/out; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpB / FFT / rv_trace：延遲 910，util 0.6，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out; set_directive_array_partition -type cyclic -factor 4 fft re`
- haiku/medium/grpB / Stencil / rv_trace：延遲 461，util 0.55，`set_directive_unroll -factor 3 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 8 stencil/load_c; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out`
- haiku/medium/grpB / Stencil / rv_trace：延遲 740，util 0.6，`set_directive_pipeline stencil/col; set_directive_unroll stencil/col -factor 2; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in; set_directive_pipeline stencil/load_c; set_directive_unroll stencil/load_c -factor 4; set_directive_loop_flatten stencil/load_r`
- haiku/medium/grpB / Stencil / rv_trace：延遲 1189，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 4 stencil/load_c; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in`
- haiku/medium/grpB / Stencil / rv_trace：延遲 611，util 0.6，`set_directive_unroll -factor 2 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_array_partition -type complete stencil filt; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 8 stencil/load_c; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in`
- haiku/medium/grpB / Stencil / rv_trace：延遲 995，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_unroll stencil/kr; set_directive_unroll stencil/kc; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c`
- haiku/medium/grpB / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll -factor 4 fir/samp; set_directive_unroll fir/shift_loop; set_directive_unroll fir/mac; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpB / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic fir x -factor 4; set_directive_array_partition -type cyclic fir y -factor 4; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline fir/samp`
- haiku/medium/grpB / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpB / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/mac; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpB / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_unroll fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpB / CNN 加速器 / rv_trace：延遲 782，util 0.55，`set_directive_pipeline edgecls/conv1_col; set_directive_pipeline edgecls/conv2_col; set_directive_pipeline edgecls/fc_c; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img`
- haiku/medium/grpB / CNN 加速器 / rv_trace：延遲 2375，util 0.55，`set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img; set_directive_pipeline -II 3 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_col`
- haiku/medium/grpB / CNN 加速器 / rv_trace：延遲 913，util 0.55，`set_directive_pipeline edgecls/conv1_col; set_directive_unroll edgecls/pool1; set_directive_unroll edgecls/conv1_k; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete edgecls B1; set_directive_pipeline edgecls/conv2_col; set_directive_unroll edgecls/pool2; set_directive_unroll edgecls/conv2_k; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 4 -dim 3 edgecls f1; set_directive_pipeline edgecls/fc_row; set_directive_unroll edgecls/fc_col; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 8 edgecls img`
- haiku/medium/grpB / CNN 加速器 / rv_trace：延遲 786，util 0.55，`set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type complete -dim 2 edgecls f2; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img`
- haiku/medium/grpB / CNN 加速器 / rv_trace：延遲 480，util 0.55，`set_directive_pipeline edgecls/conv1_row; set_directive_pipeline edgecls/conv2_col; set_directive_pipeline edgecls/fc_out; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img; set_directive_array_partition -type complete -dim 0 edgecls W1; set_directive_array_partition -type complete -dim 0 edgecls W2; set_directive_array_partition -type complete -dim 0 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type complete -dim 0 edgecls WF`
- haiku/medium/grpC / GEMM / hls：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll gemm/prod; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpC / GEMM / hls：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 16 gemm/prod; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B`
- haiku/medium/grpC / GEMM / hls：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/prod; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/grpC / GEMM / hls：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpC / GEMM / hls：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpC / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpC / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpC / FFT / hls：延遲 909，util 0.6，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpC / FFT / hls：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpC / Stencil / hls：延遲 1958，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil buf; set_directive_array_partition -type complete stencil filt`
- haiku/medium/grpC / Stencil / hls：延遲 1448，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in`
- haiku/medium/grpC / Stencil / hls：延遲 1510，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil buf; set_directive_unroll -factor 2 stencil/col`
- haiku/medium/grpC / Stencil / hls：延遲 998，util 0.55，`set_directive_unroll -factor 2 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil buf`
- haiku/medium/grpC / Stencil / hls：延遲 995，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c`
- haiku/medium/grpC / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll fir/mac; set_directive_pipeline -II 1 fir/shift_loop; set_directive_pipeline -II 1 fir/samp; set_directive_unroll -factor 4 fir/samp`
- haiku/medium/grpC / FIR / hls：延遲 265，util 0.65，`set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c`
- haiku/medium/grpC / FIR / hls：延遲 265，util 0.65，`set_directive_unroll fir/mac; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/shift_loop; set_directive_pipeline -II 1 fir/samp`
- haiku/medium/grpC / FIR / hls：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_pipeline -II 1 fir/mac; set_directive_pipeline -II 1 fir/shift_loop; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpC / FIR / hls：延遲 73，util 0.55，`set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll -factor 4 fir/samp; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpC / CNN 加速器 / hls：延遲 2979，util 0.55，`set_directive_unroll edgecls/conv1_k; set_directive_unroll edgecls/conv2_k; set_directive_pipeline -II 1 edgecls/pool1; set_directive_array_partition -type cyclic -factor 9 edgecls img; set_directive_unroll edgecls/fc_col; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls WF; set_directive_unroll edgecls/pool2; set_directive_pipeline -II 4 edgecls/conv2_col`
- haiku/medium/grpC / CNN 加速器 / hls：延遲 3620，util 0.65，`set_directive_pipeline -II 1 edgecls/conv2_k; set_directive_pipeline -II 1 edgecls/conv1_k; set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 1 edgecls/pool1; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_pipeline -II 2 edgecls/conv1_col`
- haiku/medium/grpC / CNN 加速器 / hls：延遲 1213，util 0.55，`set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type cyclic -factor 18 -dim 2 edgecls WF; set_directive_pipeline -II 1 edgecls/pool2; set_directive_array_partition -type complete -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2`
- haiku/medium/grpC / CNN 加速器 / hls：延遲 25118，util 0.65，`set_directive_pipeline -II 1 edgecls/conv1_k; set_directive_pipeline -II 1 edgecls/conv2_ic`
- haiku/medium/grpC / CNN 加速器 / hls：延遲 2851，util 0.65，`set_directive_pipeline -II 1 edgecls/conv1_k; set_directive_pipeline -II 1 edgecls/pool1; set_directive_pipeline -II 1 edgecls/fc_col; set_directive_pipeline -II 2 edgecls/conv1_col; set_directive_unroll -factor 2 edgecls/conv2_ic; set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 2 -dim 2 edgecls W2; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls f1; set_directive_array_partition -type cyclic -factor 3 -dim 3 edgecls f1; set_directive_array_partition -type cyclic -factor 2 -dim 1 edgecls f1; set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img`
- haiku/medium/grpD / GEMM / rv_trace：延遲 72，util 0.55，`set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpD / GEMM / rv_trace：延遲 72，util 0.55，`set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpD / GEMM / rv_trace：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B; set_directive_unroll gemm/prod`
- haiku/medium/grpD / GEMM / rv_trace：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- haiku/medium/grpD / GEMM / rv_trace：延遲 32，util 0.55，`set_directive_pipeline -II 1 gemm/row; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type complete gemm B; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm C`
- haiku/medium/grpD / Histogram / rv_trace：延遲 587，util 0.65，`set_directive_pipeline -II 1 hist/acc; set_directive_array_partition -type cyclic -factor 2 hist local; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpD / Histogram / rv_trace：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpD / FFT / rv_trace：延遲 909，util 0.65，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpD / FFT / rv_trace：延遲 877，util 0.65，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out; set_directive_unroll -factor 2 fft/out`
- haiku/medium/grpD / Stencil / rv_trace：延遲 588，util 0.55，`set_directive_unroll -factor 3 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 4 stencil/load_c; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil out`
- haiku/medium/grpD / Stencil / rv_trace：延遲 589，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 3 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 5 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 4 stencil/load_c; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in`
- haiku/medium/grpD / Stencil / rv_trace：延遲 611，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 8 stencil/load_c; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in`
- haiku/medium/grpD / Stencil / rv_trace：延遲 611，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil in; set_directive_unroll -factor 8 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil out`
- haiku/medium/grpD / Stencil / rv_trace：延遲 740，util 0.65，`set_directive_unroll -factor 2 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil buf; set_directive_unroll -factor 4 stencil/load_c; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in`
- haiku/medium/grpD / FIR / rv_trace：延遲 73，util 0.55，`set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_unroll -factor 4 fir/samp`
- haiku/medium/grpD / FIR / rv_trace：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpD / FIR / rv_trace：延遲 73，util 0.55，`set_directive_pipeline -II 1 fir/samp; set_directive_unroll -factor 4 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpD / FIR / rv_trace：延遲 73，util 0.55，`set_directive_pipeline -II 1 fir/samp; set_directive_unroll -factor 4 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpD / FIR / rv_trace：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpD / CNN 加速器 / rv_trace：延遲 4158，util 0.55，`set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls f1; set_directive_array_partition -type cyclic -factor 3 -dim 3 edgecls f1; set_directive_pipeline -II 3 edgecls/conv1_col; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type cyclic -factor 8 edgecls img; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls WF`
- haiku/medium/grpD / CNN 加速器 / rv_trace：延遲 4701，util 0.65，`set_directive_pipeline -II 1 edgecls/pool1; set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_array_partition -type complete -dim 2 edgecls WF`
- haiku/medium/grpD / CNN 加速器 / rv_trace：延遲 9032，util 0.65，`set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 3 edgecls/pool1; set_directive_array_partition -type cyclic -factor 12 edgecls img; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_array_partition -type cyclic -factor 3 -dim 2 edgecls WF`
- haiku/medium/grpD / CNN 加速器 / rv_trace：延遲 7846，util 0.55，`set_directive_unroll edgecls/conv1_k; set_directive_unroll edgecls/pool1; set_directive_pipeline -II 4 edgecls/conv1_col; set_directive_unroll edgecls/conv2_k; set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- haiku/medium/grpD / CNN 加速器 / rv_trace：延遲 4571，util 0.65，`set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 1 edgecls/pool1; set_directive_array_partition -type cyclic -factor 8 edgecls img; set_directive_pipeline -II 1 edgecls/fc_c`
- haiku/medium/grpE / GEMM / rv：延遲 72，util 0.55，`set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpE / GEMM / rv：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_unroll gemm/prod; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpE / GEMM / rv：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpE / GEMM / rv：延遲 72，util 0.55，`set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- haiku/medium/grpE / GEMM / rv：延遲 136，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 2 gemm/col; set_directive_unroll -factor 16 gemm/prod; set_directive_array_partition -type cyclic -factor 16 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 16 -dim 1 gemm B`
- haiku/medium/grpE / Histogram / rv：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpE / Histogram / rv：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/out`
- haiku/medium/grpE / FFT / rv：延遲 909，util 0.65，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpE / FFT / rv：延遲 909，util 0.55，`set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out`
- haiku/medium/grpE / Stencil / rv：延遲 845，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 3 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 5 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in`
- haiku/medium/grpE / Stencil / rv：延遲 740，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 4 stencil/load_c; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in`
- haiku/medium/grpE / Stencil / rv：延遲 845，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 3 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out`
- haiku/medium/grpE / Stencil / rv：延遲 845，util 0.55，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 3 stencil/col; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil out; set_directive_pipeline -II 1 stencil/load_c; set_directive_unroll -factor 2 stencil/load_c; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil in`
- haiku/medium/grpE / Stencil / rv：延遲 1508，util 0.65，`set_directive_pipeline -II 1 stencil/col; set_directive_unroll -factor 2 stencil/col; set_directive_pipeline -II 1 stencil/load_c; set_directive_array_partition -type complete stencil filt; set_directive_array_partition -type cyclic -factor 6 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf`
- haiku/medium/grpE / FIR / rv：延遲 265，util 0.65，`set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c`
- haiku/medium/grpE / FIR / rv：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpE / FIR / rv：延遲 73，util 0.55，`set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y; set_directive_pipeline -II 1 fir/mac; set_directive_pipeline -II 1 fir/shift_loop; set_directive_pipeline -II 1 fir/samp; set_directive_unroll -factor 4 fir/samp`
- haiku/medium/grpE / FIR / rv：延遲 2305，util 0.55，`set_directive_unroll fir/shift_loop; set_directive_unroll fir/mac; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c`
- haiku/medium/grpE / FIR / rv：延遲 73，util 0.55，`set_directive_unroll fir/mac; set_directive_array_partition -type complete fir shift; set_directive_array_partition -type complete fir c; set_directive_unroll fir/shift_loop; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type cyclic -factor 4 fir x; set_directive_array_partition -type cyclic -factor 4 fir y`
- haiku/medium/grpE / CNN 加速器 / rv：延遲 5636，util 0.55，`set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 5 edgecls/conv1_col; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img; set_directive_pipeline -II 1 edgecls/fc_col`
- haiku/medium/grpE / CNN 加速器 / rv：延遲 1070，util 0.55，`set_directive_pipeline -II 2 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/fc_row; set_directive_array_partition -type complete edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- haiku/medium/grpE / CNN 加速器 / rv：延遲 1896，util 0.55，`set_directive_pipeline -II 5 edgecls/conv2_col; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls W2; set_directive_pipeline -II 2 edgecls/conv1_col; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type complete -dim 2 edgecls WF`
- haiku/medium/grpE / CNN 加速器 / rv：延遲 783，util 0.55，`set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_array_partition -type cyclic -factor 16 edgecls img; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type cyclic -factor 18 -dim 2 edgecls WF`
- haiku/medium/grpE / CNN 加速器 / rv：延遲 734，util 0.55，`set_directive_pipeline -II 1 edgecls/pool1; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_out; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type cyclic -factor 4 -dim 2 edgecls f1; set_directive_array_partition -type cyclic -factor 4 -dim 3 edgecls f1; set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img; set_directive_array_partition -type cyclic -factor 4 -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 1 edgecls f2`
- sonnet / GEMM / hls：延遲 264，util 0.7，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- sonnet / GEMM / rv_trace：延遲 1032，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm B`
- sonnet / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/out`
- sonnet / Histogram / rv_trace：延遲 587，util 0.7，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/out; set_directive_array_partition -type cyclic -factor 2 hist local`
- sonnet / FFT / hls：延遲 909，util 0.7，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out; set_directive_array_partition -type cyclic -factor 2 fft re`
- sonnet / FFT / rv_trace：延遲 909，util 0.7，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft re`
- sonnet / Stencil / hls：延遲 1958，util 0.6，`set_directive_pipeline -II 1 stencil/load_c; set_directive_pipeline stencil/col; set_directive_array_partition -type cyclic -factor 4 -dim 1 stencil buf; set_directive_array_partition -type complete stencil filt`
- sonnet / Stencil / rv_trace：延遲 1942，util 0.75，`set_directive_pipeline -II 1 stencil/load_c; set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type cyclic -factor 4 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil buf; set_directive_array_partition -type complete stencil filt`
- sonnet / FIR / hls：延遲 265，util 0.65，`set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type complete -dim 1 fir c; set_directive_pipeline -II 1 fir/samp`
- sonnet / FIR / rv_trace：延遲 265，util 0.7，`set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type complete -dim 1 fir c; set_directive_pipeline -II 1 fir/samp`
- sonnet / CNN 加速器 / hls：延遲 1736，util 0.58，`set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/pool2; set_directive_pipeline -II 1 edgecls/fc_col; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type complete -dim 2 edgecls W2`
- sonnet / CNN 加速器 / rv_trace：延遲 1297，util 0.55，`set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_col; set_directive_array_partition -type cyclic -factor 8 -dim 1 edgecls img`
- sonnet/explore / GEMM / hls：延遲 72，util 0.55，`set_directive_pipeline -II 1 gemm/col; set_directive_unroll -factor 4 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- sonnet/explore / GEMM / rv_trace：延遲 73，util 0.55，`set_directive_unroll -factor 4 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_reshape -type complete -dim 2 gemm A; set_directive_array_reshape -type cyclic -factor 2 -dim 2 gemm B; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm C`
- sonnet/explore / Histogram / hls：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/out`
- sonnet/explore / Histogram / rv_trace：延遲 332，util 0.55，`set_directive_pipeline -II 1 hist/init; set_directive_pipeline -II 1 hist/acc; set_directive_pipeline -II 1 hist/out`
- sonnet/explore / FFT / hls：延遲 909，util 0.65，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_pipeline -II 1 fft/out; set_directive_array_partition -type cyclic -factor 2 fft re`
- sonnet/explore / FFT / rv_trace：延遲 877，util 0.6，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/out; set_directive_pipeline -II 1 fft/bfly; set_directive_array_partition -type cyclic -factor 2 fft re; set_directive_unroll -factor 2 fft/bitrev; set_directive_unroll -factor 2 fft/out; set_directive_array_partition -type cyclic -factor 2 fft in_re; set_directive_array_partition -type cyclic -factor 2 fft in_im; set_directive_array_partition -type cyclic -factor 2 fft out_re; set_directive_array_partition -type cyclic -factor 2 fft out_im`
- sonnet/explore / Stencil / hls：延遲 None，util None，`（無）`
- sonnet/explore / Stencil / rv_trace：延遲 None，util None，`（無）`
- sonnet/explore / FIR / hls：延遲 73，util 0.55，`set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- sonnet/explore / FIR / rv_trace：延遲 73，util 0.55，`set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp`
- sonnet/explore / CNN 加速器 / hls：延遲 None，util None，`（無）`
- sonnet/explore / CNN 加速器 / rv_trace：延遲 784，util 0.55，`set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_c; set_directive_array_partition -type cyclic -factor 16 -dim 1 edgecls img; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type complete -dim 2 edgecls WF`
- search/greedy / GEMM / hls：延遲 1033，util 0.65，`set_directive_unroll -factor 4 gemm/prod; set_directive_pipeline -II 1 gemm/prod; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm B`
- search/greedy / GEMM / rv：延遲 3137，util 0.65，`set_directive_unroll -factor 2 gemm/row; set_directive_unroll gemm/col; set_directive_pipeline -II 1 gemm/prod; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm A; set_directive_array_partition -type complete -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm C; set_directive_array_partition -type complete -dim 2 gemm C`
- search/greedy / Histogram / hls：延遲 1123，util 0.65，`（無）`
- search/greedy / Histogram / rv：延遲 1123，util 0.65，`（無）`
- search/greedy / FFT / hls：延遲 1807，util 0.65，`（無）`
- search/greedy / FFT / rv：延遲 970，util 0.65，`set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly`
- search/greedy / Stencil / hls：延遲 4831，util 0.55，`set_directive_pipeline -II 1 stencil/kr; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil buf; set_directive_array_partition -type complete -dim 2 stencil filt`
- search/greedy / Stencil / rv：延遲 4831，util 0.55，`set_directive_pipeline -II 1 stencil/kr; set_directive_array_partition -type cyclic -factor 3 -dim 2 stencil buf; set_directive_array_partition -type complete -dim 2 stencil filt`
- search/greedy / FIR / hls：延遲 7522，util 0.65，`set_directive_unroll -factor 4 fir/samp; set_directive_unroll -factor 4 fir/shift_loop; set_directive_pipeline -II 1 fir/shift_loop; set_directive_unroll -factor 4 fir/mac; set_directive_pipeline -II 1 fir/mac; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir c; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y`
- search/greedy / FIR / rv：延遲 9378，util 0.55，`set_directive_unroll -factor 2 fir/samp; set_directive_unroll -factor 4 fir/shift_loop; set_directive_pipeline -II 1 fir/shift_loop; set_directive_unroll -factor 2 fir/mac; set_directive_pipeline -II 1 fir/mac; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir c; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir y`
- search/greedy / CNN 加速器 / hls：延遲 43549，util 0.65，`set_directive_pipeline -II 1 edgecls/conv1_k; set_directive_pipeline -II 1 edgecls/conv2_k`
- search/greedy / CNN 加速器 / rv：延遲 43549，util 0.65，`set_directive_pipeline -II 1 edgecls/conv1_k; set_directive_pipeline -II 1 edgecls/conv2_k`
- search/random/s0 / GEMM / hls：延遲 2193，util 0.65，`set_directive_unroll -factor 4 gemm/row; set_directive_unroll -factor 2 gemm/prod; set_directive_pipeline -II 1 gemm/prod; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm C`
- search/random/s0 / GEMM / rv：延遲 2193，util 0.55，`set_directive_unroll -factor 4 gemm/row; set_directive_unroll -factor 2 gemm/prod; set_directive_pipeline -II 1 gemm/prod; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm C`
- search/random/s0 / Histogram / hls：延遲 547，util 0.65，`set_directive_unroll -factor 2 hist/init; set_directive_pipeline -II 1 hist/init; set_directive_unroll -factor 4 hist/acc; set_directive_pipeline -II 1 hist/acc; set_directive_unroll -factor 4 hist/out; set_directive_pipeline -II 1 hist/out; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist h; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist in; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist local`
- search/random/s0 / Histogram / rv：延遲 547，util 0.65，`set_directive_unroll -factor 2 hist/init; set_directive_pipeline -II 1 hist/init; set_directive_unroll -factor 4 hist/acc; set_directive_pipeline -II 1 hist/acc; set_directive_unroll -factor 4 hist/out; set_directive_pipeline -II 1 hist/out; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist h; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist in; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist local`
- search/random/s0 / FFT / hls：延遲 878，util 0.65，`set_directive_unroll -factor 8 fft/bitrev; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_unroll -factor 16 fft/out; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft REV; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft in_im; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft in_re; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft out_im; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft out_re; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft re`
- search/random/s0 / FFT / rv：延遲 878，util 0.65，`set_directive_unroll -factor 8 fft/bitrev; set_directive_pipeline -II 1 fft/bitrev; set_directive_pipeline -II 1 fft/bfly; set_directive_unroll -factor 16 fft/out; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft REV; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft in_im; set_directive_array_partition -type cyclic -factor 8 -dim 1 fft in_re; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft out_im; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft out_re; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft re`
- search/random/s0 / Stencil / hls：延遲 12826，util 0.65，`set_directive_unroll -factor 8 stencil/load_r; set_directive_unroll -factor 16 stencil/load_c; set_directive_unroll -factor 2 stencil/kr; set_directive_pipeline -II 1 stencil/kr; set_directive_array_partition -type cyclic -factor 8 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 16 -dim 2 stencil buf; set_directive_array_partition -type cyclic -factor 2 -dim 1 stencil filt; set_directive_array_partition -type complete -dim 2 stencil filt; set_directive_array_partition -type cyclic -factor 8 -dim 1 stencil in; set_directive_array_partition -type cyclic -factor 16 -dim 2 stencil in`
- search/random/s0 / Stencil / rv：延遲 1372，util 0.65，`set_directive_pipeline -II 1 stencil/load_r; set_directive_unroll -factor 2 stencil/row; set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type cyclic -factor 6 -dim 1 stencil buf; set_directive_array_partition -type complete -dim 2 stencil buf; set_directive_array_partition -type complete -dim 0 stencil filt; set_directive_array_partition -type complete -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 2 -dim 1 stencil out`
- search/random/s0 / FIR / hls：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y`
- search/random/s0 / FIR / rv：延遲 73，util 0.55，`set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y`
- search/random/s0 / CNN 加速器 / hls：延遲 123422，util 0.65，`set_directive_unroll -factor 2 edgecls/conv1_oc; set_directive_unroll -factor 2 edgecls/pool1; set_directive_pipeline -II 1 edgecls/conv2_col; set_directive_pipeline -II 1 edgecls/fc_out; set_directive_array_partition -type cyclic -factor 2 -dim 1 edgecls B1; set_directive_array_partition -type cyclic -factor 2 -dim 1 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type cyclic -factor 9 -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls f2`
- search/random/s0 / CNN 加速器 / rv：延遲 33023，util 0.55，`set_directive_unroll -factor 8 edgecls/conv1_row; set_directive_unroll -factor 4 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/pool1; set_directive_unroll -factor 2 edgecls/pool2; set_directive_pipeline -II 1 edgecls/conv2_ic; set_directive_pipeline -II 1 edgecls/fc_out; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type cyclic -factor 9 -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- search/random/s1 / GEMM / hls：延遲 264，util 0.65，`set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B`
- search/random/s1 / GEMM / rv：延遲 136，util 0.55，`set_directive_unroll -factor 2 gemm/col; set_directive_pipeline -II 1 gemm/col; set_directive_array_partition -type complete -dim 2 gemm A; set_directive_array_partition -type complete -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm B; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm C`
- search/random/s1 / Histogram / hls：延遲 540，util 0.65，`set_directive_unroll -factor 2 hist/init; set_directive_unroll -factor 2 hist/acc; set_directive_pipeline -II 1 hist/acc; set_directive_unroll -factor 8 hist/out; set_directive_pipeline -II 1 hist/out; set_directive_array_partition -type cyclic -factor 8 -dim 1 hist h; set_directive_array_partition -type cyclic -factor 2 -dim 1 hist in; set_directive_array_partition -type cyclic -factor 8 -dim 1 hist local`
- search/random/s1 / Histogram / rv：延遲 1127，util 0.65，`set_directive_unroll -factor 8 hist/init; set_directive_array_partition -type cyclic -factor 8 -dim 1 hist local`
- search/random/s1 / FFT / hls：延遲 742，util 0.65，`set_directive_pipeline -II 1 fft/bitrev; set_directive_unroll -factor 2 fft/stage; set_directive_unroll -factor 8 fft/bfly; set_directive_pipeline -II 1 fft/bfly; set_directive_unroll -factor 2 fft/out; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft out_im; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft out_re; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft re`
- search/random/s1 / FFT / rv：延遲 742，util 0.65，`set_directive_pipeline -II 1 fft/bitrev; set_directive_unroll -factor 2 fft/stage; set_directive_unroll -factor 8 fft/bfly; set_directive_pipeline -II 1 fft/bfly; set_directive_unroll -factor 2 fft/out; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft out_im; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft out_re; set_directive_array_partition -type cyclic -factor 2 -dim 1 fft re`
- search/random/s1 / Stencil / hls：延遲 29462，util 0.65，`set_directive_unroll -factor 16 stencil/load_r; set_directive_unroll -factor 4 stencil/load_c; set_directive_unroll -factor 2 stencil/col; set_directive_unroll stencil/kc; set_directive_array_partition -type cyclic -factor 16 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_array_partition -type complete -dim 2 stencil filt; set_directive_array_partition -type cyclic -factor 16 -dim 1 stencil in; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil out`
- search/random/s1 / Stencil / rv：延遲 29462，util 0.65，`set_directive_unroll -factor 16 stencil/load_r; set_directive_unroll -factor 4 stencil/load_c; set_directive_unroll -factor 2 stencil/col; set_directive_unroll stencil/kc; set_directive_array_partition -type cyclic -factor 16 -dim 1 stencil buf; set_directive_array_partition -type cyclic -factor 6 -dim 2 stencil buf; set_directive_array_partition -type complete -dim 2 stencil filt; set_directive_array_partition -type cyclic -factor 16 -dim 1 stencil in; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 2 -dim 2 stencil out`
- search/random/s1 / FIR / hls：延遲 137，util 0.65，`set_directive_unroll -factor 2 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir y`
- search/random/s1 / FIR / rv：延遲 137，util 0.65，`set_directive_unroll -factor 2 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 2 -dim 1 fir y`
- search/random/s1 / CNN 加速器 / hls：延遲 48577，util 0.65，`set_directive_pipeline -II 1 edgecls/pool1; set_directive_unroll -factor 4 edgecls/conv2_oc; set_directive_unroll -factor 2 edgecls/conv2_k; set_directive_pipeline -II 1 edgecls/conv2_k; set_directive_unroll edgecls/fc_c; set_directive_unroll edgecls/fc_col; set_directive_array_partition -type cyclic -factor 4 -dim 1 edgecls B2; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type cyclic -factor 4 -dim 1 edgecls W2; set_directive_array_partition -type cyclic -factor 2 -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 24 -dim 2 edgecls WF; set_directive_array_partition -type cyclic -factor 2 -dim 2 edgecls f1; set_directive_array_partition -type cyclic -factor 2 -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 1 edgecls f2; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- search/random/s1 / CNN 加速器 / rv：延遲 48577，util 0.65，`set_directive_pipeline -II 1 edgecls/pool1; set_directive_unroll -factor 4 edgecls/conv2_oc; set_directive_unroll -factor 2 edgecls/conv2_k; set_directive_pipeline -II 1 edgecls/conv2_k; set_directive_unroll edgecls/fc_c; set_directive_unroll edgecls/fc_col; set_directive_array_partition -type cyclic -factor 4 -dim 1 edgecls B2; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type cyclic -factor 4 -dim 1 edgecls W2; set_directive_array_partition -type cyclic -factor 2 -dim 3 edgecls W2; set_directive_array_partition -type cyclic -factor 24 -dim 2 edgecls WF; set_directive_array_partition -type cyclic -factor 2 -dim 2 edgecls f1; set_directive_array_partition -type cyclic -factor 2 -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 1 edgecls f2; set_directive_array_partition -type complete -dim 3 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- search/random/s2 / GEMM / hls：延遲 1033，util 0.65，`set_directive_unroll -factor 4 gemm/prod; set_directive_pipeline -II 1 gemm/prod; set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm B`
- search/random/s2 / GEMM / rv：延遲 10773，util 0.65，`set_directive_unroll -factor 4 gemm/row; set_directive_unroll -factor 2 gemm/prod; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm A; set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm B; set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm C`
- search/random/s2 / Histogram / hls：延遲 1065，util 0.65，`set_directive_pipeline -II 1 hist/init; set_directive_unroll -factor 16 hist/out; set_directive_array_partition -type cyclic -factor 16 -dim 1 hist h; set_directive_array_partition -type cyclic -factor 16 -dim 1 hist local`
- search/random/s2 / Histogram / rv：延遲 871，util 0.65，`set_directive_unroll -factor 2 hist/init; set_directive_pipeline -II 1 hist/init; set_directive_unroll -factor 4 hist/acc; set_directive_unroll -factor 2 hist/out; set_directive_pipeline -II 1 hist/out; set_directive_array_partition -type cyclic -factor 2 -dim 1 hist h; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist in; set_directive_array_partition -type cyclic -factor 4 -dim 1 hist local`
- search/random/s2 / FFT / hls：延遲 2271，util 0.65，`set_directive_unroll -factor 16 fft/bitrev; set_directive_unroll -factor 2 fft/bfly; set_directive_unroll -factor 4 fft/out; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft REV; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft in_im; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft in_re; set_directive_array_partition -type cyclic -factor 4 -dim 1 fft out_im; set_directive_array_partition -type cyclic -factor 4 -dim 1 fft out_re; set_directive_array_partition -type cyclic -factor 16 -dim 1 fft re`
- search/random/s2 / FFT / rv：延遲 2260，util 0.65，`set_directive_unroll -factor 4 fft/stage; set_directive_unroll -factor 2 fft/bfly; set_directive_pipeline -II 1 fft/out`
- search/random/s2 / Stencil / hls：延遲 16586，util 0.65，`set_directive_pipeline -II 1 stencil/load_r; set_directive_unroll -factor 8 stencil/row; set_directive_unroll -factor 4 stencil/col; set_directive_pipeline -II 1 stencil/kc; set_directive_array_partition -type cyclic -factor 8 -dim 1 stencil buf; set_directive_array_partition -type complete -dim 2 stencil buf; set_directive_array_partition -type complete -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 8 -dim 1 stencil out; set_directive_array_partition -type cyclic -factor 4 -dim 2 stencil out`
- search/random/s2 / Stencil / rv：延遲 697，util 0.65，`set_directive_pipeline -II 1 stencil/load_r; set_directive_unroll -factor 8 stencil/col; set_directive_pipeline -II 1 stencil/col; set_directive_array_partition -type cyclic -factor 3 -dim 1 stencil buf; set_directive_array_partition -type complete -dim 2 stencil buf; set_directive_array_partition -type complete -dim 0 stencil filt; set_directive_array_partition -type complete -dim 2 stencil in; set_directive_array_partition -type cyclic -factor 8 -dim 2 stencil out`
- search/random/s2 / FIR / hls：延遲 73，util 0.55，`set_directive_unroll -factor 16 fir/init; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y`
- search/random/s2 / FIR / rv：延遲 73，util 0.55，`set_directive_unroll -factor 16 fir/init; set_directive_unroll -factor 4 fir/samp; set_directive_pipeline -II 1 fir/samp; set_directive_array_partition -type complete -dim 1 fir c; set_directive_array_partition -type complete -dim 1 fir shift; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir x; set_directive_array_partition -type cyclic -factor 4 -dim 1 fir y`
- search/random/s2 / CNN 加速器 / hls：延遲 2607，util 0.65，`set_directive_unroll -factor 2 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_unroll -factor 2 edgecls/pool2; set_directive_pipeline -II 1 edgecls/pool2; set_directive_pipeline -II 1 edgecls/fc_out; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type cyclic -factor 9 -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
- search/random/s2 / CNN 加速器 / rv：延遲 2607，util 0.65，`set_directive_unroll -factor 2 edgecls/conv1_col; set_directive_pipeline -II 1 edgecls/conv1_col; set_directive_unroll -factor 2 edgecls/pool2; set_directive_pipeline -II 1 edgecls/pool2; set_directive_pipeline -II 1 edgecls/fc_out; set_directive_array_partition -type complete -dim 2 edgecls W1; set_directive_array_partition -type complete -dim 2 edgecls W2; set_directive_array_partition -type complete -dim 3 edgecls W2; set_directive_array_partition -type complete -dim 2 edgecls WF; set_directive_array_partition -type complete -dim 1 edgecls f1; set_directive_array_partition -type cyclic -factor 9 -dim 2 edgecls f1; set_directive_array_partition -type complete -dim 3 edgecls f1; set_directive_array_partition -type complete -dim 0 edgecls f2; set_directive_array_partition -type cyclic -factor 9 -dim 1 edgecls img`
