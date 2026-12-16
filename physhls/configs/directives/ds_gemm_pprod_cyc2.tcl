set_directive_pipeline -II 1 gemm/prod
set_directive_array_partition -type cyclic -factor 2 -dim 2 gemm A
set_directive_array_partition -type cyclic -factor 2 -dim 1 gemm B
