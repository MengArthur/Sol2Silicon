set_directive_pipeline -II 1 fft/bfly
set_directive_array_partition -type cyclic -factor 4 -dim 1 fft re
set_directive_array_partition -type cyclic -factor 4 -dim 1 fft im
