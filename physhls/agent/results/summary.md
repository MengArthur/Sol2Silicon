## Agent × information level

| agent | level | n | success | regret_mean | optimal | evals | routes | cost | blind | tok_in | tok_out |
|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-code | hls | 18 | 17/18 | 0.081 | 15 | 5.56 | 1.5 | 13.06 | 2 | 63773 | 2610 |
| claude-code | rv | 18 | 18/18 | 0.075 | 14 | 5.83 | 1.61 | 13.89 | 3 | 91417 | 3063 |
| claude-code | rv_trace | 18 | 18/18 | 0.054 | 17 | 5.56 | 1.5 | 13.06 | 2 | 93488 | 3173 |
| claude-code | rv_trace+compact+rag+skill | 18 | 18/18 | 0.371 | 10 | 4.94 | 1.17 | 10.78 | 2 | 64210 | 2513 |
| claude-code | rv_trace+compact+rag2+skill2 | 18 | 18/18 | 0.072 | 14 | 7.56 | 1.33 | 14.22 | 2 | 58355 | 2540 |
| claude-code | rv_trace+compact+skill3 | 18 | 18/18 | 0.064 | 16 | 7.94 | 1.33 | 14.61 | 1 | 58527 | 2638 |
| claude-code | rv_trace+compact+skill4 | 18 | 18/18 | 0.01 | 17 | 8 | 1.33 | 14.67 | 1 | 58135 | 2674 |
| claude-code-haiku-medium | hls | 18 | 16/18 | 0.114 | 13 | 6.56 | 2.06 | 16.83 | 3 | 117432 | 5144 |
| claude-code-haiku-medium | hls+compact+rag+skill | 18 | 18/18 | 8.682 | 4 | 4.83 | 1.56 | 12.61 | 2 | 94506 | 4833 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | 18 | 17/18 | 0.099 | 13 | 6.39 | 1.44 | 13.61 | 2 | 74570 | 3723 |
| claude-code-haiku-medium | hls+compact+skill3 | 18 | 15/18 | 0.13 | 11 | 8 | 1 | 13 | 7 | 74357 | 5065 |
| claude-code-haiku-medium | hls+compact+skill4 | 18 | 17/18 | 0.01 | 16 | 8 | 1.61 | 16.06 | 3 | 81508 | 3541 |
| claude-code-haiku-medium | rv | 18 | 18/18 | 0.152 | 15 | 6.28 | 1.67 | 14.61 | 2 | 121093 | 4943 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | 18 | 18/18 | 0.153 | 12 | 6.56 | 1.33 | 13.22 | 2 | 78622 | 3899 |
| claude-code-haiku-medium | rv_trace | 18 | 18/18 | 0.213 | 12 | 6.61 | 1.67 | 14.94 | 2 | 140050 | 5050 |
| claude-code-haiku-medium | rv_trace+compact | 18 | 18/18 | 0.114 | 14 | 7.06 | 1.78 | 15.94 | 3 | 109063 | 4832 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | 18 | 18/18 | 5.763 | 2 | 6 | 1.22 | 12.11 | 2 | 110959 | 4915 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | 18 | 18/18 | 0.168 | 12 | 6.72 | 1.33 | 13.39 | 2 | 77792 | 3904 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | 18 | 18/18 | 0.533 | 11 | 7.94 | 1 | 12.94 | 3 | 66545 | 4661 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | 18 | 18/18 | 0.073 | 15 | 8 | 1.44 | 15.22 | 1 | 77058 | 3818 |
| claude-code-haiku-medium | rv_trace+rag | 18 | 18/18 | 0.583 | 10 | 6 | 1.56 | 13.78 | 2 | 141028 | 5588 |
| claude-code-haiku-medium | rv_trace+rag2 | 18 | 18/18 | 0.929 | 9 | 5.83 | 1.5 | 13.33 | 2 | 136924 | 5164 |
| claude-code-haiku-medium | rv_trace+skill | 18 | 18/18 | 6.222 | 3 | 5 | 1.28 | 11.39 | 3 | 125142 | 5373 |
| claude-code-haiku-medium | rv_trace+skill2 | 18 | 18/18 | 0.173 | 12 | 5.67 | 1.33 | 12.33 | 2 | 96896 | 4567 |
| claude-code-haiku-medium | rv_trace+skill3 | 18 | 18/18 | 0.197 | 11 | 7.83 | 1 | 12.83 | 4 | 100003 | 5441 |
| claude-code-haiku-medium | rv_trace+skill4 | 18 | 18/18 | 0.178 | 12 | 7.39 | 1.39 | 14.33 | 1 | 101696 | 4204 |
| hls_greedy | hls | 120 | 103/120 | 0.547 | 57 | 8 | 1.53 | 15.67 | 0 | None | None |
| random | hls | 120 | 89/120 | 1.887 | 32 | 8 | 2.42 | 20.12 | 0 | None | None |
| rv_greedy | rv | 120 | 106/120 | 2.755 | 51 | 8 | 1.17 | 13.83 | 0 | None | None |

## Agent × information level × objective

