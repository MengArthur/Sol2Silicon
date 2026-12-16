set_directive_unroll -factor 8 fir/mac
set_directive_array_partition -type cyclic -factor 8 -dim 1 fir shift
set_directive_array_partition -type cyclic -factor 8 -dim 1 fir c
