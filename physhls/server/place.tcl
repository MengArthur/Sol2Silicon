# Placement only (no global route), for the live agent's evaluate. Same floorplan and placement as pnr.tcl,
# so the routed result of real_route (route.tcl on this placed.def) belongs to exactly this placement.
set top   $::env(TOP)
set util  $::env(UTIL)
set plat  $::env(PLAT)

read_lef $plat/lef/NangateOpenCellLibrary.tech.lef
read_lef $plat/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $plat/lib/NangateOpenCellLibrary_typical.lib
read_verilog netlist.v
link_design $top
create_clock -name clk -period 10 [get_ports ap_clk]

initialize_floorplan -utilization [expr {$util * 100}] -aspect_ratio 1 -core_space 2 \
    -site FreePDK45_38x28_10R_NP_162NW_34O
source $plat/make_tracks.tcl
place_pins -hor_layers metal3 -ver_layers metal2

global_placement -density [expr {$util + 0.1}]
detailed_placement
report_design_area

write_def placed.def
puts "PLACE_DONE"
