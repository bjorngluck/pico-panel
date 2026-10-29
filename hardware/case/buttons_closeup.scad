// Pico Panel case v0: push button close ups (added 2026-10-26), preview only, not a print file.
// view = "section": cross section at X = the button centre (btn = 0 KEY1, 1 RESET). Plunger at rest in its channel,
//   tip 0.2 short of the switch, flange on the boss, outer face 0.5 inside the bottom face.
// view = "outside": bottom edge of the closed handheld seen from below (dock side), plungers fitted.
include <params.scad>
include <lib.scad>
use <handheld_front.scad>
use <handheld_back.scad>

view = "section";
btn = 0;
cx = btn_xs[btn];

// side switch dummy (MEASURE: body 7.0 wide, 3.6 tall above the PCB back, actuator tip at the board edge)
module switch_dummy() for (x = btn_xs) {
    color("dimgrey") translate([x - 3.5, by0 + 0.6, -3.6]) cube([7.0, 3.0, 3.6]);
    color("black") translate([x - 1.5, by0 - btn_tip_out, btn_z - 0.8]) cube([3.0, 0.6 + btn_tip_out + eps, 1.6]);
}
module board() color("green") translate([bx0, by0, 0]) cube([brd_x, brd_y, pcb_t]);

// true cross sections (projection cut) at X = cx, laid flat: horizontal = Z (back left, screen right), vertical = Y
// (bottom edge at the bottom, board on top). Viewed from +Z in ortho.
module sec(c) color(c) linear_extrude(0.1) projection(cut = true) rotate([0, 90, 0]) translate([-cx, 0, 0])
    intersection() { children(); translate([cx - 0.5, -10, -40]) cube([1, by0 + 20, 60]); }
if (view == "section") {
    sec("lightgrey") front_bezel();
    sec("teal") back_shell();
    sec("orange") shelf_plate();
    sec("darkkhaki") perfboard_dummy();
    sec("green") board();
    sec("dimgrey") switch_dummy();
    translate([0, 0, 0.2]) sec("tomato") buttons_in_place();
}
if (view == "outside") {
    color("lightgrey") front_bezel();
    color("teal") back_shell();
    color("tomato") buttons_in_place();
}