| agent | level | objective | n | success | regret_mean | optimal | evals | routes | cost | blind | tok_in | tok_out |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-code | hls | min_latency | 12 | 12/12 | 0.055 | 11 | 5.5 | 1.75 | 14.25 | 0 | 66043 | 2636 |
| claude-code | hls | route_budget | 6 | 5/6 | 0.142 | 4 | 5.67 | 1 | 10.67 | 2 | 58794 | 2460 |
| claude-code | rv | min_latency | 12 | 12/12 | 0.009 | 11 | 5.75 | 1.92 | 15.33 | 0 | 95158 | 3076 |
| claude-code | rv | route_budget | 6 | 6/6 | 0.208 | 3 | 6 | 1 | 11 | 3 | 89225 | 3012 |
| claude-code | rv_trace | min_latency | 12 | 12/12 | 0.0 | 12 | 5.5 | 1.75 | 14.25 | 0 | 99812 | 3206 |
| claude-code | rv_trace | route_budget | 6 | 6/6 | 0.162 | 5 | 5.67 | 1 | 10.67 | 2 | 85775 | 3117 |
| claude-code | rv_trace+compact+rag+skill | min_latency | 12 | 12/12 | 0.37 | 7 | 4.67 | 1.25 | 10.92 | 1 | 53341 | 2414 |
| claude-code | rv_trace+compact+rag+skill | route_budget | 6 | 6/6 | 0.373 | 3 | 5.5 | 1 | 10.5 | 1 | 66305 | 2611 |
| claude-code | rv_trace+compact+rag2+skill2 | min_latency | 12 | 12/12 | 0.018 | 10 | 7.5 | 1.5 | 15 | 0 | 61354 | 2535 |
| claude-code | rv_trace+compact+rag2+skill2 | route_budget | 6 | 6/6 | 0.179 | 4 | 7.67 | 1 | 12.67 | 2 | 57211 | 2550 |
| claude-code | rv_trace+compact+skill3 | min_latency | 12 | 12/12 | 0.0 | 12 | 7.92 | 1.5 | 15.42 | 0 | 62490 | 2619 |
| claude-code | rv_trace+compact+skill3 | route_budget | 6 | 6/6 | 0.191 | 4 | 8 | 1 | 13 | 1 | 56707 | 2713 |
| claude-code | rv_trace+compact+skill4 | min_latency | 12 | 12/12 | 0.0 | 12 | 8 | 1.5 | 15.5 | 0 | 64252 | 2659 |
| claude-code | rv_trace+compact+skill4 | route_budget | 6 | 6/6 | 0.029 | 5 | 8 | 1 | 13 | 1 | 57228 | 2693 |
| claude-code-haiku-medium | hls | min_latency | 12 | 12/12 | 0.016 | 11 | 6.42 | 2.58 | 19.33 | 0 | 126881 | 4832 |
| claude-code-haiku-medium | hls | route_budget | 6 | 4/6 | 0.408 | 2 | 6.83 | 1 | 11.83 | 3 | 107260 | 6132 |
| claude-code-haiku-medium | hls+compact+rag+skill | min_latency | 12 | 12/12 | 3.945 | 4 | 4.75 | 1.83 | 13.92 | 0 | 99236 | 5052 |
| claude-code-haiku-medium | hls+compact+rag+skill | route_budget | 6 | 6/6 | 18.158 | 0 | 5 | 1 | 10 | 2 | 88799 | 4739 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | min_latency | 12 | 12/12 | 0.018 | 10 | 6.17 | 1.67 | 14.5 | 0 | 72709 | 3399 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | route_budget | 6 | 5/6 | 0.293 | 3 | 6.83 | 1 | 11.83 | 2 | 76814 | 4435 |
| claude-code-haiku-medium | hls+compact+skill3 | min_latency | 12 | 10/12 | 0.098 | 8 | 8 | 1 | 13 | 4 | 76890 | 5090 |
| claude-code-haiku-medium | hls+compact+skill3 | route_budget | 6 | 5/6 | 0.195 | 3 | 8 | 1 | 13 | 3 | 69143 | 5026 |
| claude-code-haiku-medium | hls+compact+skill4 | min_latency | 12 | 12/12 | 0.015 | 11 | 8 | 1.92 | 17.58 | 0 | 89116 | 3590 |
| claude-code-haiku-medium | hls+compact+skill4 | route_budget | 6 | 5/6 | 0.0 | 5 | 8 | 1 | 13 | 3 | 73259 | 3516 |
| claude-code-haiku-medium | rv | min_latency | 12 | 12/12 | 0.081 | 11 | 6.17 | 2 | 16.17 | 0 | 124700 | 4873 |
| claude-code-haiku-medium | rv | route_budget | 6 | 6/6 | 0.295 | 4 | 6.5 | 1 | 11.5 | 2 | 116793 | 5230 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | min_latency | 12 | 12/12 | 0.085 | 9 | 6.33 | 1.5 | 13.83 | 0 | 81243 | 3797 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | route_budget | 6 | 6/6 | 0.29 | 3 | 7 | 1 | 12 | 2 | 71450 | 4595 |
| claude-code-haiku-medium | rv_trace | min_latency | 12 | 12/12 | 0.156 | 9 | 6.58 | 2 | 16.58 | 0 | 141422 | 5214 |
| claude-code-haiku-medium | rv_trace | route_budget | 6 | 6/6 | 0.327 | 3 | 6.67 | 1 | 11.67 | 2 | 118293 | 4693 |
| claude-code-haiku-medium | rv_trace+compact | min_latency | 12 | 12/12 | 0.0 | 12 | 6.75 | 2.17 | 17.58 | 0 | 116750 | 4639 |
| claude-code-haiku-medium | rv_trace+compact | route_budget | 6 | 6/6 | 0.342 | 2 | 7.67 | 1 | 12.67 | 3 | 98064 | 5177 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | min_latency | 12 | 12/12 | 1.895 | 2 | 5.67 | 1.33 | 12.33 | 0 | 125955 | 4915 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | route_budget | 6 | 6/6 | 13.498 | 0 | 6.67 | 1 | 11.67 | 2 | 100055 | 4788 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | min_latency | 12 | 12/12 | 0.018 | 10 | 6.67 | 1.5 | 14.17 | 0 | 85309 | 3728 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | route_budget | 6 | 6/6 | 0.468 | 2 | 6.83 | 1 | 11.83 | 2 | 76972 | 4528 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | min_latency | 12 | 12/12 | 0.688 | 8 | 7.92 | 1 | 12.92 | 2 | 77113 | 4974 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | route_budget | 6 | 6/6 | 0.222 | 3 | 8 | 1 | 13 | 1 | 65202 | 4257 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | min_latency | 12 | 12/12 | 0.095 | 10 | 8 | 1.67 | 16.33 | 0 | 87120 | 3800 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | route_budget | 6 | 6/6 | 0.029 | 5 | 8 | 1 | 13 | 1 | 65624 | 4044 |
| claude-code-haiku-medium | rv_trace+rag | min_latency | 12 | 12/12 | 0.292 | 6 | 5.75 | 1.83 | 14.92 | 0 | 147554 | 5711 |
| claude-code-haiku-medium | rv_trace+rag | route_budget | 6 | 6/6 | 1.165 | 4 | 6.5 | 1 | 11.5 | 2 | 123655 | 5200 |
| claude-code-haiku-medium | rv_trace+rag2 | min_latency | 12 | 12/12 | 1.254 | 5 | 5.75 | 1.75 | 14.5 | 0 | 148603 | 5164 |
| claude-code-haiku-medium | rv_trace+rag2 | route_budget | 6 | 6/6 | 0.28 | 4 | 6 | 1 | 11 | 2 | 125794 | 5281 |
| claude-code-haiku-medium | rv_trace+skill | min_latency | 12 | 12/12 | 8.499 | 1 | 4.42 | 1.42 | 11.5 | 0 | 130529 | 5132 |
| claude-code-haiku-medium | rv_trace+skill | route_budget | 6 | 6/6 | 1.668 | 2 | 6.17 | 1 | 11.17 | 3 | 124651 | 5373 |
| claude-code-haiku-medium | rv_trace+skill2 | min_latency | 12 | 12/12 | 0.073 | 9 | 5.25 | 1.5 | 12.75 | 0 | 96896 | 4255 |
| claude-code-haiku-medium | rv_trace+skill2 | route_budget | 6 | 6/6 | 0.373 | 3 | 6.5 | 1 | 11.5 | 2 | 96967 | 5309 |
| claude-code-haiku-medium | rv_trace+skill3 | min_latency | 12 | 12/12 | 0.2 | 7 | 7.75 | 1 | 12.75 | 2 | 101550 | 5441 |
| claude-code-haiku-medium | rv_trace+skill3 | route_budget | 6 | 6/6 | 0.191 | 4 | 8 | 1 | 13 | 2 | 88955 | 5542 |
| claude-code-haiku-medium | rv_trace+skill4 | min_latency | 12 | 12/12 | 0.231 | 8 | 7.33 | 1.58 | 15.25 | 0 | 102884 | 3963 |
| claude-code-haiku-medium | rv_trace+skill4 | route_budget | 6 | 6/6 | 0.072 | 4 | 7.5 | 1 | 12.5 | 1 | 98586 | 4446 |
| hls_greedy | hls | min_area | 30 | 30/30 | 0.505 | 16 | 8 | 1.13 | 13.67 | 0 | None | None |
| hls_greedy | hls | min_congestion | 30 | 30/30 | 0.667 | 16 | 8 | 2 | 18 | 0 | None | None |
| hls_greedy | hls | min_latency | 30 | 30/30 | 0.406 | 18 | 8 | 2 | 18 | 0 | None | None |
| hls_greedy | hls | route_budget | 30 | 13/30 | 0.692 | 7 | 8 | 1 | 13 | 0 | None | None |
| random | hls | min_area | 30 | 23/30 | 1.659 | 11 | 8 | 2.57 | 20.83 | 0 | None | None |
| random | hls | min_congestion | 30 | 29/30 | 2.724 | 11 | 8 | 3.07 | 23.33 | 0 | None | None |
| random | hls | min_latency | 30 | 27/30 | 1.257 | 6 | 8 | 3.07 | 23.33 | 0 | None | None |
| random | hls | route_budget | 30 | 10/30 | 1.686 | 4 | 8 | 1 | 13 | 0 | None | None |
| rv_greedy | rv | min_area | 30 | 26/30 | 2.328 | 14 | 8 | 1 | 13 | 0 | None | None |
| rv_greedy | rv | min_congestion | 30 | 30/30 | 0.467 | 19 | 8 | 1.33 | 14.67 | 0 | None | None |
| rv_greedy | rv | min_latency | 30 | 30/30 | 3.651 | 13 | 8 | 1.33 | 14.67 | 0 | None | None |
| rv_greedy | rv | route_budget | 30 | 20/30 | 5.401 | 5 | 8 | 1 | 13 | 0 | None | None |

