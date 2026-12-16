# fully partition the bins: each update becomes a 32-way data-dependent mux/decoder
set_directive_array_partition -type complete -dim 1 hist local
set_directive_pipeline -II 1 hist/acc
