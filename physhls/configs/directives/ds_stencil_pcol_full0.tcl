set_directive_pipeline -II 1 stencil/col
set_directive_array_partition -type complete -dim 0 stencil filt
set_directive_array_partition -type complete -dim 0 stencil buf
