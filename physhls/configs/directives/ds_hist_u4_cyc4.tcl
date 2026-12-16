set_directive_unroll -factor 4 hist/acc
set_directive_array_partition -type cyclic -factor 4 -dim 1 hist local
