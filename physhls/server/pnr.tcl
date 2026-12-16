# Placement + global route on Nangate45. Inputs come from env vars set by run_one.sh.
set top   $::env(TOP)
set util  $::env(UTIL)
set plat  $::env(PLAT)
set maxl  $::env(MAX_LAYER)

read_lef $plat/lef/NangateOpenCellLibrary.tech.lef
read_lef $plat/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $plat/lib/NangateOpenCellLibrary_typical.lib
read_verilog netlist.v
link_design $top
create_clock -name clk -period 10 [get_ports ap_clk]

# this OpenROAD build takes -utilization in percent
initialize_floorplan -utilization [expr {$util * 100}] -aspect_ratio 1 -core_space 2 \
    -site FreePDK45_38x28_10R_NP_162NW_34O
source $plat/make_tracks.tcl
place_pins -hor_layers metal3 -ver_layers metal2

global_placement -density [expr {$util + 0.1}]
detailed_placement
report_design_area

set_global_routing_layer_adjustment metal2-metal3 0.5
set_global_routing_layer_adjustment metal4-$maxl 0.25
set_routing_layers -signal metal2-$maxl -clock metal4-$maxl
global_route -allow_congestion -verbose

write_guides route.guide
write_def placed.def
puts "PNR_DONE"
