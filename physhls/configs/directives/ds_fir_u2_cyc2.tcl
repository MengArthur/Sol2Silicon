set_directive_unroll -factor 2 fir/mac
set_directive_array_partition -type cyclic -factor 2 -dim 1 fir shift
set_directive_array_partition -type cyclic -factor 2 -dim 1 fir c
