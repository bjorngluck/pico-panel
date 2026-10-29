// Pico Panel case v0: assembly path checks (added 2026-10-29). Not a print file. Each view must render EMPTY
// ("Current top level object is empty" in the log): render.sh runs both and fails if anything is left.
//  view = "shelf"  : the shelf plate dropped straight in along -Z (its whole footprint swept from the top down to z_shelf_bot)
//                    against everything the back shell has above z_shelf_bot (seam bosses, KEY1 / RESET guide bosses, LDR channel tube, BOOTSEL tube, tongue).
//  view = "plunger": a push button plunger pushed in from the inside along -Y (outer end first), swept 16 mm, against the back
//                    shell and the fitted shelf (the shelf goes in first).
include <params.scad>
include <lib.scad>
use <handheld_back.scad>

view = "shelf";
if (view == "shelf") intersection() {
    translate([0, 0, z_shelf_bot]) linear_extrude(60) projection(cut = false) shelf_plate();
    intersection() { back_shell(); translate([-10, -10, z_shelf_bot + 0.05]) cube([cav_x + 20, cav_y + 20, 60]); }
}
if (view == "plunger") intersection() {
    union() { for (k = [0.2 : 0.5 : 16]) translate([0, k, 0]) buttons_in_place(); }
    union() { back_shell(); shelf_plate(); }
}
