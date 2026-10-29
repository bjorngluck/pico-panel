// Pico Panel case v0: assembly preview only (not a print file).
// section = true cuts the handheld at X = cut_x to show the stack.
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>

section = false;
cut_x = 70;
show_dummies = true;
show_bezel = true;   // false: open handheld, looking into the back shell
show_shelf = true;
show_board = true;

module dummies() {
    // board, display module, Pico, cell (rough envelopes for clearance checks)
    if (show_board) {
    color("green") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]);
    // measured 2026-10-24: glass outline, board standoffs, Pico position
    color("black") translate([bx0 + glass_off[0], by0 + glass_off[1], pcb_t]) cube([glass[0], glass[1], lcd_h]);
    color("gold") for (h = brd_holes) translate([h[0], h[1], -brd_stand_h]) cylinder(d = brd_stand_od, h = brd_stand_h, $fn = 6);
    color("darkgreen") translate([bx0 + pico_x0, by0 + brd_y + pico_top_out - 51, -(hdr_f_h + pico_spacer + pico_t)]) cube([21, 51, pico_t]);
    color("silver") translate([bx0 + usb_pico_x - 4, by0 + brd_y + 1.8 - 5.7, -(hdr_f_h + pico_spacer + pico_t) - pico_usb_h]) cube([8, 5.7, pico_usb_h]);
    }
    color("blue") translate([pocket_x0 + 0.8, pocket_y0 + 0.9, z_pocket_floor]) cube(cell); // measured 2026-10-24 cell centred in the pocket
    // 2026-10-24: female pogo in the chin, face 0.2 proud
    color("dimgrey") translate([pogo_x, -wall + pogo_f_recess, z_pogo]) rotate([-90, 0, 0]) pogo_dummy();
    // round 5: pre soldered wires straight out of the tunnel, 2 M2 countersunk screws and nuts
    color("red") translate([pogo_x, -wall + pogo_f_recess, z_pogo]) rotate([-90, 0, 0]) pogo_wires(6);
    translate([pogo_x, -wall, z_pogo]) { color("silver") pogo_mount_hw(true, false); color("gold") pogo_mount_hw(false, true); }
    if (show_shelf) { gauge_dummy(); perfboard_dummy(); } // round 3: measured gauge and the chin perfboard
    color("white") buttons_in_place(); // 2026-10-26: KEY1 and RESET push button plungers
}

module whole() {
    if (show_bezel) color("lightgrey") front_bezel();
    color("teal") back_shell();
    if (show_shelf) color("orange") shelf_plate();
    if (show_dummies) dummies();
}

if (section) intersection() { whole(); translate([cut_x, -50, -50]) cube([200, 200, 100]); }
else whole();
