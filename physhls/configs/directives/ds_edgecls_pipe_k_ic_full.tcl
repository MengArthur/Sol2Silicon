set_directive_pipeline -II 1 edgecls/conv1_k
set_directive_pipeline -II 1 edgecls/conv2_k
set_directive_pipeline -II 1 edgecls/fc_col
set_directive_unroll edgecls/conv2_ic
set_directive_array_partition -type complete -dim 1 edgecls f1
