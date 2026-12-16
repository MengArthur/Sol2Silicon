set_directive_pipeline -II 1 gemm/col
set_directive_array_partition -type complete -dim 2 gemm A
set_directive_array_partition -type complete -dim 1 gemm B
