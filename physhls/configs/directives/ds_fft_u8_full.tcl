set_directive_unroll -factor 8 fft/bfly
set_directive_array_partition -type complete -dim 1 fft re
set_directive_array_partition -type complete -dim 1 fft im
