# 熱點溯源驗證（真實使用率圖）

| 設定 | 版本 | 追溯到 C 的比例 | 前三個位置 | 主要模組 |
|---|---|---|---|---|
| gemm_pcol_full_u75 | 攤平（dataset） | 70% | array A (第 6 行 46%); array B (第 6 行 24%); line 14 (第 14 行 0%) | (top) 100% |
| gemm_pcol_full_u75 | 保留階層 HIER=1 | 72% | array A (第 6 行 46%); array B (第 6 行 25%); line 14 (第 14 行 1%) | mac_muladd_16s_16s_32s_32_4_1_U10/gemm_mac_muladd_16s_16s_32s_32_4_1_DSP48_0_U 36%, mul_16s_16s_32_1_1_U3 36% |
| gemm_u4_cyc4_u75 | 攤平（dataset） | 69% | array A (第 6 行 44%); array B (第 6 行 24%); line 15 (第 15 行 0%) | (top) 100% |
| gemm_u4_cyc4_u75 | 保留階層 HIER=1 | 73% | array A (第 6 行 45%); array B (第 6 行 27%); array C (第 6 行 0%) | mul_16s_16s_32_1_1_U1 66%, mac_muladd_16s_16s_32s_32_4_1_U4/gemm_mac_muladd_16s_16s_32s_32_4_1_DSP48_0_U 16% |
| hist_full_u75 | 攤平（dataset） | 21% | array local (第 7 行 20%); array h (第 6 行 1%); line 13 (第 13 行 0%) | (top) 100% |
| hist_full_u75 | 保留階層 HIER=1 | 20% | array local (第 7 行 18%); array h (第 6 行 1%); line 13 (第 13 行 0%) | (top) 60%, sparsemux_65_5_32_1_1_U1 20% |
| hist_pipe_cyc4_u75 | 攤平（dataset） | 19% | array local (第 7 行 11%); loop acc (第 12 行 7%); array h (第 6 行 1%) | (top) 100% |
| hist_pipe_cyc4_u75 | 保留階層 HIER=1 | 65% | loop acc (第 12 行 50%); array local (第 7 行 12%); array h (第 6 行 2%) | grp_hist_Pipeline_acc_fu_179/sparsemux_9_2_32_1_1_U1 28%, sparsemux_9_2_32_1_1_U8 25% |
| fft_pipe_full_u75 | 攤平（dataset） | 18% | loop stage (第 20 行 15%); array re (第 13 行 2%); array in_im (第 12 行 1%) | (top) 100% |
| fft_pipe_full_u75 | 保留階層 HIER=1 | 88% | loop stage (第 20 行 84%); array re (第 13 行 2%); array in_re (第 12 行 1%) | grp_fft_Pipeline_stage_bfly_fu_1283 57%, (top) 13% |
| stencil_pcol_full2_u75 | 攤平（dataset） | 22% | array buf (第 9 行 21%); loop row (第 17 行 1%); line 17 (第 17 行 0%) | (top) 100% |
| stencil_pcol_full2_u75 | 保留階層 HIER=1 | 46% | loop row (第 17 行 39%); array buf (第 9 行 6%); line 17 (第 17 行 1%) | grp_stencil_Pipeline_row_col_fu_1772 2%, grp_stencil_Pipeline_row_col_fu_1772/sparsemux_61_5_16_1_1_U105 2% |
| fir_psamp_full_u75 | 攤平（dataset） | 6% | line 20 (第 20 行 2%); array c (第 6 行 2%); line 12 (第 12 行 1%) | (top) 100% |
| fir_psamp_full_u75 | 保留階層 HIER=1 | 6% | array c (第 6 行 2%); line 20 (第 20 行 1%); line 12 (第 12 行 1%) | mul_32s_16s_32_2_1_U13 33%, (top) 25% |
| edgecls_pipe_pool_full_u75 | 攤平（dataset） | 18% | loop conv2_oc (第 34 行 8%); array f1 (第 6 行 5%); loop fc_out (第 61 行 2%) | (top) 100% |
| edgecls_pipe_pool_full_u75 | 保留階層 HIER=1 | 82% | loop conv2_oc (第 34 行 73%); line 42 (第 42 行 4%); array f1 (第 6 行 3%) | f1_14_U 8%, grp_edgecls_Pipeline_conv2_oc_conv2_row_conv2_col_pool2_fu_987/mac_muladd_8ns_8s_10s_16_4_1_U134/edgecls_mac_muladd_8ns_8s_10s_16_4_1_DSP48_0_U 7% |
