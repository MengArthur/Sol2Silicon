set_directive_pipeline -II 1 fir/samp
set_directive_array_partition -type complete -dim 1 fir shift
set_directive_array_partition -type complete -dim 1 fir c
