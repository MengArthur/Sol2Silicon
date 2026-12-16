set_directive_unroll -factor 8 gemm/prod
set_directive_array_partition -type cyclic -factor 8 -dim 2 gemm A
set_directive_array_partition -type cyclic -factor 8 -dim 1 gemm B
