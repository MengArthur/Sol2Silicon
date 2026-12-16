set_directive_unroll -factor 4 gemm/prod
set_directive_array_partition -type block -factor 2 -dim 2 gemm A
set_directive_array_partition -type block -factor 2 -dim 1 gemm B
