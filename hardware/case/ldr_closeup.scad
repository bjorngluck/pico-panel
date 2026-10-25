// 2026-10-24: section through the LDR light channel at the tube axis, seen from the front-view bottom (-Y)
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>
c = ldr_ch_c[0];
module cut() box([60, -20, z_back - 1], [hh_w + 5, c, z_front + 1]);
difference() { color("lightgrey") front_bezel(); cut(); }
difference() { color("teal") back_shell(); cut(); }
difference() { color("orange") shelf_plate(); cut(); }
difference() { color("green") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]); cut(); }
// LDR bead dummy, 5.1 wide, 2.6 tall on the PCB back, face at the board edge
color("red") translate([bx0 + ldr_bead_x - 4, c, -2.6]) cube([4, 2.55, 2.6]);
