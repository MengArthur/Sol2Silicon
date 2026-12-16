set_directive_unroll -factor 4 hist/acc
set_directive_array_partition -type complete -dim 1 hist local
