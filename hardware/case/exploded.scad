// Pico Panel case v0: exploded view along the stacking axis (Z), preview only, not a print file.
// Added 2026-10-24. From the back: seam screws, back shell, cell, shelf plate (gauge and diode on it),
// board with display and Pico, heat-set inserts, front bezel. Round 5: the female pogo slides out of its tunnel along +Y (fitted from inside), nuts behind it, screws below the chin; the male half sits below.
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>

gap = 18;            // spacing between layers
yp = 18;             // pogo drop along -Y

module board_dummy() {
    color("green") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]);
    color("black") translate([bx0 + glass_off[0], by0 + glass_off[1], pcb_t]) cube([glass[0], glass[1], lcd_h]);
    color("gold") for (h = brd_holes) translate([h[0], h[1], -brd_stand_h]) cylinder(d = brd_stand_od, h = brd_stand_h, $fn = 6);
    color("dimgrey") for (dx = [1.61 - 1.27, 21 - 1.61 - 1.27]) translate([bx0 + pico_x0 + dx, by0 + brd_y + pico_top_out - 51 + 0.1, -hdr_f_h]) cube([2.54, 50.8, hdr_f_h]);
    color("darkgreen") translate([bx0 + pico_x0, by0 + brd_y + pico_top_out - 51, -(hdr_f_h + pico_spacer + pico_t)]) cube([21, 51, pico_t]);
    color("silver") translate([bx0 + usb_pico_x - 4, by0 + brd_y + 1.8 - 5.7, -(hdr_f_h + pico_spacer + pico_t) - pico_usb_h]) cube([8, 5.7, pico_usb_h]);
}
module shelf_parts() {
    color("orange") shelf_plate();
    // round 3: measured MAX17048 gauge on its rails, perfboard with the 1N5822 and divider in the chin pocket
    gauge_dummy();
    perfboard_dummy();
}
// 2026-10-24: rounded pogo dummy from lib.scad, mating face toward -Y
module pogo_half(c) { color(c) rotate([-90, 0, 0]) pogo_dummy(); }
module inserts() { color("goldenrod") for (p = boss_pos) translate([p[0], p[1], 0]) cylinder(d = 3.5, h = insert_depth); }
module screws() {
    color("silver") for (p = boss_pos) translate([p[0], p[1], 0]) {
        cylinder(d = 3.8, h = 2);
        translate([0, 0, 2]) cylinder(d = 2, h = screw_len);
    }
}

translate([0, 0, z_back - gap - 12]) screws();
color("teal") back_shell();
color("white") translate([0, 8, gap]) buttons_in_place(); // 2026-10-26: push button plungers, fitted from inside before the board, then slid out into their channels
color("blue") translate([pocket_x0 + 0.8, pocket_y0 + 0.9, z_pocket_floor + gap]) cube(cell);
translate([0, 0, 2*gap]) shelf_parts();
translate([0, 0, 3*gap + 6]) board_dummy();
translate([0, 0, z_seam + 4*gap]) inserts();
translate([0, 0, 5*gap]) color("lightgrey") front_bezel();
// pogo: female half sits in the chin with its face 0.2 proud, male half sits in the dock floor
// round 5: the female half (wires already on) goes into its tunnel from inside along -Y, then the nuts, then the screws from outside
translate([pogo_x, -wall + pogo_f_recess + 12, z_pogo]) { pogo_half("dimgrey"); color("red") rotate([-90, 0, 0]) pogo_wires(6); }
color("gold") translate([pogo_x, -wall + 20, z_pogo]) pogo_mount_hw(false, true);
color("silver") translate([pogo_x, -wall - 10, z_pogo]) pogo_mount_hw(true, false);
translate([pogo_x, -wall - 2*yp, z_pogo]) color("black") rotate([90, 0, 0]) pogo_dummy(); // male half faces up (+Y) toward the female
