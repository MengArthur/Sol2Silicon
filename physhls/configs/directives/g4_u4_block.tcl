# unroll k by 4 but block-partition by 2: mismatched, needs extra muxing
set_directive_unroll -factor 4 gemm/prod
set_directive_array_partition -type block -factor 2 -dim 2 gemm A
set_directive_array_partition -type block -factor 2 -dim 1 gemm B
