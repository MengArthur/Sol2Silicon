set_directive_unroll -factor 4 fft/bfly
set_directive_array_partition -type block -factor 4 -dim 1 fft re
set_directive_array_partition -type block -factor 4 -dim 1 fft im
