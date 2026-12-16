set_directive_pipeline -II 1 edgecls/pool1
set_directive_pipeline -II 1 edgecls/pool2
set_directive_pipeline -II 1 edgecls/fc_row
set_directive_array_partition -type cyclic -factor 2 -dim 1 edgecls f1
