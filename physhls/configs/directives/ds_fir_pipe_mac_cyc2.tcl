set_directive_pipeline -II 1 fir/mac
set_directive_array_partition -type cyclic -factor 2 -dim 1 fir shift
set_directive_array_partition -type cyclic -factor 2 -dim 1 fir c
