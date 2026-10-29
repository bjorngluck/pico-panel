// Pico Panel case v0: round 3 close ups (added 2026-10-24), preview only, not a print file.
// view = "shelf": shelf plate with the MAX17048 gauge and the chin perfboard fitted, back shell around it.
// view = "pb_section": section through the perfboard pocket along its length (slot wall left, clip right), cut face toward -Y.
// view = "gauge_section": section through the gauge bay across the plug axis.
// 2026-10-29 views: "gauge_clips" (top view, the 2 snap hooks), "gauge_hook_section" (cut through one hook, across X),
//   "shelf_slots" (shelf, bosses and slots, plungers), "divider" (back shell alone, vent windows in the divider),
//   "bootsel" (back shell around the BOOTSEL tube, shelf off), "boss_feet" (seam boss with its flared foot).
include <params.scad>
include <lib.scad>
use <handheld_back.scad>

view = "shelf";
if (view == "shelf") {
    color("teal") back_shell();
    color("orange") shelf_plate();
    gauge_dummy();
    perfboard_dummy();
}
if (view == "pb_section") {
    yc = pb_y0 + pb[1]/2;
    intersection() {
        union() { color("orange") shelf_plate(); perfboard_dummy(); }
        box([pb_x0 - 8, yc, z_shelf_bot - 0.5], [cav_x + wall_end + 1, brd_holes[2][1] - stand_d/2 - 0.05, 5]);
    }
}
if (view == "gauge_section") {
    yc = max_bay[1] + max_bay[3]/2;
    intersection() {
        union() { color("orange") shelf_plate(); gauge_dummy(); }
        box([max_bay[0] - max_bend - 2, yc, z_shelf_bot - 0.5], [max_bay[0] + max_bay[2] + max_bend + 2, max_bay[1] + max_bay[3] + 3, 0]);
    }
}

if (view == "gauge_clips") { color("orange") shelf_plate(); gauge_dummy(); }
if (view == "gauge_hook_section") {
    yc = max_bay[1] + max_bay[3]/2 + gclip_dy;
    intersection() {
        union() { color("orange") shelf_plate(); gauge_dummy(); }
        box([max_bay[0] - 6, yc, z_shelf_bot - 0.5], [max_bay[0] + max_bay[2] + 6, yc + 6, 0]);
    }
}
if (view == "shelf_slots") {
    color("teal") back_shell();
    color("orange") shelf_plate();
    color("white") buttons_in_place();
}
if (view == "divider") color("teal") back_shell();
if (view == "bootsel") color("teal") back_shell();
if (view == "boss_feet") color("teal") back_shell();
