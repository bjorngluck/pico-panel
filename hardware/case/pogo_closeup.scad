// Pico Panel case v0: round 5 pogo mount close ups (preview only, not print files). Added 2026-10-24.
// Both halves in their own mount frame (X along the pogo, Y = depth into the part from the outer surface, Z across),
// handheld on the left, dock on the right. Step 1 exports each component to stl/closeup/ (comp = ...), step 2 shows them
// coloured (view = "outside": outer faces with the flush M2 heads; view = "inside": nut traps, nuts and the wire exit).
include <params.scad>
include <lib.scad>
use <handheld_back.scad>
use <dock.scad>

comp = "";
view = "";
a = dock_angle;
sep = 26;                                      // each group sits this far left or right of the middle
pd = [pogo_x - cav_x/2, 0, z_pogo - hz];       // dock frame pogo position (same as dock.scad)

module crop(y1) box([-22, -1.5, -8], [22, y1, 8]);
// whole part into the mount frame
module hh_local() translate([-pogo_x, wall, -z_pogo]) children();
module dk_local() mirror([0, 1, 0]) translate(-pd) rotate([-a, 0, 0]) translate([0, 0, -dock_lift]) children();
// pogo half in the mount frame: face 0.2 proud
module half() translate([0, -0.2, 0]) rotate([-90, 0, 0]) children();
module pins() for (i = [-2 : 2]) translate([i*pogo_pitch, 0, -pogo_stroke]) cylinder(d = 1.0, h = pogo_stroke + eps, $fn = 12);

if (comp == "hh_out") translate([-sep, 0, 0]) intersection() { hh_local() back_shell(); crop(7); }
if (comp == "hh_in")  translate([-sep, 0, 0]) intersection() { hh_local() back_shell(); crop(4.5 + 0.01); }
if (comp == "dk_out") translate([sep, 0, 0]) intersection() { dk_local() dock(); crop(7); }
if (comp == "dk_in")  translate([sep, 0, 0]) intersection() { dk_local() dock(); crop(4.5); }
if (comp == "hh_pogo") translate([-sep, 0, 0]) half() pogo_dummy();
if (comp == "dk_pogo") translate([sep, 0, 0]) half() { pogo_dummy(); pins(); }
if (comp == "wires") for (s = [-1, 1]) translate([s*sep, 0, 0]) half() pogo_wires(5);
if (comp == "screws") for (s = [-1, 1]) translate([s*sep, 0, 0]) pogo_mount_hw(true, false);
if (comp == "nuts") for (s = [-1, 1]) translate([s*sep, 0, 0]) pogo_mount_hw(false, true);

module im(n, c) color(c) import(str("stl/closeup/", n, ".stl"));
module label(t, x, y, z, r) color("black") translate([x, y, z]) rotate(r) linear_extrude(0.4) text(t, size = 3, halign = "center");
if (view == "outside") {
    im("hh_out", "teal"); im("dk_out", "lightgrey"); im("hh_pogo", "dimgrey"); im("dk_pogo", "black"); im("screws", "silver");
    label("handheld bottom", -sep, -2, -13, [90, 0, 0]); label("dock floor", sep, -2, -13, [90, 0, 0]);
}
if (view == "inside") {
    im("hh_in", "teal"); im("dk_in", "lightgrey"); im("hh_pogo", "dimgrey"); im("dk_pogo", "black"); im("wires", "red"); im("nuts", "gold"); im("screws", "silver");
    label("handheld, from inside", -sep, 8, -13, [90, 0, 180]); label("dock, from below (cut)", sep, 8, -13, [90, 0, 180]);
}
