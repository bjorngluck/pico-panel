// Pico Panel case v0: one component at a time, in place (assembly) or exploded, for STL/GLB/3MF export to Blender.
// Added 2026-10-24. export_scene.py loops over the names, exports each to STL and merges them with colours.
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>

comp = "back";
exploded = false;
gap = 18; yp = 18;
function e(n) = exploded ? n : 0;

module pico_z() translate([0, 0, -(hdr_f_h + pico_spacer + pico_t)]) children();
if (comp == "front") translate([0, 0, e(5*gap)]) front_bezel();
if (comp == "back") back_shell();
if (comp == "buttons") translate([0, e(8), e(gap)]) buttons_in_place(); // 2026-10-26: push button plungers (fitted from inside)
if (comp == "shelf") translate([0, 0, e(2*gap)]) shelf_plate();
// round 3: measured gauge and the perfboard (with the diode and divider), from lib.scad
if (comp == "gauge") translate([0, 0, e(2*gap)]) gauge_dummy();
if (comp == "perfboard") translate([0, 0, e(2*gap)]) perfboard_dummy();
if (comp == "cell") translate([0, 0, e(gap)]) translate([pocket_x0 + 0.8, pocket_y0 + 0.9, z_pocket_floor]) cube(cell);
translate([0, 0, e(3*gap + 6)]) {
    if (comp == "board") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]);
    if (comp == "display") translate([bx0 + glass_off[0], by0 + glass_off[1], pcb_t]) cube([glass[0], glass[1], lcd_h]);
    if (comp == "standoffs") for (h = brd_holes) translate([h[0], h[1], -brd_stand_h]) cylinder(d = brd_stand_od, h = brd_stand_h, $fn = 6);
    if (comp == "headers") for (dx = [1.61 - 1.27, 21 - 1.61 - 1.27]) translate([bx0 + pico_x0 + dx, by0 + brd_y + pico_top_out - 51 + 0.1, -hdr_f_h]) cube([2.54, 50.8, hdr_f_h - eps]);
    if (comp == "pico") pico_z() translate([bx0 + pico_x0, by0 + brd_y + pico_top_out - 51, 0]) cube([21, 51, pico_t]);
    if (comp == "pico_usb") pico_z() translate([bx0 + usb_pico_x - 4, by0 + brd_y + 1.8 - 5.7, -pico_usb_h]) cube([8, 5.7, pico_usb_h - eps]);
}
if (comp == "inserts") translate([0, 0, exploded ? z_seam + 4*gap : z_seam]) for (p = boss_pos) translate([p[0], p[1], 0]) cylinder(d = 3.5, h = insert_depth);
if (comp == "screws") translate([0, 0, exploded ? z_back - gap - 12 : z_seam - screw_grip - 2]) for (p = boss_pos) translate([p[0], p[1], 0]) {
    cylinder(d = 3.8, h = 2); translate([0, 0, 2 - eps]) cylinder(d = 2, h = screw_len);
}
if (comp == "pogo_f") translate([pogo_x, -wall + pogo_f_recess + e(12), z_pogo]) rotate([-90, 0, 0]) pogo_dummy();
// round 5: pre soldered wires, 2 M2 countersunk screws from outside, 2 M2 nuts in the traps
if (comp == "pogo_wires") translate([pogo_x, -wall + pogo_f_recess + e(12), z_pogo]) rotate([-90, 0, 0]) pogo_wires(6);
if (comp == "pogo_nuts") translate([pogo_x, -wall + e(20), z_pogo]) pogo_mount_hw(false, true);
if (comp == "pogo_screws") translate([pogo_x, -wall - e(10), z_pogo]) pogo_mount_hw(true, false);
if (comp == "pogo_m") translate([pogo_x, -wall + pogo_f_recess - (exploded ? 2*yp : 0), z_pogo]) rotate([90, 0, 0]) pogo_dummy();