## Seen vs. unseen kernels (RouteVision)

| agent | level | unseen | n | success | regret_mean | optimal | evals | routes | cost | blind | tok_in | tok_out |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-code | hls | unseen | 18 | 17/18 | 0.081 | 15 | 5.56 | 1.5 | 13.06 | 2 | 63773 | 2610 |
| claude-code | rv | unseen | 18 | 18/18 | 0.075 | 14 | 5.83 | 1.61 | 13.89 | 3 | 91417 | 3063 |
| claude-code | rv_trace | unseen | 18 | 18/18 | 0.054 | 17 | 5.56 | 1.5 | 13.06 | 2 | 93488 | 3173 |
| claude-code | rv_trace+compact+rag+skill | unseen | 18 | 18/18 | 0.371 | 10 | 4.94 | 1.17 | 10.78 | 2 | 64210 | 2513 |
| claude-code | rv_trace+compact+rag2+skill2 | unseen | 18 | 18/18 | 0.072 | 14 | 7.56 | 1.33 | 14.22 | 2 | 58355 | 2540 |
| claude-code | rv_trace+compact+skill3 | unseen | 18 | 18/18 | 0.064 | 16 | 7.94 | 1.33 | 14.61 | 1 | 58527 | 2638 |
| claude-code | rv_trace+compact+skill4 | unseen | 18 | 18/18 | 0.01 | 17 | 8 | 1.33 | 14.67 | 1 | 58135 | 2674 |
| claude-code-haiku-medium | hls | unseen | 18 | 16/18 | 0.114 | 13 | 6.56 | 2.06 | 16.83 | 3 | 117432 | 5144 |
| claude-code-haiku-medium | hls+compact+rag+skill | unseen | 18 | 18/18 | 8.682 | 4 | 4.83 | 1.56 | 12.61 | 2 | 94506 | 4833 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | unseen | 18 | 17/18 | 0.099 | 13 | 6.39 | 1.44 | 13.61 | 2 | 74570 | 3723 |
| claude-code-haiku-medium | hls+compact+skill3 | unseen | 18 | 15/18 | 0.13 | 11 | 8 | 1 | 13 | 7 | 74357 | 5065 |
| claude-code-haiku-medium | hls+compact+skill4 | unseen | 18 | 17/18 | 0.01 | 16 | 8 | 1.61 | 16.06 | 3 | 81508 | 3541 |
| claude-code-haiku-medium | rv | unseen | 18 | 18/18 | 0.152 | 15 | 6.28 | 1.67 | 14.61 | 2 | 121093 | 4943 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | unseen | 18 | 18/18 | 0.153 | 12 | 6.56 | 1.33 | 13.22 | 2 | 78622 | 3899 |
| claude-code-haiku-medium | rv_trace | unseen | 18 | 18/18 | 0.213 | 12 | 6.61 | 1.67 | 14.94 | 2 | 140050 | 5050 |
| claude-code-haiku-medium | rv_trace+compact | unseen | 18 | 18/18 | 0.114 | 14 | 7.06 | 1.78 | 15.94 | 3 | 109063 | 4832 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | unseen | 18 | 18/18 | 5.763 | 2 | 6 | 1.22 | 12.11 | 2 | 110959 | 4915 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | unseen | 18 | 18/18 | 0.168 | 12 | 6.72 | 1.33 | 13.39 | 2 | 77792 | 3904 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | unseen | 18 | 18/18 | 0.533 | 11 | 7.94 | 1 | 12.94 | 3 | 66545 | 4661 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | unseen | 18 | 18/18 | 0.073 | 15 | 8 | 1.44 | 15.22 | 1 | 77058 | 3818 |
| claude-code-haiku-medium | rv_trace+rag | unseen | 18 | 18/18 | 0.583 | 10 | 6 | 1.56 | 13.78 | 2 | 141028 | 5588 |
| claude-code-haiku-medium | rv_trace+rag2 | unseen | 18 | 18/18 | 0.929 | 9 | 5.83 | 1.5 | 13.33 | 2 | 136924 | 5164 |
| claude-code-haiku-medium | rv_trace+skill | unseen | 18 | 18/18 | 6.222 | 3 | 5 | 1.28 | 11.39 | 3 | 125142 | 5373 |
| claude-code-haiku-medium | rv_trace+skill2 | unseen | 18 | 18/18 | 0.173 | 12 | 5.67 | 1.33 | 12.33 | 2 | 96896 | 4567 |
| claude-code-haiku-medium | rv_trace+skill3 | unseen | 18 | 18/18 | 0.197 | 11 | 7.83 | 1 | 12.83 | 4 | 100003 | 5441 |
| claude-code-haiku-medium | rv_trace+skill4 | unseen | 18 | 18/18 | 0.178 | 12 | 7.39 | 1.39 | 14.33 | 1 | 101696 | 4204 |
| hls_greedy | hls | unseen | 120 | 103/120 | 0.547 | 57 | 8 | 1.53 | 15.67 | 0 | None | None |
| random | hls | unseen | 120 | 89/120 | 1.887 | 32 | 8 | 2.42 | 20.12 | 0 | None | None |
| rv_greedy | rv | unseen | 120 | 106/120 | 2.755 | 51 | 8 | 1.17 | 13.83 | 0 | None | None |

