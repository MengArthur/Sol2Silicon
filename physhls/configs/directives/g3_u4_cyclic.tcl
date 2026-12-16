# unroll k by 4; cyclic partition matches the access pattern (clean lanes)
set_directive_unroll -factor 4 gemm/prod
set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm A
set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm B
