// Pico Panel case v0: assembly preview only (not a print file).
// section = true cuts the handheld at X = cut_x to show the stack.
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>

section = false;
cut_x = 70;
show_dummies = true;

module dummies() {
    // board, display module, Pico, cell (rough envelopes for clearance checks)
    color("green") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]);
    color("black") translate([bx0 + 1.2, by0 + 1.2, pcb_t]) cube([brd_x - 2.4, brd_y - 2.4, lcd_h]);
    color("darkgreen") translate([bx0 + pico_x0, by0 + brd_y + 1.1 - 51, -(hdr_f_h + pico_spacer + pico_t)]) cube([21, 51, pico_t]);
    color("silver") translate([bx0 + usb_pico_x - 4, by0 + brd_y + 2.4 - 5.7, -(hdr_f_h + pico_spacer + pico_t) - 2.6]) cube([8, 5.7, 2.6]);
    color("blue") translate([pocket_x0 + 0.5, pocket_y0 + 0.5, z_pocket_floor]) cube(cell);
    color("purple") translate([max_bay[0] + 0.3, max_bay[1] + 0.3, z_shelf_top]) cube(max_brd);
}

module whole() {
    color("lightgrey") front_bezel();
    color("teal") back_shell();
    color("orange") shelf_plate();
    if (show_dummies) dummies();
}

if (section) intersection() { whole(); translate([cut_x, -50, -50]) cube([200, 200, 100]); }
else whole();
