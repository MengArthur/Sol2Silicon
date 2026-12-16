# Global route of an existing placement (placed.def from place.tcl), with the same layer settings as pnr.tcl.
set plat  $::env(PLAT)
set maxl  $::env(MAX_LAYER)

read_lef $plat/lef/NangateOpenCellLibrary.tech.lef
read_lef $plat/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $plat/lib/NangateOpenCellLibrary_typical.lib
read_def placed.def
create_clock -name clk -period 10 [get_ports ap_clk]

set_global_routing_layer_adjustment metal2-metal3 0.5
set_global_routing_layer_adjustment metal4-$maxl 0.25
set_routing_layers -signal metal2-$maxl -clock metal4-$maxl
global_route -allow_congestion -verbose

write_guides route.guide
puts "PNR_DONE"
