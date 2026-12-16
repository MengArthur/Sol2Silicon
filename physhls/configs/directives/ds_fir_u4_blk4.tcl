set_directive_unroll -factor 4 fir/mac
set_directive_array_partition -type block -factor 4 -dim 1 fir shift
set_directive_array_partition -type block -factor 4 -dim 1 fir c
