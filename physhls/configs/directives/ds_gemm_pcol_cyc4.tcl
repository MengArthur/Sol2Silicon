set_directive_pipeline -II 1 gemm/col
set_directive_array_partition -type cyclic -factor 4 -dim 2 gemm A
set_directive_array_partition -type cyclic -factor 4 -dim 1 gemm B
