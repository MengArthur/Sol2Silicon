set_directive_unroll edgecls/conv1_k
set_directive_unroll edgecls/conv2_k
set_directive_unroll -factor 2 edgecls/conv2_ic
set_directive_array_partition -type cyclic -factor 2 -dim 1 edgecls f1