## Per kernel

| agent | level | kernel | n | success | regret_mean | optimal | evals | routes | cost | blind | tok_in | tok_out |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-code | hls | edgecls | 3 | 3/3 | 0.221 | 2 | 6.33 | 1 | 11.33 | 0 | 69727 | 2588 |
| claude-code | hls | fft | 3 | 2/3 | 0.0 | 2 | 7.67 | 3.33 | 24.33 | 1 | 128399 | 4267 |
| claude-code | hls | fir | 3 | 3/3 | 0.0 | 3 | 3.67 | 1 | 8.67 | 0 | 49866 | 1945 |
| claude-code | hls | gemm | 3 | 3/3 | 0.0 | 3 | 4 | 1 | 9 | 0 | 51049 | 2288 |
| claude-code | hls | hist | 3 | 3/3 | 0.237 | 2 | 7.67 | 1.67 | 16 | 1 | 87117 | 3159 |
| claude-code | hls | stencil | 3 | 3/3 | 0.0 | 3 | 4 | 1 | 9 | 0 | 51898 | 2632 |
| claude-code | rv | edgecls | 3 | 3/3 | 0.0 | 3 | 7.33 | 1 | 12.33 | 0 | 94734 | 3187 |
| claude-code | rv | fft | 3 | 3/3 | 0.071 | 1 | 8 | 2.67 | 21.33 | 1 | 131727 | 4437 |
| claude-code | rv | fir | 3 | 3/3 | 0.0 | 3 | 2.67 | 1 | 7.67 | 0 | 53395 | 1712 |
| claude-code | rv | gemm | 3 | 3/3 | 0.323 | 2 | 4.33 | 1.67 | 12.67 | 0 | 78797 | 3013 |
| claude-code | rv | hist | 3 | 3/3 | 0.0 | 3 | 7 | 2 | 17 | 1 | 97891 | 3844 |
| claude-code | rv | stencil | 3 | 3/3 | 0.058 | 2 | 5.67 | 1.33 | 12.33 | 1 | 89990 | 2909 |
| claude-code | rv_trace | edgecls | 3 | 3/3 | 0.0 | 3 | 7 | 1 | 12 | 0 | 107427 | 3072 |
| claude-code | rv_trace | fft | 3 | 3/3 | 0.0 | 3 | 7.67 | 2.67 | 21 | 1 | 166108 | 4433 |
| claude-code | rv_trace | fir | 3 | 3/3 | 0.0 | 3 | 2.67 | 1 | 7.67 | 0 | 67378 | 1729 |
| claude-code | rv_trace | gemm | 3 | 3/3 | 0.323 | 2 | 4 | 1.67 | 12.33 | 0 | 72882 | 2508 |
| claude-code | rv_trace | hist | 3 | 3/3 | 0.0 | 3 | 7.33 | 1.67 | 15.67 | 1 | 112174 | 3442 |
| claude-code | rv_trace | stencil | 3 | 3/3 | 0.0 | 3 | 4.67 | 1 | 9.67 | 0 | 77392 | 3176 |
| claude-code | rv_trace+compact+rag+skill | edgecls | 3 | 3/3 | 1.164 | 0 | 7.67 | 1 | 12.67 | 0 | 87311 | 3300 |
| claude-code | rv_trace+compact+rag+skill | fft | 3 | 3/3 | 0.035 | 2 | 7 | 1.67 | 15.33 | 1 | 94951 | 3050 |
| claude-code | rv_trace+compact+rag+skill | fir | 3 | 3/3 | 0.0 | 3 | 3 | 1 | 8 | 0 | 51954 | 1767 |
| claude-code | rv_trace+compact+rag+skill | gemm | 3 | 3/3 | 0.97 | 0 | 3.67 | 1 | 8.67 | 0 | 51751 | 1972 |
| claude-code | rv_trace+compact+rag+skill | hist | 3 | 3/3 | 0.0 | 3 | 4.67 | 1.33 | 11.33 | 1 | 64073 | 2173 |
| claude-code | rv_trace+compact+rag+skill | stencil | 3 | 3/3 | 0.058 | 2 | 3.67 | 1 | 8.67 | 0 | 54376 | 2871 |
| claude-code | rv_trace+compact+rag2+skill2 | edgecls | 3 | 3/3 | 0.0 | 3 | 7.67 | 1 | 12.67 | 0 | 61491 | 2530 |
| claude-code | rv_trace+compact+rag2+skill2 | fft | 3 | 3/3 | 0.106 | 0 | 7 | 2.33 | 18.67 | 1 | 86422 | 2899 |
| claude-code | rv_trace+compact+rag2+skill2 | fir | 3 | 3/3 | 0.0 | 3 | 7 | 1 | 12 | 0 | 55978 | 2397 |
| claude-code | rv_trace+compact+rag2+skill2 | gemm | 3 | 3/3 | 0.323 | 2 | 7.67 | 1 | 12.67 | 0 | 56711 | 2477 |
| claude-code | rv_trace+compact+rag2+skill2 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1.67 | 16.33 | 1 | 69137 | 2906 |
| claude-code | rv_trace+compact+rag2+skill2 | stencil | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 57522 | 2404 |
| claude-code | rv_trace+compact+skill3 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 59554 | 2692 |
| claude-code | rv_trace+compact+skill3 | fft | 3 | 3/3 | 0.0 | 3 | 8 | 2.33 | 19.67 | 1 | 84272 | 3046 |
| claude-code | rv_trace+compact+skill3 | fir | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 66681 | 2536 |
| claude-code | rv_trace+compact+skill3 | gemm | 3 | 3/3 | 0.323 | 2 | 7.67 | 1 | 12.67 | 0 | 54748 | 2568 |
| claude-code | rv_trace+compact+skill3 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1.67 | 16.33 | 0 | 65695 | 2635 |
| claude-code | rv_trace+compact+skill3 | stencil | 3 | 3/3 | 0.058 | 2 | 8 | 1 | 13 | 0 | 55307 | 2560 |
| claude-code | rv_trace+compact+skill4 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 74744 | 2858 |
| claude-code | rv_trace+compact+skill4 | fft | 3 | 3/3 | 0.0 | 3 | 8 | 2.33 | 19.67 | 1 | 87027 | 2687 |
| claude-code | rv_trace+compact+skill4 | fir | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 56286 | 2472 |
| claude-code | rv_trace+compact+skill4 | gemm | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 56845 | 2661 |
| claude-code | rv_trace+compact+skill4 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1.67 | 16.33 | 0 | 67945 | 2717 |
| claude-code | rv_trace+compact+skill4 | stencil | 3 | 3/3 | 0.058 | 2 | 8 | 1 | 13 | 0 | 57154 | 2657 |
| claude-code-haiku-medium | hls | edgecls | 3 | 3/3 | 0.221 | 2 | 6.67 | 1.33 | 13.33 | 0 | 110882 | 4768 |
| claude-code-haiku-medium | hls | fft | 3 | 2/3 | 0.0 | 2 | 7.33 | 3 | 22.33 | 1 | 141101 | 5973 |
| claude-code-haiku-medium | hls | fir | 3 | 3/3 | 0.063 | 2 | 5.33 | 1 | 10.33 | 0 | 80593 | 4155 |
| claude-code-haiku-medium | hls | gemm | 3 | 3/3 | 0.323 | 2 | 6.33 | 1.33 | 13 | 1 | 123983 | 4447 |
| claude-code-haiku-medium | hls | hist | 3 | 2/3 | 0.0 | 2 | 7.33 | 2.67 | 20.67 | 1 | 150988 | 6867 |
| claude-code-haiku-medium | hls | stencil | 3 | 3/3 | 0.0 | 3 | 6.33 | 3 | 21.33 | 0 | 128758 | 4772 |
| claude-code-haiku-medium | hls+compact+rag+skill | edgecls | 3 | 3/3 | 2.597 | 1 | 5 | 2.33 | 16.67 | 0 | 144761 | 6907 |
| claude-code-haiku-medium | hls+compact+rag+skill | fft | 3 | 3/3 | 0.035 | 2 | 5 | 2 | 15 | 1 | 120804 | 5517 |
| claude-code-haiku-medium | hls+compact+rag+skill | fir | 3 | 3/3 | 36.494 | 0 | 4.33 | 1 | 9.33 | 0 | 85568 | 3908 |
| claude-code-haiku-medium | hls+compact+rag+skill | gemm | 3 | 3/3 | 11.99 | 0 | 4.67 | 1.33 | 11.33 | 0 | 87025 | 4512 |
| claude-code-haiku-medium | hls+compact+rag+skill | hist | 3 | 3/3 | 0.861 | 0 | 5.33 | 1.67 | 13.67 | 1 | 98440 | 4767 |
| claude-code-haiku-medium | hls+compact+rag+skill | stencil | 3 | 3/3 | 0.116 | 1 | 4.67 | 1 | 9.67 | 0 | 100429 | 4899 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | edgecls | 3 | 3/3 | 0.221 | 2 | 6.67 | 1 | 11.67 | 0 | 79126 | 3689 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | fft | 3 | 2/3 | 0.106 | 0 | 7 | 3 | 22 | 1 | 110706 | 4892 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | fir | 3 | 3/3 | 0.0 | 3 | 6 | 1 | 11 | 0 | 72643 | 3094 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | gemm | 3 | 3/3 | 0.0 | 3 | 6.33 | 1 | 11.33 | 0 | 58986 | 3018 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | hist | 3 | 3/3 | 0.267 | 2 | 6.33 | 1.67 | 14.67 | 1 | 77264 | 4274 |
| claude-code-haiku-medium | hls+compact+rag2+skill2 | stencil | 3 | 3/3 | 0.0 | 3 | 6 | 1 | 11 | 0 | 72776 | 3109 |
| claude-code-haiku-medium | hls+compact+skill3 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 81710 | 5216 |
| claude-code-haiku-medium | hls+compact+skill3 | fft | 3 | 0/3 | None | 0 | 8 | 1 | 13 | 3 | 64727 | 4998 |
| claude-code-haiku-medium | hls+compact+skill3 | fir | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 75354 | 4734 |
| claude-code-haiku-medium | hls+compact+skill3 | gemm | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 62822 | 4705 |
| claude-code-haiku-medium | hls+compact+skill3 | hist | 3 | 3/3 | 0.534 | 1 | 8 | 1 | 13 | 3 | 73360 | 5461 |
| claude-code-haiku-medium | hls+compact+skill3 | stencil | 3 | 3/3 | 0.116 | 1 | 8 | 1 | 13 | 1 | 78931 | 5055 |
| claude-code-haiku-medium | hls+compact+skill4 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 78396 | 3490 |
| claude-code-haiku-medium | hls+compact+skill4 | fft | 3 | 2/3 | 0.0 | 2 | 8 | 3 | 23 | 1 | 106967 | 3440 |
| claude-code-haiku-medium | hls+compact+skill4 | fir | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 73313 | 3554 |
| claude-code-haiku-medium | hls+compact+skill4 | gemm | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 73205 | 3627 |
| claude-code-haiku-medium | hls+compact+skill4 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1.67 | 16.33 | 1 | 84621 | 3474 |
| claude-code-haiku-medium | hls+compact+skill4 | stencil | 3 | 3/3 | 0.058 | 2 | 8 | 2 | 18 | 1 | 100111 | 4333 |
| claude-code-haiku-medium | rv | edgecls | 3 | 3/3 | 0.0 | 3 | 7.67 | 1 | 12.67 | 0 | 124482 | 5015 |
| claude-code-haiku-medium | rv | fft | 3 | 3/3 | 0.0 | 3 | 7.33 | 2.33 | 19 | 1 | 159814 | 6044 |
| claude-code-haiku-medium | rv | fir | 3 | 3/3 | 0.0 | 3 | 3.67 | 1.33 | 10.33 | 0 | 91326 | 3251 |
| claude-code-haiku-medium | rv | gemm | 3 | 3/3 | 0.646 | 1 | 5.67 | 1.67 | 14 | 0 | 109584 | 4622 |
| claude-code-haiku-medium | rv | hist | 3 | 3/3 | 0.267 | 2 | 7 | 2.33 | 18.67 | 1 | 124918 | 5304 |
| claude-code-haiku-medium | rv | stencil | 3 | 3/3 | 0.0 | 3 | 6.33 | 1.33 | 13 | 0 | 117816 | 4880 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | edgecls | 3 | 3/3 | 0.221 | 2 | 6.67 | 1 | 11.67 | 0 | 81649 | 3786 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | fft | 3 | 3/3 | 0.106 | 0 | 6.67 | 2.33 | 18.33 | 1 | 109554 | 4607 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | fir | 3 | 3/3 | 0.0 | 3 | 5.33 | 1 | 10.33 | 0 | 61760 | 2798 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | gemm | 3 | 3/3 | 0.323 | 2 | 7 | 1 | 12 | 0 | 74938 | 4068 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | hist | 3 | 3/3 | 0.267 | 2 | 7 | 1.67 | 15.33 | 1 | 87933 | 4203 |
| claude-code-haiku-medium | rv+compact+rag2+skill2 | stencil | 3 | 3/3 | 0.0 | 3 | 6.67 | 1 | 11.67 | 0 | 76407 | 3908 |
| claude-code-haiku-medium | rv_trace | edgecls | 3 | 3/3 | 0.0 | 3 | 7.33 | 1.33 | 14 | 0 | 140890 | 5863 |
| claude-code-haiku-medium | rv_trace | fft | 3 | 3/3 | 0.035 | 2 | 7 | 2 | 17 | 1 | 166878 | 7592 |
| claude-code-haiku-medium | rv_trace | fir | 3 | 3/3 | 0.063 | 2 | 6 | 1.67 | 14.33 | 0 | 120870 | 4422 |
| claude-code-haiku-medium | rv_trace | gemm | 3 | 3/3 | 0.646 | 1 | 6.67 | 1.67 | 15 | 0 | 148764 | 5152 |
| claude-code-haiku-medium | rv_trace | hist | 3 | 3/3 | 0.534 | 1 | 7 | 1.67 | 15.33 | 1 | 139747 | 5276 |
| claude-code-haiku-medium | rv_trace | stencil | 3 | 3/3 | 0.0 | 3 | 5.67 | 1.67 | 14 | 0 | 120515 | 4503 |
| claude-code-haiku-medium | rv_trace+compact | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 104607 | 4683 |
| claude-code-haiku-medium | rv_trace+compact | fft | 3 | 3/3 | 0.035 | 2 | 7.67 | 2.67 | 21 | 1 | 134959 | 5870 |
| claude-code-haiku-medium | rv_trace+compact | fir | 3 | 3/3 | 0.0 | 3 | 5 | 1.67 | 13.33 | 0 | 91629 | 4263 |
| claude-code-haiku-medium | rv_trace+compact | gemm | 3 | 3/3 | 0.323 | 2 | 6.67 | 1.33 | 13.33 | 0 | 110556 | 4619 |
| claude-code-haiku-medium | rv_trace+compact | hist | 3 | 3/3 | 0.267 | 2 | 7.67 | 2.33 | 19.33 | 1 | 122944 | 5055 |
| claude-code-haiku-medium | rv_trace+compact | stencil | 3 | 3/3 | 0.058 | 2 | 7.33 | 1.67 | 15.67 | 1 | 125259 | 4659 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | edgecls | 3 | 3/3 | 2.535 | 0 | 6.67 | 1 | 11.67 | 0 | 126571 | 4780 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | fft | 3 | 3/3 | 0.071 | 1 | 7.33 | 1.67 | 15.67 | 1 | 127563 | 6140 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | fir | 3 | 3/3 | 0.211 | 0 | 5.33 | 1 | 10.33 | 0 | 115713 | 4970 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | gemm | 3 | 3/3 | 30.842 | 0 | 5 | 1 | 10 | 0 | 71320 | 3029 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | hist | 3 | 3/3 | 0.802 | 0 | 6 | 1.67 | 14.33 | 1 | 125339 | 5006 |
| claude-code-haiku-medium | rv_trace+compact+rag+skill | stencil | 3 | 3/3 | 0.116 | 1 | 5.67 | 1 | 10.67 | 0 | 87864 | 4246 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | edgecls | 3 | 3/3 | 0.31 | 2 | 7.67 | 1 | 12.67 | 0 | 87719 | 3734 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | fft | 3 | 3/3 | 0.106 | 0 | 7 | 2.33 | 18.67 | 1 | 113124 | 5248 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | fir | 3 | 3/3 | 0.0 | 3 | 5.33 | 1 | 10.33 | 0 | 73039 | 2783 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | gemm | 3 | 3/3 | 0.323 | 2 | 6.33 | 1 | 11.33 | 0 | 75145 | 3620 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | hist | 3 | 3/3 | 0.267 | 2 | 7.33 | 1.67 | 15.67 | 1 | 88681 | 4246 |
| claude-code-haiku-medium | rv_trace+compact+rag2+skill2 | stencil | 3 | 3/3 | 0.0 | 3 | 6.67 | 1 | 11.67 | 0 | 75616 | 4075 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 81764 | 4432 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | fft | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 3 | 65945 | 5058 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | fir | 3 | 3/3 | 0.063 | 2 | 8 | 1 | 13 | 0 | 63418 | 3894 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | gemm | 3 | 3/3 | 2.961 | 0 | 7.67 | 1 | 12.67 | 0 | 65661 | 5706 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 87556 | 4698 |
| claude-code-haiku-medium | rv_trace+compact+skill3 | stencil | 3 | 3/3 | 0.174 | 0 | 8 | 1 | 13 | 0 | 65672 | 4890 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 96561 | 3948 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | fft | 3 | 3/3 | 0.0 | 3 | 8 | 2.33 | 19.67 | 1 | 98314 | 4291 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | fir | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 63979 | 3307 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | gemm | 3 | 3/3 | 0.323 | 2 | 8 | 1 | 13 | 0 | 73628 | 3508 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1.67 | 16.33 | 0 | 76299 | 3613 |
| claude-code-haiku-medium | rv_trace+compact+skill4 | stencil | 3 | 3/3 | 0.116 | 1 | 8 | 1.67 | 16.33 | 0 | 104318 | 4157 |
| claude-code-haiku-medium | rv_trace+rag | edgecls | 3 | 3/3 | 0.388 | 2 | 6.67 | 1 | 11.67 | 0 | 122539 | 5264 |
| claude-code-haiku-medium | rv_trace+rag | fft | 3 | 3/3 | 0.071 | 1 | 6 | 2.33 | 17.67 | 1 | 167520 | 6838 |
| claude-code-haiku-medium | rv_trace+rag | fir | 3 | 3/3 | 0.126 | 1 | 4.67 | 1.33 | 11.33 | 0 | 108014 | 3817 |
| claude-code-haiku-medium | rv_trace+rag | gemm | 3 | 3/3 | 2.914 | 0 | 7.33 | 1.67 | 15.67 | 0 | 205325 | 6166 |
| claude-code-haiku-medium | rv_trace+rag | hist | 3 | 3/3 | 0.0 | 3 | 6 | 1.67 | 14.33 | 1 | 139838 | 5438 |
| claude-code-haiku-medium | rv_trace+rag | stencil | 3 | 3/3 | 0.0 | 3 | 5.33 | 1.33 | 12 | 0 | 116261 | 4564 |
| claude-code-haiku-medium | rv_trace+rag2 | edgecls | 3 | 3/3 | 0.0 | 3 | 6 | 1 | 11 | 0 | 118856 | 5211 |
| claude-code-haiku-medium | rv_trace+rag2 | fft | 3 | 3/3 | 0.071 | 1 | 6 | 2 | 16 | 1 | 182589 | 6386 |
| claude-code-haiku-medium | rv_trace+rag2 | fir | 3 | 3/3 | 0.171 | 1 | 3.33 | 1 | 8.33 | 0 | 81368 | 3843 |
| claude-code-haiku-medium | rv_trace+rag2 | gemm | 3 | 3/3 | 4.859 | 0 | 7.33 | 1.67 | 15.67 | 0 | 156090 | 5029 |
| claude-code-haiku-medium | rv_trace+rag2 | hist | 3 | 3/3 | 0.475 | 1 | 7.33 | 2.33 | 19 | 1 | 174473 | 6332 |
| claude-code-haiku-medium | rv_trace+rag2 | stencil | 3 | 3/3 | 0.0 | 3 | 5 | 1 | 10 | 0 | 107560 | 4088 |
| claude-code-haiku-medium | rv_trace+skill | edgecls | 3 | 3/3 | 2.535 | 0 | 5 | 1.33 | 11.67 | 0 | 121128 | 5388 |
| claude-code-haiku-medium | rv_trace+skill | fft | 3 | 3/3 | 0.071 | 1 | 6 | 1.67 | 14.33 | 1 | 166696 | 7019 |
| claude-code-haiku-medium | rv_trace+skill | fir | 3 | 3/3 | 5.195 | 0 | 3.67 | 1 | 8.67 | 0 | 109799 | 4091 |
| claude-code-haiku-medium | rv_trace+skill | gemm | 3 | 3/3 | 28.851 | 0 | 5.33 | 1 | 10.33 | 0 | 133781 | 5359 |
| claude-code-haiku-medium | rv_trace+skill | hist | 3 | 3/3 | 0.564 | 1 | 6 | 1.67 | 14.33 | 1 | 145355 | 6307 |
| claude-code-haiku-medium | rv_trace+skill | stencil | 3 | 3/3 | 0.116 | 1 | 4 | 1 | 9 | 1 | 95660 | 4376 |
| claude-code-haiku-medium | rv_trace+skill2 | edgecls | 3 | 3/3 | 0.609 | 1 | 6.33 | 1 | 11.33 | 0 | 100596 | 4737 |
| claude-code-haiku-medium | rv_trace+skill2 | fft | 3 | 3/3 | 0.106 | 0 | 6.33 | 2.33 | 18 | 1 | 146180 | 6862 |
| claude-code-haiku-medium | rv_trace+skill2 | fir | 3 | 3/3 | 0.0 | 3 | 4 | 1 | 9 | 0 | 69428 | 2958 |
| claude-code-haiku-medium | rv_trace+skill2 | gemm | 3 | 3/3 | 0.323 | 2 | 5.33 | 1 | 10.33 | 0 | 89971 | 4113 |
| claude-code-haiku-medium | rv_trace+skill2 | hist | 3 | 3/3 | 0.0 | 3 | 6.33 | 1.67 | 14.67 | 1 | 110657 | 5062 |
| claude-code-haiku-medium | rv_trace+skill2 | stencil | 3 | 3/3 | 0.0 | 3 | 5.67 | 1 | 10.67 | 0 | 94718 | 3729 |
| claude-code-haiku-medium | rv_trace+skill3 | edgecls | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 0 | 113122 | 4916 |
| claude-code-haiku-medium | rv_trace+skill3 | fft | 3 | 3/3 | 0.035 | 2 | 8 | 1 | 13 | 3 | 114403 | 6614 |
| claude-code-haiku-medium | rv_trace+skill3 | fir | 3 | 3/3 | 0.0 | 3 | 7 | 1 | 12 | 0 | 93667 | 4106 |
| claude-code-haiku-medium | rv_trace+skill3 | gemm | 3 | 3/3 | 0.97 | 0 | 8 | 1 | 13 | 0 | 102041 | 6233 |
| claude-code-haiku-medium | rv_trace+skill3 | hist | 3 | 3/3 | 0.0 | 3 | 8 | 1 | 13 | 1 | 101059 | 6509 |
| claude-code-haiku-medium | rv_trace+skill3 | stencil | 3 | 3/3 | 0.174 | 0 | 8 | 1 | 13 | 0 | 98947 | 4851 |
| claude-code-haiku-medium | rv_trace+skill4 | edgecls | 3 | 3/3 | 0.221 | 2 | 8 | 1 | 13 | 0 | 145570 | 4554 |
| claude-code-haiku-medium | rv_trace+skill4 | fft | 3 | 3/3 | 0.0 | 3 | 8 | 2.33 | 19.67 | 1 | 138860 | 4166 |
| claude-code-haiku-medium | rv_trace+skill4 | fir | 3 | 3/3 | 0.086 | 2 | 5.67 | 1 | 10.67 | 0 | 94606 | 4339 |
| claude-code-haiku-medium | rv_trace+skill4 | gemm | 3 | 3/3 | 0.646 | 1 | 7.67 | 1 | 12.67 | 0 | 84604 | 3763 |
| claude-code-haiku-medium | rv_trace+skill4 | hist | 3 | 3/3 | 0.0 | 3 | 7 | 1.67 | 15.33 | 0 | 109917 | 4242 |
| claude-code-haiku-medium | rv_trace+skill4 | stencil | 3 | 3/3 | 0.116 | 1 | 8 | 1.33 | 14.67 | 0 | 102567 | 4302 |
| hls_greedy | hls | edgecls | 20 | 18/20 | 0.422 | 8 | 8 | 1.35 | 14.75 | 0 | None | None |
| hls_greedy | hls | fft | 20 | 15/20 | 0.0 | 15 | 8 | 2.5 | 20.5 | 0 | None | None |
| hls_greedy | hls | fir | 20 | 20/20 | 0.689 | 11 | 8 | 1 | 13 | 0 | None | None |
| hls_greedy | hls | gemm | 20 | 20/20 | 1.079 | 9 | 8 | 1 | 13 | 0 | None | None |
| hls_greedy | hls | hist | 20 | 15/20 | 0.439 | 6 | 8 | 1.7 | 16.5 | 0 | None | None |
| hls_greedy | hls | stencil | 20 | 15/20 | 0.452 | 8 | 8 | 1.65 | 16.25 | 0 | None | None |
| random | hls | edgecls | 20 | 16/20 | 0.69 | 7 | 8 | 1.95 | 17.75 | 0 | None | None |
| random | hls | fft | 20 | 8/20 | 1.777 | 3 | 8 | 4.75 | 31.75 | 0 | None | None |
| random | hls | fir | 20 | 19/20 | 1.523 | 9 | 8 | 1.2 | 14 | 0 | None | None |
| random | hls | gemm | 20 | 18/20 | 3.053 | 5 | 8 | 1.5 | 15.5 | 0 | None | None |
| random | hls | hist | 20 | 15/20 | 3.207 | 4 | 8 | 2.7 | 21.5 | 0 | None | None |
| random | hls | stencil | 20 | 13/20 | 0.823 | 4 | 8 | 2.45 | 20.25 | 0 | None | None |
| rv_greedy | rv | edgecls | 20 | 17/20 | 1.604 | 5 | 8 | 1 | 13 | 0 | None | None |
| rv_greedy | rv | fft | 20 | 15/20 | 0.0 | 15 | 8 | 1.5 | 15.5 | 0 | None | None |
| rv_greedy | rv | fir | 20 | 20/20 | 0.689 | 11 | 8 | 1 | 13 | 0 | None | None |
| rv_greedy | rv | gemm | 20 | 19/20 | 12.595 | 2 | 8 | 1 | 13 | 0 | None | None |
| rv_greedy | rv | hist | 20 | 15/20 | 0.439 | 6 | 8 | 1.5 | 15.5 | 0 | None | None |
| rv_greedy | rv | stencil | 20 | 20/20 | 0.256 | 12 | 8 | 1 | 13 | 0 | None | None |
