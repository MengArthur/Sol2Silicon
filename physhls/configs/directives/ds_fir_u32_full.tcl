set_directive_unroll fir/mac
set_directive_unroll fir/shift_loop
set_directive_array_partition -type complete -dim 1 fir shift
set_directive_array_partition -type complete -dim 1 fir c
