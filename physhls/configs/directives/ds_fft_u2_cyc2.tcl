set_directive_unroll -factor 2 fft/bfly
set_directive_array_partition -type cyclic -factor 2 -dim 1 fft re
set_directive_array_partition -type cyclic -factor 2 -dim 1 fft im
