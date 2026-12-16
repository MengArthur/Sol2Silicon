set_directive_unroll gemm/prod
set_directive_array_partition -type complete -dim 2 gemm A
set_directive_array_partition -type complete -dim 1 gemm B
